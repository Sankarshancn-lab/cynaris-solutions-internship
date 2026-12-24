import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from eda_service import generate_report, overview, profile_sample  # noqa: E402


def test_summary():
    df = pd.DataFrame({"x": [1, 2, None, 2], "y": [2, 4, 6, 4], "group": ["a", "b", "c", "b"]})
    result = overview(df)
    assert result["duplicates"] == 1
    assert result["missing"]["missing"].sum() == 1
    assert abs(result["correlation"].loc["x", "y"] - 1) < 1e-12


def test_sampling():
    df = pd.DataFrame({"x": range(12000)})
    one = profile_sample(df)
    two = profile_sample(df)
    assert len(one) == 10000
    pd.testing.assert_frame_equal(one, two)


def test_invalid_engine():
    import pytest
    with pytest.raises(ValueError):
        generate_report(pd.DataFrame({"x": [1]}), "not-an-engine")


def test_eda_app_page():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app" / "app.py")).run(timeout=30)
    assert not app.exception
    app.sidebar.radio[1].set_value("Automated EDA").run(timeout=30)
    assert not app.exception
    assert any(x.label == "Generate ydata-profiling" for x in app.button)
    assert any(x.label == "Generate Sweetviz" for x in app.button)
    assert not app.session_state["eda_reports"]
