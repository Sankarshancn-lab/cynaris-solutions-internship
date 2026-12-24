import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT.parent / "database" / "internship.db"
SCOPES = {"Superstore": "order_items", "NSE 500": "nse500_companies"}


def table_for(scope):
    if scope not in SCOPES:
        raise ValueError("Unapproved database selection.")
    return SCOPES[scope]


def validate_question(question):
    import re

    if not isinstance(question, str) or not 0 < len(question.strip()) <= 600:
        raise ValueError("Enter a business question of 1–600 characters.")
    words = re.findall(r"[a-z0-9]+", question.casefold())
    generic = {"what", "which", "how", "when", "where", "why", "is", "are",
               "the", "a", "an", "show", "me", "tell", "give", "list", "please"}
    if not words or set(words) <= generic:
        raise ValueError("Enter a complete business question, for example: What is the total revenue?")
    return question.strip()


def connect_readonly():
    if not DB.is_file():
        raise FileNotFoundError("Approved internship database is unavailable.")
    conn = sqlite3.connect(DB.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)
    conn.execute("PRAGMA query_only=ON")
    return conn


def inspect_scope(scope):
    table = table_for(scope)
    conn = connect_readonly()
    try:
        row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if not row or not row[0]:
            raise ValueError("Approved table not found.")
        columns = [{"name": r[1], "type": r[2]} for r in conn.execute(f'PRAGMA table_info("{table}")')]
        count = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        return {"scope": scope, "table": table, "ddl": row[0], "columns": columns, "rows": count}
    finally:
        conn.close()
