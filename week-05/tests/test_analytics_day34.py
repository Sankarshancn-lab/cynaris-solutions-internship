"""Independent acceptance tests for Week 5 Days 3 and 4."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

WEEK = Path(__file__).resolve().parents[1]

BENCH = WEEK / "outputs" / "benchmarks"
EXPORTS = WEEK / "outputs" / "exports"
REPORTS = WEEK / "reports"

KEYS = ["rows", "mode", "engine"]

SIZES = [100000, 500000, 1000000]

MODES = ["compute", "csv", "parquet"]

ENGINES = [
    "Pandas",
    "DuckDB",
    "Polars eager",
    "Polars lazy",
]


@pytest.fixture(scope="module")
def trials():
    return pd.read_csv(BENCH / "benchmark_trials.csv")


@pytest.fixture(scope="module")
def summary():
    return pd.read_csv(BENCH / "benchmark_summary.csv")


@pytest.fixture(scope="module")
def duckdb_results():
    return pd.read_csv(EXPORTS / "w5d3_monthly_region.csv")


@pytest.fixture(scope="module")
def polars_results():
    return pd.read_csv(EXPORTS / "w5d4_polars_monthly_region.csv")


def test_trial_count(trials):
    assert len(trials) == 180


def test_configuration_count(summary):
    assert len(summary) == 36


def test_unique_trial_identifiers(trials):
    assert not trials.duplicated(KEYS + ["trial"]).any()


def test_configuration_coverage(trials):
    expected = set(
        itertools.product(
            SIZES,
            MODES,
            ENGINES,
            range(1, 6),
        )
    )

    actual = set(
        trials[KEYS + ["trial"]].itertuples(
            index=False,
            name=None,
        )
    )

    assert expected == actual


def test_positive_execution_times(trials):
    assert trials.milliseconds.gt(0).all()


def test_finite_execution_times(trials):
    assert np.isfinite(trials.milliseconds).all()


def test_five_trials_per_configuration(trials):
    assert trials.groupby(KEYS).size().eq(5).all()


def test_median_reconciliation(trials, summary):
    expected = trials.groupby(KEYS).milliseconds.median().sort_index()

    actual = summary.set_index(KEYS).median_ms.sort_index()

    pd.testing.assert_series_equal(
        actual,
        expected,
        check_names=False,
        atol=1e-8,
        rtol=1e-8,
    )


def test_standard_deviation(trials, summary):
    expected = trials.groupby(KEYS).milliseconds.std().sort_index()

    actual = summary.set_index(KEYS).std_ms.sort_index()

    pd.testing.assert_series_equal(
        actual,
        expected,
        check_names=False,
        atol=1e-8,
        rtol=1e-8,
    )


def test_minimum_maximum_consistency(summary):
    assert (summary.minimum_ms <= summary.median_ms).all()

    assert (summary.median_ms <= summary.maximum_ms).all()


def test_duckdb_group_count(duckdb_results):
    assert len(duckdb_results) == 192
    assert duckdb_results.period.nunique() == 48
    assert duckdb_results.region.nunique() == 4


def test_polars_group_count(polars_results):
    assert len(polars_results) == 192
    assert polars_results.period.nunique() == 48
    assert polars_results.region.nunique() == 4


def test_transaction_reconciliation(
    duckdb_results,
    polars_results,
):
    assert duckdb_results.transaction_count.sum() == 9994

    assert polars_results.transaction_count.sum() == 9994


def test_revenue_reconciliation(
    duckdb_results,
    polars_results,
):
    for result in (duckdb_results, polars_results):
        assert result.revenue.sum() == pytest.approx(
            2297200.86,
            abs=0.01,
            rel=0,
        )


def test_profit_reconciliation(
    duckdb_results,
    polars_results,
):
    for result in (duckdb_results, polars_results):
        assert result.profit.sum() == pytest.approx(
            286397.02,
            abs=0.01,
            rel=0,
        )


def test_cross_engine_equivalence(
    duckdb_results,
    polars_results,
):
    columns = [
        "region",
        "period",
        "transaction_count",
        "revenue",
        "profit",
        "cumulative_revenue",
    ]

    left = (
        duckdb_results[columns].sort_values(["region", "period"]).reset_index(drop=True)
    )

    right = (
        polars_results[columns].sort_values(["region", "period"]).reset_index(drop=True)
    )

    pd.testing.assert_frame_equal(
        left,
        right,
        check_dtype=False,
        check_exact=False,
        atol=1e-6,
        rtol=0,
    )


def test_region_revenue_share(duckdb_results):
    monthly_share = duckdb_results.groupby("period").revenue_share.sum()

    assert np.allclose(
        monthly_share,
        100,
        atol=1e-6,
        rtol=0,
    )


def test_cumulative_revenue(polars_results):
    ordered = polars_results.sort_values(["region", "period"])

    expected = ordered.groupby("region").revenue.cumsum()

    assert np.allclose(
        ordered.cumulative_revenue,
        expected,
        atol=1e-6,
        rtol=0,
    )


def test_benchmark_report():
    report = json.loads(
        (REPORTS / "w5d3_w5d4_benchmark_validation.json").read_text(encoding="utf-8")
    )

    assert report["total_measurements"] == 180
    assert report["benchmark_validation"] == "PASS"
    assert report["result_reconciliation"] == "PASS"


def test_executed_notebooks():
    filenames = [
        "03_duckdb_analytics.ipynb",
        "04_polars_analytics.ipynb",
    ]

    for filename in filenames:
        notebook = json.loads(
            (WEEK / "notebooks" / filename).read_text(encoding="utf-8")
        )

        cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]

        assert cells

        for cell in cells:
            assert cell["execution_count"] is not None

            assert not any(
                output["output_type"] == "error" for output in cell["outputs"]
            )
