"""Regression and edge-case tests for Day 4 data quality."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from data_cleaning import (  # noqa: E402
    clean_dataset,
    convert_dates,
    correct_data_types,
    impute_numeric,
    normalize_columns,
    remove_duplicates,
    validate_schema,
)
from data_quality_report import (  # noqa: E402
    data_quality_checks,
    detect_zscore_outliers,
)


@pytest.fixture
def transactions() -> pd.DataFrame:
    """Create valid synthetic Superstore records."""
    return pd.DataFrame(
        {
            "row_id": [1, 2, 3],
            "order_id": ["O1", "O2", "O3"],
            "order_date": [
                "2017-01-01",
                "2017-01-02",
                "2017-01-03",
            ],
            "ship_date": [
                "2017-01-03",
                "2017-01-04",
                "2017-01-05",
            ],
            "ship_mode": ["Standard Class"] * 3,
            "customer_id": ["C1", "C2", "C3"],
            "customer_name": ["A", "B", "C"],
            "segment": ["Consumer"] * 3,
            "country": ["United States"] * 3,
            "city": ["Boston"] * 3,
            "state": ["Massachusetts"] * 3,
            "postal_code": ["02108"] * 3,
            "region": ["East"] * 3,
            "product_id": ["P1", "P2", "P3"],
            "category": ["Technology"] * 3,
            "sub_category": ["Phones"] * 3,
            "product_name": ["Product"] * 3,
            "sales": [100.0, 200.0, 300.0],
            "quantity": [1, 2, 3],
            "discount": [0.0, 0.1, 0.2],
            "profit": [-10.0, 20.0, 30.0],
        }
    )


def test_column_normalization() -> None:
    """Normalize whitespace, case and punctuation."""
    frame = pd.DataFrame(
        {
            "Order Date": ["2017-01-01"],
            " Sub-Category ": ["Phones"],
        }
    )

    result = normalize_columns(frame)

    assert list(result.columns) == [
        "order_date",
        "sub_category",
    ]


def test_duplicate_column_names() -> None:
    """Reject ambiguous normalized column names."""
    frame = pd.DataFrame(
        [[1, 2]],
        columns=["Order ID", "order-id"],
    )

    with pytest.raises(
        ValueError,
        match="Duplicate column",
    ):
        normalize_columns(frame)


def test_duplicate_removal(
    transactions: pd.DataFrame,
) -> None:
    """Remove exact duplicate records."""
    frame = pd.concat(
        [transactions, transactions.iloc[[0]]],
        ignore_index=True,
    )

    cleaned, count = remove_duplicates(frame)

    assert count == 1
    assert len(cleaned) == 3


def test_median_imputation(
    transactions: pd.DataFrame,
) -> None:
    """Use the median of observed values."""
    frame = transactions.copy()

    frame.loc[1, "sales"] = np.nan

    cleaned, counts = impute_numeric(frame)

    assert cleaned.loc[1, "sales"] == pytest.approx(200)
    assert counts["sales"] == 1


def test_quantity_imputation(
    transactions: pd.DataFrame,
) -> None:
    """Preserve integer semantics for quantity."""
    frame = transactions.copy()

    frame["quantity"] = frame["quantity"].astype(float)

    frame.loc[2, "quantity"] = np.nan

    cleaned, counts = impute_numeric(frame)

    assert cleaned.loc[2, "quantity"] == 2
    assert counts["quantity"] == 1


def test_entirely_missing_column(
    transactions: pd.DataFrame,
) -> None:
    """Reject columns for which no median exists."""
    frame = transactions.copy()

    frame["sales"] = np.nan

    with pytest.raises(
        ValueError,
        match="entirely missing",
    ):
        impute_numeric(frame)


def test_nonfinite_values(
    transactions: pd.DataFrame,
) -> None:
    """Reject infinite numerical values."""
    frame = transactions.copy()

    frame.loc[0, "sales"] = np.inf

    with pytest.raises(
        ValueError,
        match="Nonfinite",
    ):
        impute_numeric(frame)


def test_date_conversion(
    transactions: pd.DataFrame,
) -> None:
    """Convert dates into datetime columns."""
    cleaned = convert_dates(transactions)

    assert pd.api.types.is_datetime64_any_dtype(cleaned["order_date"])

    assert pd.api.types.is_datetime64_any_dtype(cleaned["ship_date"])


def test_invalid_date(
    transactions: pd.DataFrame,
) -> None:
    """Reject invalid dates instead of guessing."""
    frame = transactions.copy()

    frame.loc[0, "order_date"] = "invalid"

    with pytest.raises(ValueError):
        convert_dates(frame)


def test_numeric_types(
    transactions: pd.DataFrame,
) -> None:
    """Apply float and integer data types."""
    cleaned = correct_data_types(transactions)

    assert pd.api.types.is_integer_dtype(cleaned["quantity"])

    assert pd.api.types.is_float_dtype(cleaned["sales"])


def test_fractional_quantity(
    transactions: pd.DataFrame,
) -> None:
    """Reject invalid fractional quantities."""
    frame = transactions.copy()

    frame["quantity"] = [1.5, 2.0, 3.0]

    with pytest.raises(
        ValueError,
        match="Noninteger",
    ):
        correct_data_types(frame)


def test_missing_schema() -> None:
    """Reject datasets with missing required fields."""
    frame = pd.DataFrame({"sales": [100]})

    with pytest.raises(
        ValueError,
        match="Missing required",
    ):
        validate_schema(frame)


def test_clean_dataset(
    transactions: pd.DataFrame,
) -> None:
    """Verify successful end-to-end cleaning."""
    cleaned, audit = clean_dataset(transactions)

    assert len(cleaned) == 3
    assert audit["output_columns"] == 21
    assert audit["missing_values_after"] == 0
    assert audit["duplicates_removed"] == 0
    assert audit["total_revenue"] == pytest.approx(600)


def test_source_preservation(
    transactions: pd.DataFrame,
) -> None:
    """Ensure cleaning does not mutate the source frame."""
    original = transactions.copy(deep=True)

    clean_dataset(transactions)

    pd.testing.assert_frame_equal(
        transactions,
        original,
    )


def test_negative_profit_preserved(
    transactions: pd.DataFrame,
) -> None:
    """Preserve legitimate negative-profit observations."""
    cleaned, audit = clean_dataset(transactions)

    assert cleaned.loc[0, "profit"] == -10
    assert audit["negative_profit_records"] == 1


def test_postal_code_preservation(
    transactions: pd.DataFrame,
) -> None:
    """Preserve leading zeroes in postal codes."""
    frame = transactions.copy()

    frame["postal_code"] = [2108, 2109, 2110]

    cleaned, _ = clean_dataset(frame)

    assert cleaned.loc[0, "postal_code"] == "02108"


def test_invalid_discount(
    transactions: pd.DataFrame,
) -> None:
    """Reject discounts outside the permitted range."""
    frame = transactions.copy()

    frame.loc[0, "discount"] = 1.5

    with pytest.raises(
        ValueError,
        match="Discount",
    ):
        clean_dataset(frame)


def test_invalid_shipping_chronology(
    transactions: pd.DataFrame,
) -> None:
    """Reject shipping dates earlier than order dates."""
    frame = transactions.copy()

    frame.loc[0, "ship_date"] = "2016-12-31"

    with pytest.raises(
        ValueError,
        match="Shipping dates",
    ):
        clean_dataset(frame)


def test_quality_valid_dataset(
    transactions: pd.DataFrame,
) -> None:
    """All quality rules must pass for valid records."""
    cleaned, _ = clean_dataset(transactions)

    results = data_quality_checks(cleaned)

    assert results["status"].eq("PASS").all()


def test_quality_duplicate_detection(
    transactions: pd.DataFrame,
) -> None:
    """Detect duplicate records in the quality report."""
    cleaned, _ = clean_dataset(transactions)

    invalid = pd.concat(
        [cleaned, cleaned.iloc[[0]]],
        ignore_index=True,
    )

    results = data_quality_checks(invalid)

    check = results.loc[results["check"] == "duplicate_records"]

    assert check.iloc[0]["status"] == "FAIL"


def test_quality_missing_values(
    transactions: pd.DataFrame,
) -> None:
    """Detect missing business measurements."""
    cleaned, _ = clean_dataset(transactions)

    cleaned.loc[0, "sales"] = np.nan

    results = data_quality_checks(cleaned)

    check = results.loc[
        results["check"].eq("missing_values") & results["column"].eq("sales")
    ]

    assert check.iloc[0]["status"] == "FAIL"


def test_zscore_known_outlier() -> None:
    """Detect a known observation beyond three deviations."""
    frame = pd.DataFrame(
        {
            "sales": [10.0] * 20 + [1000.0],
            "quantity": [1] * 21,
            "discount": [0.0] * 21,
            "profit": [5.0] * 21,
        }
    )

    results = detect_zscore_outliers(frame).set_index("column")

    assert results.loc["sales", "outlier_count"] == 1


def test_zscore_constant_columns() -> None:
    """Avoid division by zero for constant observations."""
    frame = pd.DataFrame(
        {
            "sales": [100.0] * 10,
            "quantity": [1] * 10,
            "discount": [0.0] * 10,
            "profit": [5.0] * 10,
        }
    )

    results = detect_zscore_outliers(frame)

    assert results["outlier_count"].sum() == 0


def test_zscore_preserves_input(
    transactions: pd.DataFrame,
) -> None:
    """Outlier reporting must not modify source observations."""
    original = transactions.copy(deep=True)

    detect_zscore_outliers(transactions)

    pd.testing.assert_frame_equal(
        transactions,
        original,
    )


def test_invalid_zscore_threshold(
    transactions: pd.DataFrame,
) -> None:
    """Reject invalid statistical thresholds."""
    with pytest.raises(
        ValueError,
        match="Threshold",
    ):
        detect_zscore_outliers(
            transactions,
            threshold=0,
        )
