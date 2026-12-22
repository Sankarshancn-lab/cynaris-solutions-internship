"""Generate and validate the Superstore star schema."""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WEEK = ROOT / "week-03-data-visualization-dashboards"

SOURCE = (
    ROOT / "week-02-python-data-analysis" / "outputs" / "exports" / "clean_data.csv"
)

EXPORT_DIR = WEEK / "outputs" / "exports"
REPORT_DIR = WEEK / "reports"

PRODUCT_COLUMNS = [
    "product_id",
    "product_name",
    "category",
    "sub_category",
]

CUSTOMER_COLUMNS = [
    "customer_id",
    "customer_name",
    "segment",
]

GEOGRAPHY_COLUMNS = [
    "country",
    "region",
    "state",
    "city",
    "postal_code",
]


def load_source() -> pd.DataFrame:
    """Load and validate the source dataset."""
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)

    df = pd.read_csv(
        SOURCE,
        dtype={"postal_code": str},
        parse_dates=["order_date", "ship_date"],
    )

    if df.shape != (9994, 21):
        raise ValueError(f"Unexpected source shape: {df.shape}")

    if df.isna().any().any():
        raise ValueError("Missing source values detected.")

    if df.duplicated().any():
        raise ValueError("Duplicate source rows detected.")

    if not df["row_id"].is_unique:
        raise ValueError("Source row IDs are not unique.")

    return df


def build_dimension(
    df: pd.DataFrame,
    columns: list[str],
    key: str,
) -> pd.DataFrame:
    """Create a deterministic dimension with unique surrogate keys."""
    dimension = (
        df[columns].drop_duplicates().sort_values(columns).reset_index(drop=True)
    )

    dimension.insert(
        0,
        key,
        range(1, len(dimension) + 1),
    )

    return dimension


def build_date_dimension(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Create a continuous calendar covering complete years."""
    start_year = df["order_date"].min().year
    end_year = df["order_date"].max().year

    dates = pd.date_range(
        start=f"{start_year}-01-01",
        end=f"{end_year}-12-31",
        freq="D",
    )

    calendar = pd.DataFrame({"Date": dates})

    calendar["Year"] = calendar["Date"].dt.year
    calendar["Quarter"] = "Q" + calendar["Date"].dt.quarter.astype(str)
    calendar["Month"] = calendar["Date"].dt.month_name()
    calendar["MonthNumber"] = calendar["Date"].dt.month
    calendar["YearMonth"] = calendar["Date"].dt.strftime("%Y-%m")

    calendar["YearMonthSort"] = calendar["Year"] * 100 + calendar["MonthNumber"]

    calendar["Day"] = calendar["Date"].dt.day

    return calendar


def build_fact(
    df: pd.DataFrame,
    product: pd.DataFrame,
    customer: pd.DataFrame,
    geography: pd.DataFrame,
) -> pd.DataFrame:
    """Generate the transaction-grain sales fact table."""
    fact = df.merge(
        product,
        on=PRODUCT_COLUMNS,
        how="left",
        validate="many_to_one",
    )

    fact = fact.merge(
        customer,
        on=CUSTOMER_COLUMNS,
        how="left",
        validate="many_to_one",
    )

    fact = fact.merge(
        geography,
        on=GEOGRAPHY_COLUMNS,
        how="left",
        validate="many_to_one",
    )

    columns = [
        "row_id",
        "order_id",
        "order_date",
        "ship_date",
        "ship_mode",
        "ProductKey",
        "CustomerKey",
        "GeographyKey",
        "sales",
        "quantity",
        "discount",
        "profit",
    ]

    return fact[columns].copy()


def validate_model(
    source: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
) -> dict:
    """Validate model cardinality, integrity and business KPIs."""
    fact = tables["FactSales"]

    checks = {
        "fact_row_count": len(fact) == len(source),
        "unique_fact_rows": fact["row_id"].is_unique,
        "no_missing_fact_values": not fact.isna().any().any(),
        "revenue_reconciliation": (round(fact["sales"].sum(), 2) == 2297200.86),
        "profit_reconciliation": (round(fact["profit"].sum(), 2) == 286397.02),
        "order_reconciliation": (fact["order_id"].nunique() == 5009),
        "quantity_reconciliation": (fact["quantity"].sum() == 37873),
        "unique_dates": tables["DimDate"]["Date"].is_unique,
        "date_key_integrity": bool(
            fact["order_date"].isin(tables["DimDate"]["Date"]).all()
        ),
    }

    relationships = {
        "DimProduct": "ProductKey",
        "DimCustomer": "CustomerKey",
        "DimGeography": "GeographyKey",
    }

    for name, key in relationships.items():
        checks[f"{name}_unique_key"] = tables[name][key].is_unique
        checks[f"{name}_referential_integrity"] = bool(
            fact[key].isin(tables[name][key]).all()
        )

    checks = {name: bool(result) for name, result in checks.items()}

    failures = [name for name, result in checks.items() if not result]

    if failures:
        raise ValueError(f"Data model validation failed: {failures}")

    return {
        "status": "PASS",
        "table_counts": {name: len(table) for name, table in tables.items()},
        "kpis": {
            "revenue": float(round(fact["sales"].sum(), 2)),
            "profit": float(round(fact["profit"].sum(), 2)),
            "orders": int(fact["order_id"].nunique()),
            "quantity": int(fact["quantity"].sum()),
        },
        "checks": checks,
    }


def main() -> None:
    """Execute the star schema generation pipeline."""
    source = load_source()

    product = build_dimension(
        source,
        PRODUCT_COLUMNS,
        "ProductKey",
    )

    customer = build_dimension(
        source,
        CUSTOMER_COLUMNS,
        "CustomerKey",
    )

    geography = build_dimension(
        source,
        GEOGRAPHY_COLUMNS,
        "GeographyKey",
    )

    dates = build_date_dimension(source)

    fact = build_fact(
        source,
        product,
        customer,
        geography,
    )

    tables = {
        "FactSales": fact,
        "DimProduct": product,
        "DimCustomer": customer,
        "DimGeography": geography,
        "DimDate": dates,
    }

    report = validate_model(source, tables)

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    for name, table in tables.items():
        destination = EXPORT_DIR / f"{name}.csv"

        table.to_csv(
            destination,
            index=False,
            date_format="%Y-%m-%d",
            encoding="utf-8",
        )

        print(f"[PASS] {name}: {len(table):,} records")

    report_path = REPORT_DIR / "star_schema_validation.json"

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print("STAR SCHEMA GENERATION")
    print("=" * 60)

    for name, result in report["checks"].items():
        print(f"[{'PASS' if result else 'FAIL'}] {name}")

    print("\nVALIDATION: PASS")


if __name__ == "__main__":
    main()
