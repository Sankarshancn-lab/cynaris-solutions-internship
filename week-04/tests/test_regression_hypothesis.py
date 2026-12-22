"""Tests for regression and hypothesis testing."""

import numpy as np
import pandas as pd
from scripts.data_preparation import load_data
from scripts.regression_hypothesis_batch import (
    apply_multiple_testing,
    category_region_hypothesis,
    prepare_monthly_regression,
    prepare_orders,
    welch_test,
)


def test_order_count():
    orders = prepare_orders(load_data())
    assert len(orders) == 5009


def test_order_revenue():
    frame = load_data()
    orders = prepare_orders(frame)

    assert np.isclose(
        orders["revenue"].sum(),
        frame["revenue"].sum(),
    )


def test_monthly_regression_dimensions():
    result = prepare_monthly_regression(load_data())
    assert len(result) == 48
    assert result["discount"].between(0, 1).all()


def test_welch_difference():
    result = welch_test(
        "Synthetic test",
        np.array([10, 12, 14, 16]),
        np.array([2, 3, 4, 5]),
        "A",
        "B",
    )

    assert result["mean_difference"] > 0
    assert 0 <= result["p_value"] <= 1
    assert result["lower_95"] <= result["upper_95"]


def test_holm_correction():
    frame = pd.DataFrame(
        {
            "p_value": [0.001, 0.02, 0.04, 0.08],
            "analysis_role": ["Primary"] * 4,
        }
    )

    result = apply_multiple_testing(frame)

    assert (result["holm_adjusted_p"] >= result["p_value"]).all()


def test_category_region_reconciliation():
    frame = load_data()
    orders = prepare_orders(frame)

    result, contingency = category_region_hypothesis(
        frame,
        orders,
    )

    assert contingency.to_numpy().sum() == 5009
    assert 0 <= result["effect_size"] <= 1
    assert result["p_value"] >= 0
