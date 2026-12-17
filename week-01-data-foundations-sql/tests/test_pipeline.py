import subprocess
import sys
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import pytest

WEEK = Path(__file__).resolve().parents[1]


def test_summary(raw, sample):
    row = sample("business_summary").iloc[0]
    assert row.order_lines == len(raw)
    assert row.total_orders == raw.order_id.nunique()
    assert row.customers == raw.customer_id.nunique()
    assert row.products == raw.product_id.nunique()
    assert row.quantity == raw.quantity.sum()
    assert row.revenue == pytest.approx(raw.sales.sum(), abs=0.01)
    assert row.profit == pytest.approx(raw.profit.sum(), abs=0.01)


@pytest.mark.parametrize(
    "name,keys",
    [
        ("regional_kpis", ["region"]),
        ("segment_kpis", ["segment"]),
        ("category_kpis", ["category", "sub_category"]),
    ],
)
def test_group_kpis(raw, sample, name, keys):
    expected = raw.groupby(keys)[["sales", "profit"]].sum().sort_index()
    actual = sample(name).set_index(keys).sort_index()
    assert actual.index.equals(expected.index)
    np.testing.assert_allclose(
        actual[["revenue", "profit"]], expected, atol=0.02, rtol=0
    )


def test_other_kpis(raw, sample):
    monthly = raw.groupby(raw.order_date.dt.strftime("%Y-%m")).sales.sum()
    actual = sample("monthly_kpis").set_index("month").sort_index()
    assert actual.index.equals(monthly.index)
    np.testing.assert_allclose(actual.revenue, monthly, atol=0.02, rtol=0)
    top = (
        raw.groupby("product_id", as_index=False)
        .quantity.sum()
        .sort_values(["quantity", "product_id"], ascending=[False, True])
        .head(10)
    )
    assert sample("top_products").product_id.tolist() == top.product_id.tolist()
    segments = raw.groupby("segment").sales.sum()
    assert set(sample("low_revenue_segments").segment) == set(
        segments[segments < segments.mean()].index
    )
    nse = pd.read_csv(WEEK.parent / "data/raw/nse500/ind_nifty500list.csv")
    expected = nse.Industry.str.strip().value_counts().sort_index()
    actual = (
        sample("nse500_industry_summary")
        .set_index("industry")
        .company_count.sort_index()
    )
    pd.testing.assert_series_equal(actual, expected, check_names=False)


def test_scheduler():
    result = subprocess.run(
        [
            sys.executable,
            str(WEEK / "scripts/pipeline.py"),
            "--interval",
            "1",
            "--runs",
            "2",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    assert result.stderr.count("W1D5T2 REFRESH VALIDATION PASSED") == 2
    assert "Requested refresh cycles completed: 2" in result.stderr


def test_notebook():
    notebook = nbformat.read(
        WEEK / "notebooks/01_baseline_data_analysis.ipynb", as_version=4
    )
    cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert cells and all(cell.execution_count is not None for cell in cells)
    assert not any(out.output_type == "error" for cell in cells for out in cell.outputs)
    for name in ("revenue_histogram.png", "nse500_industry_distribution.png"):
        assert (
            (WEEK / "outputs/figures" / name)
            .read_bytes()
            .startswith(b"\x89PNG\r\n\x1a\n")
        )
