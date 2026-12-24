import math
import sqlite3
import time

import sqlglot
from sql_catalog import connect_readonly, table_for
from sqlglot import exp

MAX_ROWS = 1000
MAX_SQL_CHARS = 8000
MAX_QUERY_SECONDS = 5
DENY_KEYS = {
    "insert", "update", "delete", "create", "drop", "alter", "truncate", "merge",
    "attach", "detach", "pragma", "command", "transaction", "commit", "rollback",
    "grant", "revoke", "set", "use", "copy", "into", "execute", "load", "vacuum",
    "union", "intersect", "except",
}
SAFE_FUNCTIONS = {
    "sum", "count", "avg", "min", "max", "round", "total", "abs", "coalesce", "ifnull",
    "nullif", "substr", "substring", "strftime", "date", "datetime", "julianday",
    "length", "lower", "upper", "trim", "ltrim", "rtrim", "like", "glob", "instr",
    "replace", "typeof", "concat", "concat_ws", "iif", "row_number", "rank", "dense_rank",
    "lag", "lead", "first_value", "last_value", "ntile", "percent_rank", "cume_dist",
}


def validate_sql(sql, scope):
    approved = table_for(scope)
    if not isinstance(sql, str) or not sql.strip() or len(sql) > MAX_SQL_CHARS:
        raise ValueError("Invalid SQL length.")
    try:
        trees = sqlglot.parse(sql, read="sqlite")
    except sqlglot.errors.ParseError as exc:
        raise ValueError("SQL parse failed.") from exc
    if len(trees) != 1 or not isinstance(trees[0], exp.Select):
        raise ValueError("Only a single SELECT statement is allowed.")
    tree = trees[0]
    if any(node.key.lower() in DENY_KEYS for node in tree.walk()):
        raise ValueError("Unsupported or unsafe SQL expression.")
    if any(bool(w.args.get("recursive")) for w in tree.find_all(exp.With)):
        raise ValueError("Recursive CTEs are disabled.")
    aliases = {cte.alias_or_name.casefold() for cte in tree.find_all(exp.CTE)}
    if approved.casefold() in aliases:
        raise ValueError("CTE cannot shadow the approved table.")
    physical = set()
    for table in tree.find_all(exp.Table):
        if table.db or table.catalog or not isinstance(table.this, exp.Identifier):
            raise ValueError("Qualified or dynamic table references are disabled.")
        name = table.name.casefold()
        if name == approved.casefold():
            physical.add(name)
        elif name not in aliases:
            raise ValueError("Unapproved table referenced.")
    if approved.casefold() not in physical:
        raise ValueError("Query must read the approved table.")
    # SQLite's independent authorizer below checks actual table/function accesses.
    return sql.strip().rstrip(";").strip()


def execute_readonly(sql, scope, limit=MAX_ROWS, timeout=MAX_QUERY_SECONDS, prepare_only=False):
    query = validate_sql(sql, scope)
    approved = table_for(scope).casefold()
    if type(limit) is not int or not 1 <= limit <= MAX_ROWS:
        raise ValueError("Invalid result limit.")
    if not 0 < timeout <= MAX_QUERY_SECONDS:
        raise ValueError("Invalid query timeout.")
    conn = connect_readonly()
    started = time.monotonic()
    deadline = started + timeout
    read_seen = False
    def authorizer(action, first, second, database, source):
        nonlocal read_seen
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ and (first or "").casefold() == approved:
            if database == "main" or (database is None and second == ""):
                read_seen = True
                return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and (second or "").casefold() in SAFE_FUNCTIONS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    try:
        try:
            conn.enable_load_extension(False)
        except (AttributeError, sqlite3.Error):
            pass
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, MAX_SQL_CHARS)
        conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 100)
        conn.set_authorizer(authorizer)
        conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
        cursor = conn.execute(("EXPLAIN QUERY PLAN " if prepare_only else "") + query)
        if not read_seen:
            raise ValueError("Query did not read the approved table.")
        if prepare_only:
            return {"prepared": True, "seconds": round(time.monotonic() - started, 4)}
        names = [item[0] for item in cursor.description]
        if len(names) != len(set(names)):
            raise ValueError("Ambiguous duplicate column labels; use distinct aliases.")
        raw = cursor.fetchmany(limit + 1)
        rows = [list(row) for row in raw[:limit]]
        if any(isinstance(value, float) and not math.isfinite(value) for row in rows for value in row):
            raise ValueError("Non-finite SQL result.")
        return {"columns": names, "rows": rows, "truncated": len(raw) > limit,
                "seconds": round(time.monotonic() - started, 4)}
    except sqlite3.Error as exc:
        raise ValueError(f"Read-only SQL rejected or failed: {exc}") from exc
    finally:
        conn.close()
