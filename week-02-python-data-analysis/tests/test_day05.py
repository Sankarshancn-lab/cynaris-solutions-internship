"""Test NumPy calculations, feature alignment and data preservation."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from numpy_analytics import (  # noqa: E402
    build_monthly_features,
    build_weekly_features,
    calculate_growth,
    enrich_dataset,
    identify_extreme_months,
    moving_average,
    validate_array,
)


@pytest.fixture
def transactions() -> pd.DataFrame:
    """Provide deterministic transaction-level test data."""
    return pd.DataFrame(
        {
            "row_id": [1, 2, 3, 4, 5, 6],
            "order_date": pd.to_datetime(
                [
                    "2017-01-02",
                    "2017-01-08",
                    "2017-01-09",
                    "2017-01-16",
                    "2017-01-23",
                    "2017-02-01",
                ]
            ),
            "sales": [
                100.0,
                50.0,
                100.0,
                200.0,
                300.0,
                750.0,
            ],
            "profit": [
                10.0,
                -5.0,
                20.0,
                30.0,
                40.0,
                75.0,
            ],
        }
    )


def test_monthly_growth() -> None:
    """Verify known positive and negative growth rates."""
    values = np.array([100, 150, 120, 180])

    result = calculate_growth(values)

    assert np.isnan(result[0])

    np.testing.assert_allclose(
        result[1:],
        [50, -20, 50],
    )


def test_growth_zero_denominator() -> None:
    """Preserve undefined growth when previous revenue is zero."""
    result = calculate_growth(np.array([0, 100, 0, 50]))

    assert np.isnan(result[0])
    assert np.isnan(result[1])
    assert result[2] == pytest.approx(-100)
    assert np.isnan(result[3])


def test_growth_single_observation() -> None:
    """Handle a single observation safely."""
    result = calculate_growth(np.array([100]))

    assert len(result) == 1
    assert np.isnan(result[0])


def test_moving_average() -> None:
    """Verify exact four-observation moving averages."""
    result = moving_average(
        np.array([10, 20, 30, 40, 50, 60]),
        window=4,
    )

    assert np.isnan(result[:3]).all()

    np.testing.assert_allclose(
        result[3:],
        [25, 35, 45],
    )


def test_short_moving_average() -> None:
    """Preserve missing results for insufficient observations."""
    result = moving_average(
        np.array([10, 20, 30]),
        window=4,
    )

    assert np.isnan(result).all()


def test_invalid_window() -> None:
    """Reject nonpositive moving-average windows."""
    with pytest.raises(
        ValueError,
        match="positive",
    ):
        moving_average(
            np.array([10, 20]),
            window=0,
        )


def test_fractional_window() -> None:
    """Reject noninteger moving-average windows."""
    with pytest.raises(
        ValueError,
        match="integer",
    ):
        moving_average(
            np.array([10, 20]),
            window=1.5,
        )


def test_nonfinite_array() -> None:
    """Reject invalid numerical observations."""
    with pytest.raises(
        ValueError,
        match="finite",
    ):
        validate_array(np.array([10, np.nan]))


def test_empty_array() -> None:
    """Reject empty arrays."""
    with pytest.raises(
        ValueError,
        match="empty",
    ):
        validate_array(np.array([]))


def test_invalid_array_dimensions() -> None:
    """Reject multidimensional input arrays."""
    with pytest.raises(
        ValueError,
        match="one-dimensional",
    ):
        validate_array(np.array([[1, 2], [3, 4]]))


def test_monthly_aggregation(
    transactions: pd.DataFrame,
) -> None:
    """Verify exact monthly revenue and growth."""
    monthly = build_monthly_features(transactions)

    assert len(monthly) == 2

    assert monthly.loc["2017-01-01", "monthly_revenue"] == pytest.approx(750)

    assert monthly.loc["2017-02-01", "monthly_revenue"] == pytest.approx(750)

    assert monthly.loc["2017-02-01", "monthly_growth_pct"] == pytest.approx(0)


def test_missing_calendar_month() -> None:
    """Represent an unobserved calendar month with zero revenue."""
    frame = pd.DataFrame(
        {
            "order_date": pd.to_datetime(["2017-01-01", "2017-03-01"]),
            "sales": [100.0, 200.0],
        }
    )

    monthly = build_monthly_features(frame)

    assert len(monthly) == 3

    assert monthly.loc["2017-02-01", "monthly_revenue"] == 0

    assert np.isnan(monthly.loc["2017-03-01", "monthly_growth_pct"])


def test_monday_week_alignment(
    transactions: pd.DataFrame,
) -> None:
    """Verify Monday-start and Sunday-end calendar weeks."""
    weekly = build_weekly_features(transactions)

    assert len(weekly) == 5

    assert weekly.loc["2017-01-02", "weekly_revenue"] == pytest.approx(150)

    assert weekly.loc["2017-01-09", "weekly_revenue"] == pytest.approx(100)

    assert (weekly.index.weekday == 0).all()


def test_weekly_reconciliation(
    transactions: pd.DataFrame,
) -> None:
    """Preserve source revenue across weekly aggregations."""
    weekly = build_weekly_features(transactions)

    assert weekly["weekly_revenue"].sum() == pytest.approx(1500)

    assert weekly.loc["2017-01-23", "moving_average_4_weeks"] == pytest.approx(187.5)

    assert weekly.loc["2017-01-30", "moving_average_4_weeks"] == pytest.approx(337.5)


def test_revenue_extremes() -> None:
    """Identify the correct maximum and minimum months."""
    monthly = pd.DataFrame(
        {
            "monthly_revenue": [
                100.0,
                400.0,
                50.0,
            ]
        },
        index=pd.date_range(
            "2017-01-01",
            periods=3,
            freq="MS",
        ),
    )

    result = identify_extreme_months(monthly)

    assert result["maximum_month"] == pd.Timestamp("2017-02-01")

    assert result["minimum_month"] == pd.Timestamp("2017-03-01")


def test_extreme_ties(
    transactions: pd.DataFrame,
) -> None:
    """Return the first chronological month when values are tied."""
    monthly = build_monthly_features(transactions)

    result = identify_extreme_months(monthly)

    assert result["maximum_month"] == pd.Timestamp("2017-01-01")

    assert result["minimum_month"] == pd.Timestamp("2017-01-01")


def test_enrichment(
    transactions: pd.DataFrame,
) -> None:
    """Verify six appended fields and original row preservation."""
    monthly = build_monthly_features(transactions)
    weekly = build_weekly_features(transactions)

    enriched = enrich_dataset(
        transactions,
        monthly,
        weekly,
    )

    assert len(enriched) == len(transactions)

    assert len(enriched.columns) == (len(transactions.columns) + 6)

    assert enriched["sales"].sum() == pytest.approx(1500)

    assert enriched["profit"].sum() == pytest.approx(170)

    assert enriched.loc[1, "week_start"] == pd.Timestamp("2017-01-02")


def test_enrichment_preserves_source(
    transactions: pd.DataFrame,
) -> None:
    """Preserve original records and input data."""
    original = transactions.copy(deep=True)

    enriched = enrich_dataset(
        transactions,
        build_monthly_features(transactions),
        build_weekly_features(transactions),
    )

    pd.testing.assert_frame_equal(
        transactions,
        original,
    )

    pd.testing.assert_frame_equal(
        enriched[list(original.columns)],
        original,
    )


def test_enrichment_missing_month(
    transactions: pd.DataFrame,
) -> None:
    """Reject incomplete feature-key alignment."""
    monthly = build_monthly_features(transactions).iloc[:1]

    weekly = build_weekly_features(transactions)

    with pytest.raises(
        ValueError,
        match="alignment failed",
    ):
        enrich_dataset(
            transactions,
            monthly,
            weekly,
        )


def test_duplicate_feature_keys(
    transactions: pd.DataFrame,
) -> None:
    """Reject monthly joins that could duplicate transactions."""
    monthly = build_monthly_features(transactions)

    invalid = pd.concat([monthly, monthly.iloc[[0]]])

    weekly = build_weekly_features(transactions)

    with pytest.raises(pd.errors.MergeError):
        enrich_dataset(
            transactions,
            invalid,
            weekly,
        )


def test_existing_feature_collision(
    transactions: pd.DataFrame,
) -> None:
    """Reject accidental enrichment of already enriched data."""
    frame = transactions.assign(monthly_revenue=100)

    with pytest.raises(
        ValueError,
        match="already exist",
    ):
        enrich_dataset(
            frame,
            build_monthly_features(frame),
            build_weekly_features(frame),
        )
