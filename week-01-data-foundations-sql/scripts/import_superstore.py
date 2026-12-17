"""Reproduce the constrained SQLite import without replacing other tables."""

import hashlib
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data/raw/superstore/Sample - Superstore.csv"
DATABASE = ROOT / "database/internship.db"
SCHEMA = ROOT / "database/schemas/superstore.sql"
PROCESSED = ROOT / "data/processed/superstore_clean.csv"
COLUMNS = "row_id order_id order_date ship_date ship_mode customer_id customer_name segment country city state postal_code region product_id category sub_category product_name sales quantity discount profit".split()


def load_source(path: Path) -> pd.DataFrame:
    """Normalize the original CSV and reject invalid records."""
    frame = pd.read_csv(path, encoding="cp1252", dtype=str)
    frame.columns = (
        frame.columns.str.strip().str.lower().str.replace(r"[ -]+", "_", regex=True)
    )
    if set(frame.columns) != set(COLUMNS):
        raise ValueError("Unexpected Superstore columns")
    frame = frame[COLUMNS].copy()
    if frame.isna().any().any() or frame.eq("").any().any():
        raise ValueError("Missing source values")
    for column in ("order_date", "ship_date"):
        frame[column] = pd.to_datetime(
            frame[column], format="%m/%d/%Y", errors="raise"
        ).dt.strftime("%Y-%m-%d")
    for column in ("row_id", "quantity"):
        values = pd.to_numeric(frame[column], errors="raise")
        if (values % 1 != 0).any():
            raise ValueError(f"Noninteger {column}")
        frame[column] = values.astype("int64")
    for column in ("sales", "discount", "profit"):
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    if len(frame) != 9994 or not frame.row_id.is_unique:
        raise ValueError("Unexpected source count or duplicate row ID")
    return frame


def import_source(frame: pd.DataFrame, database: Path) -> None:
    """Rebuild only order_items in one transaction, preserving NSE data."""
    database.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database)
    try:
        connection.executescript(
            "BEGIN IMMEDIATE; DROP TABLE IF EXISTS order_items;\n"
            + SCHEMA.read_text(encoding="utf-8")
        )
        placeholders = ",".join("?" for _ in COLUMNS)
        connection.executemany(
            f"INSERT INTO order_items ({','.join(COLUMNS)}) VALUES ({placeholders})",
            frame.itertuples(index=False, name=None),
        )
        stored = connection.execute(
            "SELECT * FROM order_items ORDER BY row_id"
        ).fetchall()
        expected = list(frame.sort_values("row_id").itertuples(index=False, name=None))
        if (
            stored != expected
            or connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
        ):
            raise RuntimeError("Import reconciliation failed")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def main() -> None:
    frame = load_source(SOURCE)
    import_source(frame, DATABASE)
    PROCESSED.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(PROCESSED, index=False)
    print("SHA-256:", hashlib.sha256(SOURCE.read_bytes()).hexdigest())
    print("Superstore import PASS:", len(frame), "rows")


if __name__ == "__main__":
    main()
