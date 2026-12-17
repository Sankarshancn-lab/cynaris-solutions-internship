"""Validate EDA, customer retention and customer segmentation."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from customer_analytics import (  # noqa: E402
    build_segment_profiles,
    cohort_retention,
    correlation_matrix,
    descriptive_statistics,
    iqr_analysis,
    load_customer_data,
    segment_customers,
)


@pytest.fixture
def transactions() -> pd.DataFrame:
    """Provide deterministic customer transactions."""
    return pd.DataFrame(
        {
            "customer_id": ["A", "A", "A", "B", "C", "D"],
            "order_id": ["O1", "O1", "O2", "O3", "O4", "O5"],
            "order_date": pd.to_datetime(
                [
                    "2017-01-01",
                    "2017-01-01",
                    "2017-02-01",
                    "2017-01-04",
                    "2017-02-15",
                    "2017-03-05",
                ]
            ),
            "sales": [100.0, 50.0, 50.0, 100.0, 400.0, 800.0],
            "quantity": [1, 2, 1, 2, 3, 4],
            "discount": [0.0, 0.1, 0.0, 0.2, 0.3, 0.4],
            "profit": [20.0, 10.0, 5.0, -10.0, 50.0, 80.0],
            "region": [
                "East",
                "East",
                "West",
                "West",
                "East",
                "South",
            ],
            "category": [
                "Technology",
                "Furniture",
                "Technology",
                "Furniture",
                "Office Supplies",
                "Technology",
            ],
        }
    )


def test_descriptive_statistics(
    transactions: pd.DataFrame,
) -> None:
    """Verify descriptive statistics for business variables."""
    stats = descriptive_statistics(transactions)

    assert len(stats) == 4
    assert stats.loc["sales", "count"] == 6
    assert stats.loc["sales", "mean"] == pytest.approx(250)


def test_iqr_outlier_detection(
    transactions: pd.DataFrame,
) -> None:
    """Identify a known extreme observation."""
    frame = transactions.copy()
    frame["sales"] = [10, 10, 10, 10, 10, 1000]

    results = iqr_analysis(frame).set_index("variable")

    assert results.loc["sales", "outlier_count"] == 1
    assert results.loc["sales", "upper_outliers"] == 1


def test_outlier_analysis_preserves_records(
    transactions: pd.DataFrame,
) -> None:
    """Ensure analysis does not delete or modify records."""
    original = transactions.copy(deep=True)

    iqr_analysis(transactions)

    pd.testing.assert_frame_equal(
        transactions,
        original,
    )


def test_correlation_matrix(
    transactions: pd.DataFrame,
) -> None:
    """Verify correlation dimensions and mathematical symmetry."""
    matrix = correlation_matrix(transactions)

    assert matrix.shape == (4, 4)

    np.testing.assert_allclose(
        matrix,
        matrix.T,
        atol=1e-10,
    )

    np.testing.assert_allclose(
        np.diag(matrix),
        np.ones(4),
    )


def test_cohort_initial_counts(
    transactions: pd.DataFrame,
) -> None:
    """Count distinct customers rather than transaction rows."""
    counts, retention = cohort_retention(transactions)

    january = pd.Period("2017-01", freq="M")

    assert counts.loc[january, 0] == 2
    assert counts[0].sum() == 4
    assert (retention[0] == 100).all()


def test_cohort_retention(
    transactions: pd.DataFrame,
) -> None:
    """Verify known month-one customer retention."""
    _, retention = cohort_retention(transactions)

    january = pd.Period("2017-01", freq="M")

    assert retention.loc[january, 1] == pytest.approx(50)


def test_cohort_zero_activity(
    transactions: pd.DataFrame,
) -> None:
    """Represent observable periods with no customers as zero."""
    counts, retention = cohort_retention(transactions)

    january = pd.Period("2017-01", freq="M")

    assert counts.loc[january, 2] == 0
    assert retention.loc[january, 2] == 0


def test_cohort_future_periods(
    transactions: pd.DataFrame,
) -> None:
    """Preserve unavailable future periods as missing."""
    counts, retention = cohort_retention(transactions)

    march = pd.Period("2017-03", freq="M")

    assert pd.isna(counts.loc[march, 1])
    assert pd.isna(retention.loc[march, 2])


def test_customer_segments(
    transactions: pd.DataFrame,
) -> None:
    """Verify customer-level aggregation and three tiers."""
    customers, lower, upper = segment_customers(transactions)

    assert len(customers) == 4
    assert customers["customer_tier"].nunique() == 3
    assert lower <= upper
    assert customers.loc["D", "customer_tier"] == "High value"


def test_distinct_order_value(
    transactions: pd.DataFrame,
) -> None:
    """Ensure multiple lines in one order are not double-counted."""
    customers, _, _ = segment_customers(transactions)

    assert customers.loc["A", "orders"] == 2

    assert customers.loc["A", "average_order_value"] == pytest.approx(100)


def test_segment_reconciliation(
    transactions: pd.DataFrame,
) -> None:
    """Reconcile customer counts and revenue across tiers."""
    customers, _, _ = segment_customers(transactions)

    profiles, _, preferences = build_segment_profiles(
        transactions,
        customers,
    )

    assert profiles["customers"].sum() == 4

    assert profiles["total_revenue"].sum() == pytest.approx(1500)

    assert preferences.to_numpy().sum() == pytest.approx(1500)

    assert profiles["revenue_share_pct"].sum() == pytest.approx(100)


def test_segmentation_ties(
    transactions: pd.DataFrame,
) -> None:
    """Reject tied revenue distributions that cannot form three tiers."""
    frame = transactions.drop_duplicates("customer_id").copy()

    frame["sales"] = 100.0

    with pytest.raises(ValueError, match="ties"):
        segment_customers(frame)


def test_regional_customer_counts(
    transactions: pd.DataFrame,
) -> None:
    """Count regional customers distinctly within each tier."""
    customers, _, _ = segment_customers(transactions)

    _, regional, _ = build_segment_profiles(
        transactions,
        customers,
    )

    tier = customers.loc["A", "customer_tier"]

    assert regional.loc[tier, "East"] >= 1
    assert regional.loc[tier, "West"] >= 1


def test_missing_required_columns(tmp_path: Path) -> None:
    """Reject invalid dataset schemas."""
    path = tmp_path / "invalid.csv"

    pd.DataFrame({"sales": [100]}).to_csv(path, index=False)

    with pytest.raises(ValueError, match="Missing"):
        load_customer_data(path)


def test_negative_profit_preserved(
    transactions: pd.DataFrame,
    tmp_path: Path,
) -> None:
    """Verify legitimate negative profit values remain unchanged."""
    path = tmp_path / "transactions.csv"

    transactions.to_csv(path, index=False)

    loaded = load_customer_data(path)

    assert (loaded["profit"] < 0).sum() == 1


def test_empty_cohort(
    transactions: pd.DataFrame,
) -> None:
    """Reject an empty cohort input."""
    with pytest.raises(ValueError, match="empty"):
        cohort_retention(transactions.iloc[:0])
