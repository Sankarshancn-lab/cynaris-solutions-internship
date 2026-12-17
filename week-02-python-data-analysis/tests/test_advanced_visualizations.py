"""Test revenue aggregation and input validation with synthetic data."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from advanced_visualizations import load_data, summarize  # noqa: E402


def test_reconciliation(tmp_path):
    path = tmp_path / "sample.csv"
    pd.DataFrame(
        {
            "Order Date": ["2016-01-01", "2017-01-01", "2017-01-02"],
            "Region": ["West", "East", "East"],
            "Category": ["A", "A", "B"],
            "Sub-Category": ["X", "X", "Y"],
            "Sales": [100, 120, 30],
        }
    ).to_csv(path, index=False)
    heat, tree, year, actual, benchmark = summarize(load_data(path))
    assert heat.shape == (2, 13)
    assert heat.to_numpy().sum() == tree.sales.sum() == 250
    assert (year, actual, benchmark) == (2017, 150, 100)


def test_missing_columns(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("sales\n1\n")
    with pytest.raises(ValueError, match="Missing columns"):
        load_data(path)


def test_missing_prior_year():
    frame = pd.DataFrame(
        {
            "order_date": pd.to_datetime(["2017-01-01"]),
            "region": ["East"],
            "category": ["A"],
            "sub_category": ["X"],
            "sales": [100],
        }
    )
    with pytest.raises(ValueError, match="prior calendar year"):
        summarize(frame)
