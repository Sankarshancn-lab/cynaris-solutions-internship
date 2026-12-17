"""Build the DuckDB analytical database from validated SQLite tables."""

import sqlite3
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SQLITE_DB = ROOT / "database" / "internship.db"
DUCKDB_DB = ROOT / "database" / "analytics.duckdb"


def main() -> None:
    """Transfer validated source tables into DuckDB."""
    if not SQLITE_DB.is_file():
        raise FileNotFoundError(SQLITE_DB)

    with sqlite3.connect(
        SQLITE_DB.as_uri() + "?mode=ro",
        uri=True,
    ) as source:
        sales = pd.read_sql_query("SELECT * FROM order_items", source)
        companies = pd.read_sql_query("SELECT * FROM nse500_companies", source)

    sales["order_date"] = pd.to_datetime(sales["order_date"], errors="raise")
    sales["ship_date"] = pd.to_datetime(sales["ship_date"], errors="raise")

    with duckdb.connect(str(DUCKDB_DB)) as target:
        target.register("source_sales", sales)
        target.register("source_companies", companies)

        target.execute("BEGIN TRANSACTION")

        try:
            target.execute(
                """
                CREATE OR REPLACE TABLE order_items AS
                SELECT * FROM source_sales
                """
            )

            target.execute(
                """
                CREATE OR REPLACE TABLE nse500_companies AS
                SELECT * FROM source_companies
                """
            )

            sales_count = target.execute("SELECT COUNT(*) FROM order_items").fetchone()[
                0
            ]

            company_count = target.execute(
                "SELECT COUNT(*) FROM nse500_companies"
            ).fetchone()[0]

            revenue = target.execute(
                "SELECT ROUND(SUM(sales), 2) FROM order_items"
            ).fetchone()[0]

            if sales_count != len(sales):
                raise RuntimeError("Superstore row count mismatch.")

            if company_count != len(companies):
                raise RuntimeError("NSE 500 row count mismatch.")

            if abs(float(revenue) - float(sales["sales"].sum())) > 0.01:
                raise RuntimeError("Revenue reconciliation failed.")

            target.execute("COMMIT")

        except Exception:
            target.execute("ROLLBACK")
            raise

    print(f"Superstore records: {sales_count}")
    print(f"NSE 500 records: {company_count}")
    print(f"Total revenue: {revenue:,.2f}")
    print("Row count reconciliation: PASS")
    print("Revenue reconciliation: PASS")
    print("Analytical database creation: PASS")


if __name__ == "__main__":
    main()
