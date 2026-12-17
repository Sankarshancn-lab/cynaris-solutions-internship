"""Reusable Superstore data cleaning and validation pipeline."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

WEEK = Path(__file__).resolve().parents[1]
SOURCE = WEEK.parent / "data/processed/superstore_cleaned.csv"

EXPORTS = WEEK / "outputs/exports"
CLEANED = EXPORTS / "clean_data.csv"
AUDIT = EXPORTS / "cleaning_audit.json"

REQUIRED_COLUMNS = (
    "row_id",
    "order_id",
    "order_date",
    "ship_date",
    "ship_mode",
    "customer_id",
    "customer_name",
    "segment",
    "country",
    "city",
    "state",
    "postal_code",
    "region",
    "product_id",
    "category",
    "sub_category",
    "product_name",
    "sales",
    "quantity",
    "discount",
    "profit",
)

NUMERICAL_COLUMNS = (
    "sales",
    "quantity",
    "discount",
    "profit",
)

DATE_COLUMNS = (
    "order_date",
    "ship_date",
)

IDENTIFIER_COLUMNS = (
    "row_id",
    "order_id",
    "customer_id",
    "product_id",
    "postal_code",
)

TEXT_COLUMNS = tuple(
    column
    for column in REQUIRED_COLUMNS
    if column not in NUMERICAL_COLUMNS + DATE_COLUMNS + ("row_id",)
)


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize column names without modifying the input."""
    cleaned = frame.copy(deep=True)

    cleaned.columns = (
        cleaned.columns.str.strip()
        .str.lower()
        .str.replace(r"[^a-z0-9]+", "_", regex=True)
        .str.strip("_")
    )

    if cleaned.columns.duplicated().any():
        raise ValueError("Duplicate column names after normalization")

    return cleaned


def validate_schema(frame: pd.DataFrame) -> None:
    """Ensure that the expected Superstore schema is available."""
    missing = set(REQUIRED_COLUMNS) - set(frame.columns)

    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    if frame.empty:
        raise ValueError("Dataset must not be empty")


def remove_duplicates(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, int]:
    """Remove exact duplicate records only."""
    duplicates = int(frame.duplicated().sum())

    cleaned = frame.drop_duplicates().copy()

    return cleaned, duplicates


def clean_text(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize text fields without inventing missing values."""
    cleaned = frame.copy()

    for column in TEXT_COLUMNS:
        cleaned[column] = (
            cleaned[column].astype("string").str.strip().replace("", pd.NA)
        )

    return cleaned


def impute_numeric(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Impute missing business measurements using column medians."""
    cleaned = frame.copy()

    imputation_counts = {}

    for column in NUMERICAL_COLUMNS:
        values = pd.to_numeric(
            cleaned[column],
            errors="raise",
        )

        observed = values.dropna()

        if not np.isfinite(observed).all():
            raise ValueError(f"Nonfinite values detected in {column}")

        missing = int(values.isna().sum())

        if missing:
            if observed.empty:
                raise ValueError(f"Cannot impute entirely missing column: {column}")
            median = values.median()

            if pd.isna(median):
                raise ValueError(f"Cannot impute entirely missing column: {column}")

            if column == "quantity":
                median = np.floor(median + 0.5)

            values = values.fillna(median)

        cleaned[column] = values
        imputation_counts[column] = missing

    return cleaned, imputation_counts


def convert_dates(frame: pd.DataFrame) -> pd.DataFrame:
    """Convert date fields using strict parsing."""
    cleaned = frame.copy()

    for column in DATE_COLUMNS:
        cleaned[column] = pd.to_datetime(
            cleaned[column],
            format="%Y-%m-%d",
            errors="raise",
        )

    return cleaned


def correct_data_types(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Apply appropriate business data types."""
    cleaned = frame.copy()

    for column in ("sales", "discount", "profit"):
        cleaned[column] = cleaned[column].astype("float64")

    for column in ("row_id", "quantity"):
        values = pd.to_numeric(
            cleaned[column],
            errors="raise",
        )

        if values.isna().any():
            raise ValueError(f"Missing integer values in {column}")

        if not np.isfinite(values).all():
            raise ValueError(f"Nonfinite integer values in {column}")

        if not np.equal(
            values,
            np.floor(values),
        ).all():
            raise ValueError(f"Noninteger values in {column}")

        cleaned[column] = values.astype("int64")

    return cleaned


def validate_business_rules(
    frame: pd.DataFrame,
) -> None:
    """Reject invalid data while preserving legitimate losses."""
    required = frame[list(REQUIRED_COLUMNS)]

    if required.isna().any().any():
        raise ValueError("Missing required values remain after cleaning")

    if not frame["row_id"].is_unique:
        raise ValueError("Row identifiers must be unique")

    if (frame["row_id"] <= 0).any():
        raise ValueError("Row identifiers must be positive")

    if (frame["sales"] < 0).any():
        raise ValueError("Sales must be nonnegative")

    if (frame["quantity"] <= 0).any():
        raise ValueError("Quantity must be positive")

    if not frame["discount"].between(0, 1).all():
        raise ValueError("Discount must be between zero and one")

    if (frame["ship_date"] < frame["order_date"]).any():
        raise ValueError("Shipping dates cannot precede order dates")

    if not frame["postal_code"].str.fullmatch(r"\d{5}").all():
        raise ValueError("Postal codes must contain five digits")


def clean_dataset(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    """Execute the complete cleaning pipeline."""
    input_rows = len(frame)

    cleaned = normalize_columns(frame)

    validate_schema(cleaned)

    cleaned = cleaned[list(REQUIRED_COLUMNS)].copy()

    missing_before = int(cleaned.isna().sum().sum())

    cleaned = clean_text(cleaned)

    cleaned, duplicates_removed = remove_duplicates(cleaned)

    cleaned, imputation_counts = impute_numeric(cleaned)

    cleaned = convert_dates(cleaned)

    cleaned = correct_data_types(cleaned)

    cleaned["postal_code"] = cleaned["postal_code"].str.zfill(5)

    validate_business_rules(cleaned)

    cleaned = cleaned.reset_index(drop=True)

    audit = {
        "input_rows": input_rows,
        "output_rows": len(cleaned),
        "output_columns": len(cleaned.columns),
        "missing_values_before": missing_before,
        "missing_values_after": int(cleaned.isna().sum().sum()),
        "duplicates_removed": duplicates_removed,
        "duplicates_after": int(cleaned.duplicated().sum()),
        "numeric_imputations": imputation_counts,
        "total_imputed_values": sum(imputation_counts.values()),
        "total_revenue": float(cleaned["sales"].sum()),
        "total_profit": float(cleaned["profit"].sum()),
        "unique_orders": int(cleaned["order_id"].nunique()),
        "unique_customers": int(cleaned["customer_id"].nunique()),
        "negative_profit_records": int((cleaned["profit"] < 0).sum()),
    }

    if len(cleaned) != input_rows - duplicates_removed:
        raise ValueError("Unexpected row-count change during cleaning")

    return cleaned, audit


def run(source: Path = SOURCE) -> dict:
    """Clean the existing dataset and export auditable results."""
    if source.resolve() == CLEANED.resolve():
        raise ValueError("Source and cleaned output must be different files")

    frame = pd.read_csv(
        source,
        dtype={"postal_code": "string"},
    )

    cleaned, audit = clean_dataset(frame)

    EXPORTS.mkdir(
        parents=True,
        exist_ok=True,
    )

    cleaned.to_csv(
        CLEANED,
        index=False,
        date_format="%Y-%m-%d",
    )

    AUDIT.write_text(
        json.dumps(
            audit,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print("DATA CLEANING PIPELINE PASSED")
    print(json.dumps(audit, indent=2))

    return audit


if __name__ == "__main__":
    run()
