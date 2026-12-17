"""Automated Superstore data quality checks and outlier reporting."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from data_cleaning import (
    AUDIT,
    CLEANED,
    DATE_COLUMNS,
    EXPORTS,
    NUMERICAL_COLUMNS,
    REQUIRED_COLUMNS,
    TEXT_COLUMNS,
)

WEEK = Path(__file__).resolve().parents[1]
REPORTS = WEEK / "reports"

EXPECTED_REVENUE = 2297200.8603
EXPECTED_PROFIT = 286397.0217
EXPECTED_ROWS = 9994

Z_THRESHOLD = 3.0


def load_cleaned_data(
    path: Path = CLEANED,
) -> pd.DataFrame:
    """Load cleaned data while preserving postal-code formatting."""
    return pd.read_csv(
        path,
        dtype={column: "string" for column in TEXT_COLUMNS},
        parse_dates=list(DATE_COLUMNS),
    )


def detect_zscore_outliers(
    frame: pd.DataFrame,
    threshold: float = Z_THRESHOLD,
) -> pd.DataFrame:
    """Flag observations exceeding the specified population z-score."""
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Threshold must be finite and positive")

    records = []

    for column in NUMERICAL_COLUMNS:
        values = pd.to_numeric(
            frame[column],
            errors="raise",
        ).dropna()

        if not np.isfinite(values).all():
            raise ValueError(f"Nonfinite values detected in {column}")

        mean = values.mean()

        std = values.std(ddof=0)

        if len(values) < 2 or std == 0:
            flags = pd.Series(
                False,
                index=values.index,
            )
        else:
            scores = (values - mean) / std
            flags = scores.abs() > threshold

        count = int(flags.sum())

        records.append(
            {
                "column": column,
                "observations": len(values),
                "mean": mean,
                "population_std": std,
                "lower_bound": mean - threshold * std,
                "upper_bound": mean + threshold * std,
                "outlier_count": count,
                "outlier_pct": (count / len(values) * 100 if len(values) else 0.0),
                "threshold": threshold,
            }
        )

    return pd.DataFrame(records)


def data_quality_checks(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Generate PASS or FAIL results for explicit quality rules."""
    records = []

    def add(
        check: str,
        column: str,
        actual: object,
        expected: str,
        passed: bool,
        severity: str = "ERROR",
    ) -> None:
        records.append(
            {
                "check": check,
                "column": column,
                "actual": str(actual),
                "expected": expected,
                "severity": severity,
                "status": "PASS" if passed else "FAIL",
            }
        )

    missing_columns = set(REQUIRED_COLUMNS) - set(frame.columns)

    add(
        "required_schema",
        "dataset",
        sorted(missing_columns),
        "No missing required columns",
        not missing_columns,
    )

    add(
        "nonempty_dataset",
        "dataset",
        len(frame),
        "At least one record",
        len(frame) > 0,
    )

    if missing_columns or frame.empty:
        return pd.DataFrame(records)

    for column in REQUIRED_COLUMNS:
        missing = int(frame[column].isna().sum())

        add(
            "missing_values",
            column,
            missing,
            "0",
            missing == 0,
        )

    duplicates = int(frame.duplicated().sum())

    add(
        "duplicate_records",
        "dataset",
        duplicates,
        "0",
        duplicates == 0,
    )

    add(
        "unique_row_identifiers",
        "row_id",
        frame["row_id"].nunique(),
        str(len(frame)),
        frame["row_id"].is_unique,
    )

    positive_ids = bool((pd.to_numeric(frame["row_id"], errors="coerce") > 0).all())

    add(
        "positive_row_identifiers",
        "row_id",
        positive_ids,
        "True",
        positive_ids,
    )

    for column in NUMERICAL_COLUMNS:
        valid = pd.api.types.is_numeric_dtype(frame[column])

        add(
            "numeric_data_type",
            column,
            frame[column].dtype,
            "Numeric dtype",
            valid,
        )

        values = pd.to_numeric(
            frame[column],
            errors="coerce",
        )

        finite = bool(np.isfinite(values).all())

        add(
            "finite_numeric_values",
            column,
            finite,
            "True",
            finite,
        )

    for column in ("quantity", "row_id"):
        valid = pd.api.types.is_integer_dtype(frame[column])

        add(
            "integer_data_type",
            column,
            frame[column].dtype,
            "Integer dtype",
            valid,
        )

    for column in DATE_COLUMNS:
        valid = pd.api.types.is_datetime64_any_dtype(frame[column])

        add(
            "datetime_data_type",
            column,
            frame[column].dtype,
            "Datetime dtype",
            valid,
        )

    for column in TEXT_COLUMNS:
        valid = isinstance(
            frame[column].dtype,
            pd.StringDtype,
        )

        add(
            "text_data_type",
            column,
            frame[column].dtype,
            "String dtype",
            valid,
        )

        blank = int(frame[column].astype("string").str.strip().eq("").sum())

        add(
            "blank_text_values",
            column,
            blank,
            "0",
            blank == 0,
        )

    sales = pd.to_numeric(
        frame["sales"],
        errors="coerce",
    )

    quantity = pd.to_numeric(
        frame["quantity"],
        errors="coerce",
    )

    discount = pd.to_numeric(
        frame["discount"],
        errors="coerce",
    )

    add(
        "nonnegative_sales",
        "sales",
        int((sales < 0).sum()),
        "0 negative values",
        bool(sales.ge(0).all()),
    )

    add(
        "positive_quantity",
        "quantity",
        int((quantity <= 0).sum()),
        "0 nonpositive values",
        bool(quantity.gt(0).all()),
    )

    add(
        "valid_discount_range",
        "discount",
        int((~discount.between(0, 1)).sum()),
        "All values between 0 and 1",
        bool(discount.between(0, 1).all()),
    )

    order_dates = pd.to_datetime(
        frame["order_date"],
        errors="coerce",
    )

    ship_dates = pd.to_datetime(
        frame["ship_date"],
        errors="coerce",
    )

    chronology = ship_dates.ge(order_dates)

    add(
        "shipping_chronology",
        "ship_date",
        int((~chronology).sum()),
        "0 invalid shipping dates",
        bool(chronology.all()),
    )

    postal = frame["postal_code"].astype("string").str.fullmatch(r"\d{5}").fillna(False)

    add(
        "postal_code_format",
        "postal_code",
        int((~postal).sum()),
        "Five-digit text",
        bool(postal.all()),
    )

    return pd.DataFrame(records)


def reference_checks(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Reconcile the production dataset with validated references."""
    revenue = float(frame["sales"].sum())
    profit = float(frame["profit"].sum())

    checks = (
        (
            "reference_row_count",
            len(frame),
            EXPECTED_ROWS,
            len(frame) == EXPECTED_ROWS,
        ),
        (
            "reference_revenue",
            revenue,
            EXPECTED_REVENUE,
            np.isclose(
                revenue,
                EXPECTED_REVENUE,
                rtol=0,
                atol=1e-6,
            ),
        ),
        (
            "reference_profit",
            profit,
            EXPECTED_PROFIT,
            np.isclose(
                profit,
                EXPECTED_PROFIT,
                rtol=0,
                atol=1e-6,
            ),
        ),
    )

    return pd.DataFrame(
        [
            {
                "check": name,
                "column": "dataset",
                "actual": str(actual),
                "expected": str(expected),
                "severity": "ERROR",
                "status": "PASS" if passed else "FAIL",
            }
            for name, actual, expected, passed in checks
        ]
    )


def create_report(
    frame: pd.DataFrame,
    quality: pd.DataFrame,
    outliers: pd.DataFrame,
    audit: dict,
) -> None:
    """Write the consolidated Day 4 technical report."""
    passed = int(quality["status"].eq("PASS").sum())

    failed = int(quality["status"].eq("FAIL").sum())

    overall = "PASS" if failed == 0 else "FAIL"

    outlier_rows = "\n".join(
        f"| {row.column} | {row.outlier_count:,} | {row.outlier_pct:.2f}% |"
        for row in outliers.itertuples(index=False)
    )

    report = f"""# Day 4 - Data Cleaning and Data Quality

## 1. Objectives

- Develop a reusable data cleaning pipeline.
- Normalize column names and data types.
- Remove exact duplicate records.
- Impute missing numerical business values.
- Generate automated data quality reports.
- Identify statistical outliers using z-scores.

## 2. W2D4T1 - Cleaning Pipeline

The existing Week 1 processed dataset is used as input.

Neither the original raw dataset nor the Week 1 processed
dataset is overwritten.

### Cleaning methodology

1. Normalize column names.
2. Validate the required schema.
3. Strip whitespace from text fields.
4. Remove exact duplicates.
5. Impute missing numerical values using medians.
6. Convert date columns.
7. Correct numerical and identifier data types.
8. Preserve five-digit postal-code formatting.
9. Validate business rules.
10. Export the cleaned dataset and cleaning audit.

Missing identifiers and dates are rejected rather than invented.

Missing quantity values use the median rounded to the nearest
integer, with half values rounded upward.

### Cleaning results

| Metric | Result |
|---|---:|
| Input rows | {audit["input_rows"]:,} |
| Output rows | {audit["output_rows"]:,} |
| Output columns | {audit["output_columns"]} |
| Missing values before | {audit["missing_values_before"]} |
| Missing values after | {audit["missing_values_after"]} |
| Duplicates removed | {audit["duplicates_removed"]} |
| Duplicates after | {audit["duplicates_after"]} |
| Numerical imputations | {audit["total_imputed_values"]} |

The production dataset was already cleaned during Week 1.
No artificial missing values or duplicate records are introduced.

Cleaning behavior is demonstrated using separate synthetic
test fixtures.

## 3. W2D4T2 - Automated Data Quality

| Metric | Result |
|---|---:|
| Quality checks | {len(quality)} |
| Passed checks | {passed} |
| Failed checks | {failed} |
| Overall status | {overall} |

The checks cover missing values, duplicate records, schema,
data types, financial validity, shipping dates and identifiers.

## 4. Three-Standard-Deviation Outlier Analysis

Population z-score:

z = (value - mean) / population standard deviation

Observations with absolute z-score greater than 3 are flagged.

Constant columns produce no statistical outlier flags.

| Variable | Flagged observations | Percentage |
|---|---:|---:|
{outlier_rows}

Statistical outliers are advisory findings.

They are not automatically classified as data errors
and are not removed.

The distribution of sales and profit is highly skewed,
so z-score flags should be interpreted alongside the
IQR analysis performed on Day 3.

## 5. Financial Reconciliation

| Metric | Result |
|---|---:|
| Revenue | {frame["sales"].sum():,.4f} |
| Profit | {frame["profit"].sum():,.4f} |
| Unique orders | {frame["order_id"].nunique():,} |
| Unique customers | {frame["customer_id"].nunique():,} |
| Negative-profit records | {(frame["profit"] < 0).sum():,} |

Legitimate negative-profit transactions are preserved.

## 6. Deliverables

- clean_data.csv
- cleaning_audit.json
- dq_report.csv
- zscore_outliers.csv
- Reusable cleaning script
- Automated quality validation script
- Automated tests

## 7. Conclusion

The cleaning pipeline produces an auditable dataset and
the automated data quality process distinguishes invalid
business records from legitimate statistical anomalies.

Final submission readiness is established after automated
tests and deliverable verification.
"""

    REPORTS.mkdir(
        parents=True,
        exist_ok=True,
    )

    (REPORTS / "day04_data_quality_report.md").write_text(
        report,
        encoding="utf-8",
    )


def run() -> dict:
    """Execute production data quality validation."""
    frame = load_cleaned_data()

    quality = data_quality_checks(frame)

    if quality["status"].eq("FAIL").any():
        quality.to_csv(
            EXPORTS / "dq_report.csv",
            index=False,
        )

        raise ValueError("Core data quality checks failed")

    quality = pd.concat(
        [
            quality,
            reference_checks(frame),
        ],
        ignore_index=True,
    )

    outliers = detect_zscore_outliers(frame)

    quality.to_csv(
        EXPORTS / "dq_report.csv",
        index=False,
    )

    outliers.to_csv(
        EXPORTS / "zscore_outliers.csv",
        index=False,
    )

    audit = json.loads(AUDIT.read_text(encoding="utf-8"))

    create_report(
        frame,
        quality,
        outliers,
        audit,
    )

    failed = int(quality["status"].eq("FAIL").sum())

    results = {
        "records": len(frame),
        "checks": len(quality),
        "passed": int(quality["status"].eq("PASS").sum()),
        "failed": failed,
        "revenue": float(frame["sales"].sum()),
        "profit": float(frame["profit"].sum()),
    }

    print(
        json.dumps(
            results,
            indent=2,
        )
    )

    print("\nZSCORE OUTLIER SUMMARY")

    print(
        outliers[
            [
                "column",
                "outlier_count",
                "outlier_pct",
            ]
        ].to_string(index=False)
    )

    if failed:
        raise ValueError(f"{failed} data quality checks failed")

    print("\nDATA QUALITY VALIDATION PASSED")

    return results


if __name__ == "__main__":
    run()
