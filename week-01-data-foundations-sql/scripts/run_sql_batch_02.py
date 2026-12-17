"""Execute and reconcile Day 3 and Day 4 SQL deliverables."""

from pathlib import Path

import duckdb

WEEK = Path(__file__).resolve().parents[1]
DB = WEEK.parent / "database" / "analytics.duckdb"
OUT = WEEK / "outputs" / "exports"

FILES = (
    "05_kpi_aggregations.sql",
    "06_window_functions.sql",
    "07_complex_ctes.sql",
    "08_hierarchical_analysis.sql",
)

VIEWS = (
    "vw_kpi_region",
    "vw_top_products",
    "vw_low_segments",
    "vw_kpi_monthly",
    "vw_product_ranks",
    "vw_daily_windows",
    "vw_revenue_quartiles",
    "vw_monthly_running",
    "vw_yoy_growth",
    "vw_top_product_region",
    "vw_region_ranks",
    "vw_recursive_hierarchy",
    "vw_category_rollup",
    "vw_region_category_cube",
    "vw_grouping_sets",
)

REVENUE_TOLERANCE = 0.01


def execute_sql_files(con: duckdb.DuckDBPyConnection) -> None:
    """Execute all required SQL files in dependency order."""
    for name in FILES:
        sql_path = WEEK / "sql" / name

        if not sql_path.is_file():
            raise FileNotFoundError(sql_path)

        try:
            sql = sql_path.read_text(encoding="utf-8-sig")
            con.execute(sql)

        except duckdb.Error as exc:
            raise RuntimeError(f"SQL execution failed in {name}: {exc}") from exc

        print(f"[PASS] Executed {name}")


def validate_results(con: duckdb.DuckDBPyConnection) -> None:
    """Reconcile analytical revenue totals against source data."""
    total = con.execute("SELECT SUM(sales) FROM order_items").fetchone()[0]

    if total is None:
        raise RuntimeError("Source revenue is missing.")

    checks = {
        "Regional KPI revenue": """
            SELECT SUM(revenue)
            FROM vw_kpi_region
        """,
        "Daily running revenue": """
            SELECT running_revenue
            FROM vw_daily_windows
            ORDER BY date_key DESC
            LIMIT 1
        """,
        "Monthly running revenue": """
            SELECT running_revenue
            FROM vw_monthly_running
            ORDER BY month_start DESC
            LIMIT 1
        """,
        "Annual revenue": """
            SELECT SUM(revenue)
            FROM vw_yoy_growth
        """,
        "Recursive grand total": """
            SELECT revenue
            FROM vw_recursive_hierarchy
            WHERE level_no = 0
        """,
        "ROLLUP grand total": """
            SELECT revenue
            FROM vw_category_rollup
            WHERE g_category = 1
              AND g_subcategory = 1
        """,
        "CUBE grand total": """
            SELECT revenue
            FROM vw_region_category_cube
            WHERE g_region = 1
              AND g_category = 1
        """,
        "Grouping sets grand total": """
            SELECT revenue
            FROM vw_grouping_sets
            WHERE g_region = 1
              AND g_segment = 1
        """,
    }

    for label, query in checks.items():
        rows = con.execute(query).fetchall()

        if len(rows) != 1 or rows[0][0] is None:
            raise RuntimeError(f"{label}: Expected one non-null result.")

        value = rows[0][0]

        if abs(float(value) - float(total)) > REVENUE_TOLERANCE:
            raise RuntimeError(f"{label}: {value} != {total}")

        print(f"[PASS] {label}: {value:,.2f}")

    print(f"[PASS] Source revenue: {total:,.2f}")
    print("[PASS] All revenue reconciliation checks")


def export_results(con: duckdb.DuckDBPyConnection) -> None:
    """Export validated analytical views to CSV files."""
    for view in VIEWS:
        frame = con.execute(f"SELECT * FROM {view}").df()

        if frame.empty:
            raise RuntimeError(f"Empty result: {view}")

        destination = OUT / f"{view[3:]}.csv"

        frame.to_csv(
            destination,
            index=False,
            encoding="utf-8",
        )

        if not destination.is_file():
            raise RuntimeError(f"Export failed: {destination.name}")

        print(f"[PASS] Exported {destination.name}: {len(frame):,} rows")

    print(f"[PASS] Total Batch 02 exports: {len(VIEWS)}")


def main() -> None:
    """Run SQL scripts, validate results, and export deliverables."""
    print("=" * 65)
    print("CYNARIS SOLUTIONS - WEEK 01 SQL BATCH 02")
    print("DAY 3 AND DAY 4 IMPLEMENTATION")
    print("=" * 65)

    if not DB.is_file():
        raise FileNotFoundError(DB)

    OUT.mkdir(parents=True, exist_ok=True)

    print(f"DuckDB version: {duckdb.__version__}")
    print(f"Database: {DB.name}")

    with duckdb.connect(str(DB)) as con:
        # Workaround for the perfect hash aggregation error.
        # This setting applies only to the current connection.
        con.execute("SET perfect_ht_threshold = 0")

        print("[PASS] DuckDB aggregation workaround applied")

        con.execute("BEGIN TRANSACTION")

        try:
            print("\n--- SQL EXECUTION ---")
            execute_sql_files(con)

            print("\n--- REVENUE VALIDATION ---")
            validate_results(con)

            con.execute("COMMIT")

        except Exception:
            con.execute("ROLLBACK")
            raise

        print("\n--- CSV EXPORTS ---")
        export_results(con)

    print("=" * 65)
    print("SQL BATCH 02 VALIDATION PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
