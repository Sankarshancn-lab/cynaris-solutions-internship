"""Tests for Week 4 descriptive statistics."""

import numpy as np
import pandas as pd
from scripts.data_preparation import load_data
from scripts.descriptive_statistics import (
    anomaly_summary,
    regional_summary,
    summarize,
)


def sample_data() -> pd.DataFrame:
    """Create a deterministic test dataset."""

    return pd.DataFrame(
        {
            "revenue": [10, 20, 30],
            "quantity": [1, 2, 3],
            "discount": [0, 0.1, 0.2],
            "region": ["East", "East", "West"],
        }
    )


def test_mean():
    result = summarize(sample_data())
    assert result.loc["revenue", "mean"] == 20


def test_median():
    result = summarize(sample_data())
    assert result.loc["revenue", "median"] == 20


def test_standard_deviation():
    result = summarize(sample_data())
    assert result.loc["revenue", "std"] == 10


def test_skewness():
    result = summarize(sample_data())
    assert np.isclose(result.loc["revenue", "skewness"], 0)


def test_regional_summary():
    result = regional_summary(sample_data())
    assert len(result) == 6


def test_anomaly_summary():
    result = anomaly_summary(sample_data())
    assert len(result) == 3


def test_actual_dataset():
    frame = load_data()
    assert len(frame) == 9994


def test_actual_revenue_reconciliation():
    frame = load_data()

    assert np.isclose(
        frame["revenue"].sum(),
        2297200.86,
        atol=0.01,
        rtol=0,
    )


def test_actual_regional_statistics():
    frame = load_data()
    result = regional_summary(frame)
    assert len(result) == 12
