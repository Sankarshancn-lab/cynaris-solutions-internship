"""Independent validation tests for Week 1 SQL analytics."""

import numpy as np
import pandas as pd
import pytest


def test_join(raw, export):
    """Validate transaction-level joins and prevent row duplication."""
    actual = export("sales_product_join").sort_values("row_id").reset_index(drop=True)
    expected = raw.sort_values("row_id").reset_index(drop=True)

    assert actual.row_id.is_unique

    for col in ("row_id", "product_id", "region", "quantity", "sales", "profit"):
        pd.testing.assert_series_equal(
            actual[col],
            expected[col],
            check_dtype=False,
        )


def test_monthly(raw, export):
    """Validate monthly revenue, month-over-month changes and running totals."""
    expected = raw.groupby(raw.order_date.dt.to_period("M")).sales.sum().sort_index()

    for name in ("monthly_revenue", "kpi_monthly"):
        actual = export(name).sort_values("month_start")

        assert list(pd.to_datetime(actual.month_start).dt.to_period("M")) == list(
            expected.index
        )

        np.testing.assert_allclose(
            actual.monthly_revenue,
            expected,
            atol=0.02,
            rtol=0,
        )

        np.testing.assert_allclose(
            actual.mom_change,
            expected.diff(),
            atol=0.02,
            rtol=0,
        )

    np.testing.assert_allclose(
        export("monthly_running").sort_values("month_start").running_revenue,
        expected.cumsum(),
        atol=0.02,
        rtol=0,
    )


def test_daily(raw, export):
    """Validate daily revenue, running totals and seven-day moving averages."""
    actual = export("daily_windows").sort_values("date_key")

    expected = (
        raw.groupby("order_date")
        .sales.sum()
        .reindex(
            pd.date_range(raw.order_date.min(), raw.order_date.max()),
            fill_value=0,
        )
    )

    assert list(pd.to_datetime(actual.date_key)) == list(expected.index)

    for col, values in (
        ("revenue", expected),
        ("running_revenue", expected.cumsum()),
        ("moving_avg_7d", expected.rolling(7, min_periods=1).mean()),
    ):
        np.testing.assert_allclose(
            actual[col],
            values,
            atol=0.02,
            rtol=0,
        )


def test_cube(raw, export):
    """Validate analytics cube cardinality and transaction-level aggregation."""
    actual = export("complete_analytics_cube")
    keys = ["product_id", "region", "month_start"]

    assert not actual.duplicated(keys).any()

    assert (
        len(actual)
        == raw.product_id.nunique()
        * raw.region.nunique()
        * raw.order_date.dt.to_period("M").nunique()
    )

    expected = (
        raw.assign(month_start=raw.order_date.dt.to_period("M").dt.to_timestamp())
        .groupby(keys)
        .agg(
            transaction_count=("row_id", "size"),
            units_sold=("quantity", "sum"),
            revenue=("sales", "sum"),
            profit=("profit", "sum"),
        )
    )

    actual["month_start"] = pd.to_datetime(actual.month_start)

    observed = actual.set_index(keys)[expected.columns]

    assert expected.index.isin(observed.index).all()

    expected = expected.reindex(observed.index, fill_value=0)

    np.testing.assert_allclose(
        observed,
        expected,
        atol=0.02,
        rtol=0,
    )


def test_rankings(raw, export):
    """Validate deterministic rankings using fixed-point revenue."""
    actual = (
        export("product_ranks")
        .sort_values(["region", "row_num"])
        .reset_index(drop=True)
    )

    # Convert sales into integer units of 0.0001 to avoid
    # floating-point precision differences during aggregation.
    expected = (
        raw.assign(revenue_units=(raw.sales * 10000).round().astype("int64"))
        .groupby(["region", "product_id"], as_index=False)
        .revenue_units.sum()
        .sort_values(
            ["region", "revenue_units", "product_id"],
            ascending=[True, False, True],
        )
        .reset_index(drop=True)
    )

    # Validate unique product-region combinations.
    assert not actual.duplicated(["region", "product_id"]).any()
    assert len(actual) == len(expected)

    # Independently calculate ROW_NUMBER.
    expected["row_num"] = expected.groupby("region").cumcount() + 1

    # Independently calculate RANK with gaps after tied values.
    expected["revenue_rank"] = (
        expected.groupby("region")["revenue_units"]
        .rank(method="min", ascending=False)
        .astype(int)
    )

    # Independently calculate DENSE_RANK without gaps.
    expected["dense_rank"] = (
        expected.groupby("region")["revenue_units"]
        .rank(method="dense", ascending=False)
        .astype(int)
    )

    # Validate product ordering and all three ranking methods.
    for column in (
        "region",
        "product_id",
        "row_num",
        "revenue_rank",
        "dense_rank",
    ):
        pd.testing.assert_series_equal(
            actual[column],
            expected[column],
            check_dtype=False,
        )

    # Validate monetary values against independent integer aggregation.
    np.testing.assert_allclose(
        actual.revenue,
        expected.revenue_units / 10000,
        atol=0.00001,
        rtol=0,
    )


def test_hierarchy(raw, export):
    """Validate hierarchical aggregation and grand-total reconciliation."""
    total = raw.sales.sum()

    for name, mask in (
        ("recursive_hierarchy", lambda x: x.level_no == 0),
        (
            "category_rollup",
            lambda x: (x.g_category == 1) & (x.g_subcategory == 1),
        ),
        (
            "region_category_cube",
            lambda x: (x.g_region == 1) & (x.g_category == 1),
        ),
        (
            "grouping_sets",
            lambda x: (x.g_region == 1) & (x.g_segment == 1),
        ),
    ):
        frame = export(name)
        grand = frame.loc[mask(frame), "revenue"]

        assert len(grand) == 1
        assert grand.iloc[0] == pytest.approx(total, abs=0.02)
