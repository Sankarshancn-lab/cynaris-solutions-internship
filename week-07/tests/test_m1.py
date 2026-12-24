import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from analyst import calculate, validate_plan  # noqa: E402
from data_workspace import load_csv, profile, safe_csv  # noqa: E402


@pytest.fixture
def df():
    return load_csv(b"Region,Sales,Profit,Date\nWest,100,20,2024-01-01\nEast,50,-5,2024-02-01\nWest,100,20,2024-01-02\n", "a.csv")


def test_csv(df):
    assert df.shape == (3, 4)
    assert profile(df)["missing"].sum() == 0


def test_missing_duplicate():
    sample = load_csv(b"a,b\n1,\n1,\n", "a.csv")
    assert profile(sample)["missing"].sum() == 2
    assert sample.duplicated().sum() == 1


@pytest.mark.parametrize("raw", [b"", b"a,b\n", b"a,a\n1,2", b"a,b\n1,2,3", b"a\n\x00"])
def test_invalid(raw):
    with pytest.raises(ValueError):
        load_csv(raw, "x.csv")


def test_sum(df):
    assert calculate(df, {"operation": "sum", "metric": "Sales"}).value.iloc[0] == 250


def test_group(df):
    p = {"operation": "group_sum", "metric": "Profit", "group": "Region", "limit": 1}
    assert calculate(df, p).iloc[0].tolist() == ["West", 40]


def test_negative(df):
    p = {"operation": "negative_groups", "metric": "Profit", "group": "Region"}
    assert calculate(df, p).iloc[0].tolist() == ["East", -5]


def test_margin(df):
    p = {"operation": "group_margin", "metric": "Profit", "group": "Region", "denominator": "Sales"}
    assert calculate(df, p).value.tolist() == [20, -10]


def test_month(df):
    p = {"operation": "monthly_sum", "metric": "Sales", "date": "Date"}
    assert calculate(df, p).value.tolist() == [200, 50]


@pytest.mark.parametrize("p", [
    {"operation": "exec", "code": "import os"},
    {"operation": "sum", "metric": "unknown"},
    {"operation": "sum", "metric": "Region"},
    {"operation": "sum", "metric": "Sales", "limit": 9000},
    {"operation": "sum", "metric": "Sales", "script": "print(123)"},
])
def test_denied(df, p):
    with pytest.raises(ValueError):
        validate_plan(p, df)


def test_export():
    assert b"'=2+2" in safe_csv(pd.DataFrame({"x": ["=2+2"]}))


def test_app():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app" / "app.py")).run(timeout=30)
    assert not app.exception
    assert len(app.metric) == 4
    app.sidebar.radio[1].set_value("AI Data Analyst").run()
    assert not app.exception
    assert app.text_input[0].label == "Business question"
    app.sidebar.radio[0].set_value("Upload CSV").run()
    assert not app.exception
    assert "dataset" not in app.session_state


def test_structured_plan(df):
    from analyst import normalize_structured_plan
    raw = {"operation": "group_sum", "metric": "Profit", "group": "Region",
           "date": "", "denominator": "", "order": "desc", "limit": 1}
    assert normalize_structured_plan(raw, df)["limit"] == 1
    with pytest.raises(ValueError):
        normalize_structured_plan(dict(raw, denominator="Sales"), df)
    with pytest.raises(ValueError):
        normalize_structured_plan(dict(raw, injected_code="print(1)"), df)


def test_zero_profit_noise():
    df = pd.DataFrame({"product": ["near-zero", "near-zero", "loss"],
                       "profit": [0.3, -0.30000000000000004, -0.0001]})
    result = calculate(df, {"operation": "negative_groups", "metric": "profit", "group": "product"})
    assert result["group"].tolist() == ["loss"]


def test_monthly_operation_schema(df):
    from analyst import decode_operation_arguments, operation_argument_schema
    grammar = operation_argument_schema("monthly_sum", df)
    assert set(grammar["required"]) == {"metric", "date"}
    plan = decode_operation_arguments("monthly_sum", {"metric": "Sales", "date": "Date"}, df)
    assert calculate(df, plan).value.tolist() == [200, 50]
    with pytest.raises(ValueError):
        decode_operation_arguments("monthly_sum", {"metric": "Sales", "date": "Date", "group": "Date"}, df)


def test_group_operation_schema(df):
    from analyst import decode_operation_arguments
    args = {"metric": "Profit", "group": "Region", "order": "desc", "limit": 1}
    plan = decode_operation_arguments("group_sum", args, df)
    assert calculate(df, plan).iloc[0].tolist() == ["West", 40]
    with pytest.raises(ValueError):
        decode_operation_arguments("group_sum", dict(args, limit=True), df)


def test_presentation_controls():
    from analyst import presentation_controls
    assert presentation_controls("Show the top 10 products by sales.", "group_sum") == {"order": "desc", "limit": 10}
    assert presentation_controls("Identify products with negative total profit.", "negative_groups") == {"order": "asc", "limit": 0}
    assert presentation_controls("Which region has the highest profit?", "group_sum") == {"order": "desc", "limit": 1}
    assert presentation_controls("Show the bottom 5 regions.", "group_sum") == {"order": "asc", "limit": 5}
    with pytest.raises(ValueError):
        presentation_controls("Show top 5000 products", "group_sum")


def test_business_group_labels():
    from analyst import apply_group_label_policy
    df = pd.DataFrame({"product_id": ["A", "B"], "product_name": ["Widget", "Part"],
                       "profit": [5.0, -2.0]})
    plan = {"operation": "negative_groups", "metric": "profit", "group": "product_id"}
    named = apply_group_label_policy(plan, "List products with negative profit.", df)
    assert named["group"] == "product_name"
    assert calculate(df, named)["group"].tolist() == ["Part"]
    assert apply_group_label_policy(plan, "List product IDs.", df)["group"] == "product_id"


def test_negative_groups_not_truncated_by_model():
    from analyst import (
        apply_group_label_policy,
        decode_operation_arguments,
        presentation_controls,
    )
    df = pd.DataFrame({"product_id": ["A", "B", "C"], "product_name": ["Alpha", "Beta", "Gamma"],
                       "profit": [-1.0, -4.0, 2.0]})
    question = "Identify products with negative total profit."
    args = {"metric": "profit", "group": "product_id", **presentation_controls(question, "negative_groups")}
    plan = apply_group_label_policy(decode_operation_arguments("negative_groups", args, df), question, df)
    assert "limit" not in plan
    assert calculate(df, plan)["group"].tolist() == ["Beta", "Alpha"]
