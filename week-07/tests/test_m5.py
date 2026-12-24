import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from business_overview import fmt, kpis  # noqa: E402
from workspace_state import merged_history, record_ai, select_dataset  # noqa: E402


def test_business_kpis():
    df = pd.DataFrame({"sales": [100., 50.], "profit": [20., -5.], "order_id": ["A", "A"],
                       "customer_id": ["C", "C"]})
    k = kpis(df)
    assert k["sales"] == 150 and k["profit"] == 15 and k["orders"] == k["customers"] == 1
    assert k["margin_pct"] == 10
    assert fmt(k["sales"], currency=True) == "$150.00"


def test_replace_dataset_preserves_sql():
    state = {"sql_history": [{"scope": "NSE 500"}], "sql_result": {"rows": [[500]]}}
    select_dataset(state, b"sales\n10\n20\n", "first.csv")
    state["result"] = ("question", {}, pd.DataFrame({"value": [30]}))
    state["eda_reports"] = {"ydata": b"report"}
    select_dataset(state, b"sales\n50\n", "second.csv")
    assert "result" not in state and "eda_reports" not in state and "sql_result" in state
    select_dataset(state, None, "")
    assert "dataset" not in state and "sql_history" in state


def test_combined_history():
    state = {"sql_history": [{"time": "2026-12-25T00:00:00", "scope": "NSE 500", "question": "count",
                              "sql": "SELECT COUNT(*) FROM nse500_companies", "rows": 1, "seconds": .1}]}
    record_ai(state, "total", {"operation": "sum", "metric": "sales"}, pd.DataFrame({"value": [10]}), .2, "sample.csv")
    h = merged_history(state)
    assert {r["channel"] for r in h} == {"CSV AI", "SQL"} and len(h) == 2


def test_sql_without_csv_and_history():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app" / "app.py")).run(timeout=30)
    app.sidebar.radio[0].set_value("Upload CSV").run(timeout=30)
    app.sidebar.radio[1].set_value("SQL Analyst").run(timeout=45)
    assert not app.exception
    assert any(x.label == "SQL business question" for x in app.text_input)
    app.sidebar.radio[1].set_value("Query History").run(timeout=30)
    assert not app.exception


def test_executive_overview():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app" / "app.py")).run(timeout=30)
    app.sidebar.radio[1].set_value("Executive Overview").run(timeout=30)
    assert not app.exception
    assert any(m.label == "Revenue" for m in app.metric)


def test_sql_result_chart_without_dataset():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app" / "app.py")).run(timeout=30)
    app.session_state["sql_result"] = {"columns": ["region", "profit"], "rows": [["West", 10], ["East", 20]],
                                       "seconds": .1, "truncated": False}
    app.sidebar.radio[0].set_value("Upload CSV").run(timeout=30)
    app.sidebar.radio[1].set_value("Visualization Studio").run(timeout=45)
    assert not app.exception
    assert any(r.label == "Chart data source" and r.value == "Latest SQL result" for r in app.radio)
