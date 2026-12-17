"""Test initial visualization calculations and edge cases."""

import sys
from pathlib import Path

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from initial_visualizations import aggregate_revenue  # noqa: E402


@pytest.fixture
def sample_data() -> pd.DataFrame:
    """Provide deterministic transaction-level test data."""
    return pd.DataFrame(
        {
            "order_date": pd.to_datetime(
                [
                    "2017-01-01",
                    "2017-01-15",
                    "2017-03-01",
                    "2017-03-20",
                ]
            ),
            "region": [
                "East",
                "West",
                "East",
                "West",
            ],
            "category": [
                "Technology",
                "Furniture",
                "Technology",
                "Furniture",
            ],
            "sub_category": [
                "Phones",
                "Chairs",
                "Phones",
                "Chairs",
            ],
            "sales": [
                100.0,
                200.0,
                300.0,
                400.0,
            ],
        }
    )


def test_revenue_reconciliation(sample_data: pd.DataFrame) -> None:
    """Ensure every aggregation preserves total source revenue."""
    summaries = aggregate_revenue(sample_data)

    for summary in summaries.values():
        assert summary.sum() == pytest.approx(1000.0)


def test_monthly_frequency(sample_data: pd.DataFrame) -> None:
    """Verify chronological aggregation and missing-month handling."""
    monthly = aggregate_revenue(sample_data)["monthly"]

    assert len(monthly) == 3
    assert monthly.loc["2017-01-01"] == pytest.approx(300.0)
    assert monthly.loc["2017-02-01"] == pytest.approx(0.0)
    assert monthly.loc["2017-03-01"] == pytest.approx(700.0)


def test_regional_revenue(sample_data: pd.DataFrame) -> None:
    """Verify exact regional revenue calculations."""
    regional = aggregate_revenue(sample_data)["regional"]

    assert regional["West"] == pytest.approx(600.0)
    assert regional["East"] == pytest.approx(400.0)
    assert regional.idxmax() == "West"


def test_category_revenue(sample_data: pd.DataFrame) -> None:
    """Verify category and subcategory totals."""
    summaries = aggregate_revenue(sample_data)

    assert summaries["category"]["Technology"] == pytest.approx(400.0)
    assert summaries["category"]["Furniture"] == pytest.approx(600.0)

    assert summaries["subcategory"].loc[("Technology", "Phones")] == pytest.approx(
        400.0
    )


def test_empty_dataset(sample_data: pd.DataFrame) -> None:
    """Reject an empty dataset."""
    with pytest.raises(ValueError, match="empty"):
        aggregate_revenue(sample_data.iloc[:0])


def test_zero_revenue(sample_data: pd.DataFrame) -> None:
    """Reject nonpositive total revenue before chart generation."""
    frame = sample_data.assign(sales=0.0)

    with pytest.raises(ValueError, match="positive"):
        aggregate_revenue(frame)
