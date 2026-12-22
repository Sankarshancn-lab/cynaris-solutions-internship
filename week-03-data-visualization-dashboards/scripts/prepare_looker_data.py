"""Prepare and validate data sources for Looker Studio dashboards."""

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WEEK = ROOT / "week-03-data-visualization-dashboards"

SOURCE = (
    ROOT / "week-02-python-data-analysis" / "outputs" / "exports" / "clean_data.csv"
)

EXPORT_DIR = WEEK / "outputs" / "exports"
REPORT_DIR = WEEK / "reports"

EXPECTED_ROWS = 9994
EXPECTED_REVENUE = 2297200.86
EXPECTED_PROFIT = 286397.02

MONTHLY_TARGET = 50000.0


def validate_source(df: pd.DataFrame) -> None:
    """Validate the source dataset against known control totals."""

    required = {
        "row_id",
        "order_id",
        "order_date",
        "region",
        "category",
        "sales",
        "profit",
    }

    missing = required.difference(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    checks = {
        "row_count": len(df) == EXPECTED_ROWS,
        "unique_row_ids": df["row_id"].is_unique,
        "missing_values": not df.isna().any().any(),
        "duplicate_rows": not df.duplicated().any(),
        "revenue": round(df["sales"].sum(), 2) == EXPECTED_REVENUE,
        "profit": round(df["profit"].sum(), 2) == EXPECTED_PROFIT,
    }

    for name, passed in checks.items():
        if not passed:
            raise ValueError(f"Source validation failed: {name}")

        print(f"[PASS] {name}")


def build_monthly_actuals(df: pd.DataFrame) -> pd.DataFrame:
    """Generate monthly business KPIs using DuckDB SQL."""

    query = """
        SELECT
            CAST(
                DATE_TRUNC('month', order_date)
                AS DATE
            ) AS month_start,
            SUM(CAST(sales AS DECIMAL(18, 4))) AS actual_revenue,
            SUM(CAST(profit AS DECIMAL(18, 4))) AS actual_profit,
            COUNT(DISTINCT order_id) AS total_orders,
            SUM(quantity) AS total_quantity
        FROM sales_data
        GROUP BY 1
        ORDER BY 1
    """

    with duckdb.connect() as connection:
        connection.register("sales_data", df)
        return connection.execute(query).fetchdf()


def build_targets(actuals: pd.DataFrame) -> pd.DataFrame:
    """Create illustrative monthly planning targets."""

    return pd.DataFrame(
        {
            "month_start": actuals["month_start"],
            "target_revenue": MONTHLY_TARGET,
        }
    )


def validate_exports(
    actuals: pd.DataFrame,
    targets: pd.DataFrame,
) -> dict:
    """Validate monthly coverage, join integrity and KPI totals."""

    expected_months = pd.date_range(
        "2014-01-01",
        "2017-12-01",
        freq="MS",
    )

    merged = actuals.merge(
        targets,
        on="month_start",
        how="left",
        validate="one_to_one",
    )

    checks = {
        "monthly_actuals": len(actuals) == 48,
        "monthly_targets": len(targets) == 48,
        "complete_month_coverage": (
            actuals["month_start"].tolist() == expected_months.tolist()
        ),
        "unique_month_keys": actuals["month_start"].is_unique,
        "target_join": merged["target_revenue"].notna().all(),
        "revenue_reconciliation": (
            round(actuals["actual_revenue"].sum(), 2) == EXPECTED_REVENUE
        ),
        "profit_reconciliation": (
            round(actuals["actual_profit"].sum(), 2) == EXPECTED_PROFIT
        ),
    }

    for name, passed in checks.items():
        if not passed:
            raise ValueError(f"Export validation failed: {name}")

        print(f"[PASS] {name}")

    merged["revenue_variance"] = merged["actual_revenue"] - merged["target_revenue"]

    merged["target_attainment"] = merged["actual_revenue"] / merged["target_revenue"]

    merged["target_status"] = merged["revenue_variance"].map(
        lambda value: "Met or above target" if value >= 0 else "Below target"
    )

    merged.to_csv(
        EXPORT_DIR / "looker_blend_validation.csv",
        index=False,
        date_format="%Y-%m-%d",
    )

    return {
        "status": "PASS",
        "months": len(actuals),
        "total_revenue": round(float(actuals["actual_revenue"].sum()), 2),
        "total_profit": round(float(actuals["actual_profit"].sum()), 2),
        "monthly_target": MONTHLY_TARGET,
        "total_target": float(targets["target_revenue"].sum()),
        "months_meeting_target": int((merged["revenue_variance"] >= 0).sum()),
        "months_below_target": int((merged["revenue_variance"] < 0).sum()),
        "target_assumption": (
            "Illustrative monthly planning target. "
            "Not an actual company-approved target."
        ),
        "checks": {name: bool(passed) for name, passed in checks.items()},
    }


def main() -> None:
    """Execute the complete data preparation workflow."""

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(
        SOURCE,
        dtype={"postal_code": str},
        parse_dates=["order_date", "ship_date"],
    )

    validate_source(df)

    actuals = build_monthly_actuals(df)
    targets = build_targets(actuals)

    report = validate_exports(actuals, targets)

    actuals.to_csv(
        EXPORT_DIR / "looker_monthly_actuals.csv",
        index=False,
        date_format="%Y-%m-%d",
    )

    targets.to_csv(
        EXPORT_DIR / "looker_monthly_targets.csv",
        index=False,
        date_format="%Y-%m-%d",
    )

    report_path = REPORT_DIR / "looker_data_validation.json"

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print("LOOKER STUDIO DATA PREPARATION")
    print("=" * 60)

    print(f"Transactions: {len(df):,}")
    print(f"Monthly periods: {len(actuals)}")
    print(f"Actual revenue: ${report['total_revenue']:,.2f}")
    print(f"Total target: ${report['total_target']:,.2f}")
    print(f"Months meeting target: {report['months_meeting_target']}")
    print(f"Months below target: {report['months_below_target']}")
    print(f"Validation report: {report_path}")
    print("LOOKER DATA PREPARATION: PASS")


if __name__ == "__main__":
    main()
