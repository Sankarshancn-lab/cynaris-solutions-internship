"""Execute and validate Week 1 SQL tasks D1T2, D2T1 and D2T2."""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
WEEK = ROOT / "week-01-data-foundations-sql"
DATABASE = ROOT / "database" / "analytics.duckdb"
SQL_DIR = WEEK / "sql"
OUTPUT_DIR = WEEK / "outputs" / "exports"

SQL_FILES = (
    "02_time_series.sql",
    "03_business_joins.sql",
    "04_analytics_cube.sql",
)

EXPORTS = {
    "monthly_revenue.csv": "vw_monthly_revenue",
    "sales_product_join.csv": "vw_sales_product",
    "regional_performance.csv": "vw_region_performance",
    "product_region_monthly.csv": "vw_product_region_monthly",
    "complete_analytics_cube.csv": "vw_complete_analytics_cube",
}


def require(condition: bool, message: str) -> None:
    """Raise an error when a validation fails."""
    if not condition:
        raise RuntimeError(message)

    print(f"[PASS] {message}")


def main() -> None:
    """Run SQL scripts, reconcile results and export CSV files."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(str(DATABASE)) as connection:
        for filename in SQL_FILES:
            sql = (SQL_DIR / filename).read_text(encoding="utf-8-sig")
            connection.execute(sql)
            print(f"[PASS] Executed {filename}")

        source_rows, source_revenue, source_profit, source_quantity = (
            connection.execute(
                """
                SELECT
                    COUNT(*),
                    SUM(sales),
                    SUM(profit),
                    SUM(quantity)
                FROM order_items
                """
            ).fetchone()
        )

        monthly_count, monthly_revenue = connection.execute(
            """
            SELECT COUNT(*), SUM(monthly_revenue)
            FROM vw_monthly_revenue
            """
        ).fetchone()

        require(monthly_count == 48, "48 monthly periods")
        require(
            abs(monthly_revenue - source_revenue) < 0.25,
            "Monthly revenue reconciliation",
        )

        joined_rows, unique_rows = connection.execute(
            """
            SELECT COUNT(*), COUNT(DISTINCT row_id)
            FROM vw_sales_product
            """
        ).fetchone()

        require(
            joined_rows == source_rows == unique_rows,
            "JOIN cardinality and no fan-out",
        )

        cube_rows, transactions, quantity, revenue, profit = connection.execute(
            """
                SELECT
                    COUNT(*),
                    SUM(transaction_count),
                    SUM(units_sold),
                    SUM(revenue),
                    SUM(profit)
                FROM vw_complete_analytics_cube
                """
        ).fetchone()

        expected_cube_rows = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM dim_product)
                * (SELECT COUNT(*) FROM dim_region)
                * (
                    SELECT COUNT(DISTINCT month_start)
                    FROM dim_date
                )
            """
        ).fetchone()[0]

        require(
            cube_rows == expected_cube_rows,
            "Complete cube cardinality",
        )
        require(
            transactions == source_rows,
            "Cube transaction reconciliation",
        )
        require(
            quantity == source_quantity,
            "Cube quantity reconciliation",
        )
        require(
            abs(revenue - source_revenue) < 0.01,
            "Cube revenue reconciliation",
        )
        require(
            abs(profit - source_profit) < 0.01,
            "Cube profit reconciliation",
        )

        for filename, view in EXPORTS.items():
            destination = OUTPUT_DIR / filename
            connection.execute(f"SELECT * FROM {view}").df().to_csv(
                destination, index=False
            )

            print(f"[PASS] Exported {filename}")

        print(f"Source transactions: {source_rows:,}")
        print(f"Monthly periods: {monthly_count}")
        print(f"Cube rows: {cube_rows:,}")
        print(f"Revenue: {revenue:,.2f}")
        print(f"Profit: {profit:,.2f}")
        print("SQL BATCH 01 VALIDATION PASSED")


if __name__ == "__main__":
    main()
