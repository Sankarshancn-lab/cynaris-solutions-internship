"""Week 5 Day 5 capstone acceptance tests."""

import json
from pathlib import Path

import pandas as pd
import pytest

WEEK = Path(__file__).resolve().parents[1]
EXPORTS = WEEK / "outputs" / "exports" / "day05"
REPORTS = WEEK / "reports" / "day05"


def read_report(filename):
    return json.loads((REPORTS / filename).read_text(encoding="utf-8"))


def test_dataset_dimensions():
    result = read_report("01_dataset_profile.json")
    assert result["records"] == 500
    assert result["columns"] == 5


def test_company_uniqueness():
    result = read_report("01_dataset_profile.json")
    assert result["unique_companies"] == 500
    assert result["unique_symbols"] == 500
    assert result["unique_isin"] == 500


def test_data_quality():
    result = read_report("01_dataset_profile.json")
    assert result["missing_values"] == 0
    assert result["blank_values"] == 0
    assert result["duplicate_records"] == 0


def test_industry_counts():
    data = pd.read_csv(EXPORTS / "02_industry_distribution.csv")
    assert len(data) == 20
    assert data.company_count.sum() == 500


def test_industry_percentage():
    data = pd.read_csv(EXPORTS / "02_industry_distribution.csv")
    assert data.share_percent.sum() == pytest.approx(100)


def test_top_industry():
    result = read_report("02_business_metrics.json")
    assert result["largest_industry"] == "Financial Services"
    assert result["largest_industry_count"] == 98
    assert result["largest_industry_share"] == pytest.approx(19.6)


def test_concentration_metrics():
    result = read_report("02_business_metrics.json")
    assert result["top_2_share"] == pytest.approx(33.4)
    assert result["top_5_share"] == pytest.approx(55.8)
    assert result["top_10_share"] == pytest.approx(78.4)


def test_hhi_recalculation():
    data = pd.read_csv(EXPORTS / "02_industry_distribution.csv")
    expected = ((data.company_count / 500) ** 2).sum()
    result = read_report("02_business_metrics.json")
    assert result["company_count_hhi"] == pytest.approx(expected, abs=1e-8)


def test_series_distribution():
    data = pd.read_csv(EXPORTS / "03_series_distribution.csv")
    values = dict(zip(data.series, data.company_count, strict=True))
    assert values == {"EQ": 496, "RR": 3, "BE": 1}


def test_engine_equivalence():
    expected = pd.read_csv(EXPORTS / "02_industry_distribution.csv")
    for name in ("duckdb", "polars_eager", "polars_lazy"):
        actual = pd.read_csv(EXPORTS / f"05_{name}_industry.csv")
        pd.testing.assert_frame_equal(
            expected,
            actual,
            check_dtype=False,
            check_exact=False,
            atol=1e-8,
            rtol=0,
        )


def test_ai_query_coverage():
    data = pd.read_csv(EXPORTS / "06_ai_query_results.csv")
    assert len(data) == 10
    assert data.query_id.is_unique
    assert data.execution_seconds.gt(0).all()


def test_ai_answer_validation():
    data = pd.read_csv(EXPORTS / "06_ai_query_results.csv")
    assert data.status.eq("PASS").all()


def test_docker_isolation():
    result = read_report("06_ai_validation.json")
    assert result["sandbox_network"] == "none"


def test_visual_validation():
    result = read_report("05_visual_validation.json")
    assert result["business_charts"] == 4
    assert result["automated_charts"] > 0
    assert result["sweetviz_browser_render"] == "PASS"


def test_capstone_notebook():
    path = WEEK / "notebooks" / "05_indian_business_capstone.ipynb"
    notebook = json.loads(path.read_text(encoding="utf-8"))
    cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    assert cells
    for cell in cells:
        assert cell["execution_count"] is not None
        assert not any(output["output_type"] == "error" for output in cell["outputs"])
