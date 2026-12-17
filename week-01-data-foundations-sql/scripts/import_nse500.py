"""Import and validate Nifty 500 constituents in the internship database."""

import hashlib
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "raw" / "nse500" / "ind_nifty500list.csv"
DATABASE = ROOT / "database" / "internship.db"

COLUMN_MAPPING = {
    "Company Name": "company_name",
    "Industry": "industry",
    "Symbol": "symbol",
    "Series": "series",
    "ISIN Code": "isin_code",
}


def load_dataset(path: Path) -> pd.DataFrame:
    """Load and validate the source CSV."""
    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")

    df = pd.read_csv(path, dtype=str)

    if set(df.columns) != set(COLUMN_MAPPING):
        raise ValueError(f"Unexpected columns: {df.columns.tolist()}")

    df = df.rename(columns=COLUMN_MAPPING)
    df = df[list(COLUMN_MAPPING.values())]

    for column in df.columns:
        df[column] = df[column].str.strip()

    if len(df) != 500:
        raise ValueError(f"Expected 500 records, found {len(df)}")

    if df.isna().any().any() or df.eq("").any().any():
        raise ValueError("Missing or empty values detected.")

    if df.duplicated().any():
        raise ValueError("Duplicate records detected.")

    if df["symbol"].duplicated().any():
        raise ValueError("Duplicate trading symbols detected.")

    if df["isin_code"].duplicated().any():
        raise ValueError("Duplicate ISIN codes detected.")

    return df


def import_dataset(df: pd.DataFrame, database: Path) -> None:
    """Import records transactionally and verify database integrity."""
    if not database.is_file():
        raise FileNotFoundError(f"Database not found: {database}")

    connection = sqlite3.connect(database)

    try:
        connection.execute("BEGIN IMMEDIATE")

        superstore_before = connection.execute(
            "SELECT COUNT(*) FROM order_items"
        ).fetchone()[0]

        connection.execute("DROP TABLE IF EXISTS nse500_companies")

        connection.execute(
            """
            CREATE TABLE nse500_companies (
                company_name TEXT NOT NULL,
                industry TEXT NOT NULL,
                symbol TEXT PRIMARY KEY NOT NULL,
                series TEXT NOT NULL,
                isin_code TEXT UNIQUE NOT NULL
            )
            """
        )

        connection.executemany(
            """
            INSERT INTO nse500_companies (
                company_name,
                industry,
                symbol,
                series,
                isin_code
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            df.itertuples(index=False, name=None),
        )

        connection.execute(
            """
            CREATE INDEX idx_nse500_industry
            ON nse500_companies(industry)
            """
        )

        database_rows = connection.execute(
            "SELECT COUNT(*) FROM nse500_companies"
        ).fetchone()[0]

        if database_rows != len(df):
            raise RuntimeError("Source and database row counts differ.")

        stored_records = connection.execute(
            """
            SELECT company_name, industry, symbol, series, isin_code
            FROM nse500_companies
            """
        ).fetchall()

        source_records = list(df.itertuples(index=False, name=None))

        if sorted(stored_records) != sorted(source_records):
            raise RuntimeError("Source-to-database record mismatch.")

        superstore_after = connection.execute(
            "SELECT COUNT(*) FROM order_items"
        ).fetchone()[0]

        if superstore_before != superstore_after:
            raise RuntimeError("Superstore row count changed.")

        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]

        if integrity != "ok":
            raise RuntimeError(f"Database integrity failure: {integrity}")

        connection.commit()

        print(f"NSE 500 source rows: {len(df)}")
        print(f"NSE 500 database rows: {database_rows}")
        print(f"Superstore rows: {superstore_after}")
        print("Row count reconciliation: PASS")
        print("Record-level reconciliation: PASS")
        print("Superstore preservation check: PASS")
        print("Database integrity: PASS")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def main() -> None:
    """Run the validated ingestion workflow."""
    print("=" * 60)
    print("CYNARIS SOLUTIONS - NSE 500 DATASET INGESTION")
    print("=" * 60)

    df = load_dataset(SOURCE)

    fingerprint = hashlib.sha256(SOURCE.read_bytes()).hexdigest()

    print(f"Source: {SOURCE.name}")
    print(f"SHA-256: {fingerprint}")
    print(f"Dataset shape: {df.shape}")
    print("Source validation: PASS")

    import_dataset(df, DATABASE)

    print("=" * 60)
    print("NSE 500 INGESTION COMPLETED SUCCESSFULLY")
    print("=" * 60)


if __name__ == "__main__":
    main()
