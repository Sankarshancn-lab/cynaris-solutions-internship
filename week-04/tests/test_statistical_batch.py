"""Automated tests for the Week 4 statistical batch."""

import numpy as np
import pandas as pd
from scripts.data_preparation import load_data
from scripts.statistical_batch import (
    block_bootstrap_means,
    build_confidence_band,
    fit_distributions,
    monthly_revenue,
    percentile_interval,
    seasonal_features,
)


def test_percentile_interval():
    lower, upper = percentile_interval(np.arange(100))
    assert lower < upper


def test_bootstrap_reproducibility():
    values = np.arange(1, 49)
    first = block_bootstrap_means(values, repetitions=100)
    second = block_bootstrap_means(values, repetitions=100)
    assert np.array_equal(first, second)


def test_bootstrap_constant_series():
    values = np.repeat(100.0, 48)
    results = block_bootstrap_means(values, repetitions=100)
    assert np.allclose(results, 100.0)


def test_monthly_reconciliation():
    frame = load_data()
    monthly = monthly_revenue(frame)

    assert len(monthly) == 48
    assert np.isclose(
        monthly.sum(),
        frame["revenue"].sum(),
    )


def test_confidence_band():
    monthly = monthly_revenue(load_data())
    result = build_confidence_band(monthly)

    assert len(result) == 48
    assert (result["lower_95"] <= result["upper_95"]).all()


def test_distribution_fits():
    monthly = monthly_revenue(load_data())
    result = fit_distributions(monthly)

    assert len(result) == 2
    assert (result["lower_95"] < result["upper_95"]).all()
    assert np.isfinite(result["aic"]).all()


def test_seasonal_features():
    dates = pd.date_range(
        "2014-01-01",
        periods=24,
        freq="MS",
    )

    result = seasonal_features(dates)

    assert result.shape == (24, 2)
    assert np.allclose(
        result.iloc[:12].to_numpy(),
        result.iloc[12:].to_numpy(),
    )
