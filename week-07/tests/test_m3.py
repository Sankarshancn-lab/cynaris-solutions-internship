import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from chart_data import make_chart, numeric_columns, recommendation  # noqa: E402
from chart_renderers import echarts_options, plotly_figure  # noqa: E402


@pytest.fixture
def df():
    return pd.DataFrame({"row_id": [1, 2, 3, 4], "region": ["W", "E", "W", "E"],
                         "sales": [10., 20., 30., 40.], "profit": [-1., 2., 3., 5.],
                         "order_date": ["2024-01-01", "2024-01-02", "2024-02-01", "2024-02-02"]})


def test_numeric_and_recommendation(df):
    assert numeric_columns(df) == ["sales", "profit"]
    assert recommendation(df) == "Line"


@pytest.mark.parametrize("kind,x,y", [
    ("Bar", "region", "sales"), ("Line", "order_date", "sales"),
    ("Scatter", "sales", "profit"), ("Histogram", "sales", None),
    ("Box", "region", "profit"), ("Heatmap", None, None),
    ("Donut", "region", "sales"), ("Treemap", "region", "sales"),
])
def test_renderers(df, kind, x, y):
    s = make_chart(df, kind, x, y)
    f = plotly_figure(s)
    e = echarts_options(s)
    assert len(f.data) >= 1
    json.dumps(e, allow_nan=False)
    if kind in {"Bar", "Line", "Histogram"}:
        assert list(f.data[0].y) == e["series"][0]["data"] == s["values"]
    elif kind in {"Donut", "Treemap"}:
        assert list(f.data[0].values) == [p["value"] for p in e["series"][0]["data"]] == s["values"]
    elif kind == "Scatter":
        assert [[a, b] for a,b in zip(f.data[0].x, f.data[0].y)] == e["series"][0]["data"] == s["points"]
    elif kind == "Box":
        assert list(f.data[0].median) == [p[2] for p in e["series"][0]["data"]]
    else:
        assert list(map(list, f.data[0].z)) == s["matrix"]


def test_totals(df):
    bar = make_chart(df, "Bar", "region", "sales")
    assert dict(zip(bar["labels"], bar["values"])) == {"E": 60, "W": 40}
    line = make_chart(df, "Line", "order_date", "sales")
    assert line["values"] == [30, 70]
    hist = make_chart(df, "Histogram", "sales")
    assert sum(hist["values"]) == 4
    donut = make_chart(df, "Donut", "region", "sales", limit=1)
    assert sum(donut["values"]) == 100
    assert len(donut["labels"]) == 2


def test_invalid_proportions(df):
    with pytest.raises(ValueError):
        make_chart(df, "Donut", "row_id", "profit")


def test_scatter_split():
    df = pd.DataFrame({"a": range(1200), "b": range(1200)})
    assert make_chart(df, "Scatter", "a", "b")["points"] == make_chart(df, "Scatter", "a", "b")["points"]
    assert len(make_chart(df, "Scatter", "a", "b")["points"]) == 1000


def test_chart_page():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app" / "app.py")).run(timeout=30)
    app.sidebar.radio[1].set_value("Visualization Studio").run(timeout=45)
    assert not app.exception
    assert any(x.label == "Chart type" for x in app.selectbox)
