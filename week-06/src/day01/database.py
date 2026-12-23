"""Read-only access for fixed, aggregate business questions."""

import sqlite3
from pathlib import Path
from time import monotonic

COLUMNS = ("order_id", "customer_id", "sales", "profit", "quantity")
FUNCTIONS = {"count", "sum", "round", "avg", "min", "max", "nullif", "total"}


def connect(path: Path) -> sqlite3.Connection:
    """Never create a missing source database."""
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


def schema(db: sqlite3.Connection) -> str:
    """Expose only the approved subset of the actual schema."""
    types = {row[1]: row[2] for row in db.execute("PRAGMA table_info(order_items)")}
    fields = ", ".join(f"{name} {types[name]}" for name in COLUMNS)
    return f"CREATE TABLE order_items ({fields});"


def authorize(action, first, second, database, source):
    """Restrict SQLite itself even if the model returns unexpected syntax."""
    if source is None:
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and second.lower() in FUNCTIONS:
            return sqlite3.SQLITE_OK
        if (
            action == sqlite3.SQLITE_READ
            and first == "order_items"
            and database in ("main", None)
            and (second in COLUMNS or second == "")
        ):
            return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def scalar(db: sqlite3.Connection, sql: str) -> float | int:
    """Execute one bounded query using SQLite's own parser and authorizer."""
    if not isinstance(sql, str):
        raise TypeError("Missing SQL")
    if len(sql) > 2000 or sql.strip().upper().split(None, 1)[:1] != ["SELECT"]:
        raise ValueError("Expected one short SELECT")
    deadline = monotonic() + 2
    db.set_authorizer(authorize)
    db.set_progress_handler(lambda: int(monotonic() > deadline), 1000)
    try:
        rows = db.execute(sql).fetchmany(2)
        if len(rows) != 1 or len(rows[0]) != 1 or type(rows[0][0]) not in (int, float):
            raise ValueError("Expected a single numeric answer")
        return rows[0][0]
    finally:
        db.set_progress_handler(None, 0)
        db.set_authorizer(None)


def validate(sql: str) -> None:
    """Require a single simple aggregate, without joins or nested queries."""
    if not isinstance(sql, str) or not 0 < len(sql) <= 2000:
        raise ValueError("Missing or oversized SQL")
    import sqlglot
    from sqlglot import exp

    statements = sqlglot.parse(sql, read="sqlite")
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("Only one SELECT is permitted")
    query = statements[0]
    tables = list(query.find_all(exp.Table))
    if len(tables) != 1 or tables[0].name.lower() != "order_items":
        raise ValueError("Unexpected source table")
    if any(query.find(kind) for kind in (exp.Join, exp.Subquery, exp.CTE, exp.Window)):
        raise ValueError("Complex queries are outside the Day 1 scope")
    if len(query.expressions) != 1 or not query.expressions[0].find(exp.AggFunc):
        raise ValueError("One aggregate expression required")
    if any(c.name.lower() not in COLUMNS for c in query.find_all(exp.Column)):
        raise ValueError("Unapproved column")
