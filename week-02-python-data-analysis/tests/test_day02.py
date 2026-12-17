"""Validate advanced Pandas calculations and seasonal decomposition."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from advanced_pandas import (  # noqa: E402
    daily_revenue,
    decompose_revenue,
    monthly_revenue,
    revenue_pivot,
    seasonal_profile,
)


@pytest.fixture
def transactions() -> pd.DataFrame:
    """Create deterministic transactions with missing calendar dates."""
    return pd.DataFrame(
        {
            "order_date": pd.to_datetime(
                [
                    "2017-01-08",
                    "2017-01-01",
                    "2017-01-01",
                    "2017-01-04",
                ]
            ),
            "region": ["West", "East", "West", "East"],
            "category": [
                "Furniture",
                "Technology",
                "Furniture",
                "Technology",
            ],
            "sales": [80.0, 100.0, 50.0, 70.0],
        }
    )


@pytest.fixture
def seasonal_series() -> pd.Series:
    """Create a known additive monthly series."""
    index = pd.date_range(
        "2014-01-01",
        periods=48,
        freq="MS",
    )

    trend = 1000 + np.arange(48) * 10

    seasonal = np.tile(
        np.arange(12) * 20,
        4,
    )

    return pd.Series(
        trend + seasonal,
        index=index,
    )


def test_pivot_total(transactions: pd.DataFrame) -> None:
    """Verify the grand total independently."""
    pivot = revenue_pivot(transactions)

    assert pivot.loc["Total", "Total"] == pytest.approx(300)


def test_pivot_groups(transactions: pd.DataFrame) -> None:
    """Verify exact region-category cells."""
    pivot = revenue_pivot(transactions)

    assert pivot.loc["East", "Technology"] == pytest.approx(170)
    assert pivot.loc["West", "Furniture"] == pytest.approx(130)
    assert pivot.loc["East", "Furniture"] == pytest.approx(0)


def test_daily_reconciliation(transactions: pd.DataFrame) -> None:
    """Preserve revenue after daily aggregation."""
    daily = daily_revenue(transactions)

    assert daily["daily_revenue"].sum() == pytest.approx(300)
    assert len(daily) == 8


def test_missing_calendar_days(transactions: pd.DataFrame) -> None:
    """Represent unobserved transaction dates as zero revenue."""
    daily = daily_revenue(transactions)

    assert daily.loc["2017-01-02", "daily_revenue"] == 0
    assert daily.loc["2017-01-01", "daily_revenue"] == 150
    assert daily.index.is_monotonic_increasing


def test_rolling_window(transactions: pd.DataFrame) -> None:
    """Validate exact trailing seven-calendar-day averages."""
    daily = daily_revenue(transactions)

    rolling = daily["rolling_7_day_revenue"]

    assert rolling.iloc[:6].isna().all()
    assert rolling.iloc[6] == pytest.approx(220 / 7)
    assert rolling.iloc[7] == pytest.approx(150 / 7)


def test_monthly_revenue(transactions: pd.DataFrame) -> None:
    """Verify monthly totals after daily resampling."""
    monthly = monthly_revenue(daily_revenue(transactions))

    assert len(monthly) == 1
    assert monthly.iloc[0] == pytest.approx(300)


def test_seasonal_reconstruction(
    seasonal_series: pd.Series,
) -> None:
    """Verify exact reconstruction where all components exist."""
    components = decompose_revenue(seasonal_series)

    valid = components.dropna()

    reconstructed = valid["trend"] + valid["seasonal"] + valid["residual"]

    np.testing.assert_allclose(
        reconstructed,
        valid["observed"],
        rtol=0,
        atol=1e-6,
    )


def test_boundary_values(
    seasonal_series: pd.Series,
) -> None:
    """Ensure trend boundaries remain undefined."""
    components = decompose_revenue(seasonal_series)

    assert components["trend"].isna().sum() == 12
    assert components["residual"].isna().sum() == 12
    assert components["seasonal"].notna().all()


def test_peak_season(
    seasonal_series: pd.Series,
) -> None:
    """Recover the known strongest seasonal month."""
    components = decompose_revenue(seasonal_series)
    profile = seasonal_profile(components)

    assert len(profile) == 12
    assert profile.idxmax() == 12
    assert profile.idxmin() == 1
    assert profile.sum() == pytest.approx(0, abs=1e-6)


def test_insufficient_history(
    seasonal_series: pd.Series,
) -> None:
    """Reject histories shorter than two seasonal cycles."""
    with pytest.raises(ValueError, match="two complete cycles"):
        decompose_revenue(seasonal_series.iloc[:23])


def test_irregular_months(
    seasonal_series: pd.Series,
) -> None:
    """Reject irregular monthly observations."""
    irregular = seasonal_series.drop(seasonal_series.index[10])

    with pytest.raises(ValueError, match="regular"):
        decompose_revenue(irregular)


def test_nonfinite_revenue(
    seasonal_series: pd.Series,
) -> None:
    """Reject nonfinite revenue before decomposition."""
    invalid = seasonal_series.astype(float).copy()
    invalid.iloc[5] = np.nan

    with pytest.raises(ValueError, match="finite"):
        decompose_revenue(invalid)


def test_empty_transactions(
    transactions: pd.DataFrame,
) -> None:
    """Reject empty inputs before financial aggregation."""
    empty = transactions.iloc[:0]

    with pytest.raises(ValueError, match="empty"):
        revenue_pivot(empty)

    with pytest.raises(ValueError, match="empty"):
        daily_revenue(empty)
