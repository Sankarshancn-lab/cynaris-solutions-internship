import sys
import time
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2] / "week-07"
REPORT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPORT_ROOT / "src"))
sys.path.insert(0, str(ROOT / "src"))
from analyst import MODEL, calculate, request_plan  # noqa: E402
from business_overview import fmt, render_overview  # noqa: E402
from data_workspace import profile, safe_csv  # noqa: E402
from workspace_state import (  # noqa: E402
    clear_dataset,
    merged_history,
    record_ai,
    select_dataset,
)

st.set_page_config(page_title="MetricLoom BI | P74", layout="wide")
st.title("MetricLoom BI")
st.caption("P74 · Business intelligence workspace")

st.sidebar.header("Data source")
example = ROOT.parent / "data" / "processed" / "superstore_cleaned.csv"
source = st.sidebar.radio("Choose dataset", ["Superstore sample", "Upload CSV"])
uploaded = st.sidebar.file_uploader("CSV file", type=["csv"]) if source == "Upload CSV" else None
st.sidebar.caption(f"Local model: {MODEL}")
page = st.sidebar.radio("Workspace", [
    "Data Workspace", "Executive Overview", "AI Data Analyst", "Automated EDA",
    "Visualization Studio", "SQL Analyst", "Query History", "System Status", "Executive Reports",
])
df = None
name = ""
raw = None
try:
    if source == "Superstore sample" and example.is_file():
        raw, name = example.read_bytes(), example.name
    elif uploaded is not None:
        raw, name = uploaded.getvalue(), uploaded.name
    df = select_dataset(st.session_state, raw, name)
    if df is not None:
        st.sidebar.success(name)
except Exception as exc:
    clear_dataset(st.session_state)
    st.error(f"CSV could not be loaded: {exc}")

# SQL, history and system status are independent of the CSV source.
if page == "SQL Analyst":
    from sql_ui import render_sql
    render_sql()
elif page == "Query History":
    st.subheader("Query History")
    history = merged_history(st.session_state)
    if history:
        table = pd.DataFrame(history)
        st.dataframe(table, hide_index=True, use_container_width=True)
        a, b = st.columns(2)
        a.download_button("Export session history", safe_csv(table), "query_history.csv", "text/csv")
        if b.button("Clear session history"):
            st.session_state.pop("ai_history", None)
            st.session_state.pop("sql_history", None)
            st.rerun()
    else:
        st.info("Run a CSV or SQL analysis to build your session history.")
elif page == "System Status":
    from system_ui import render_system
    render_system()
    from metricloom_reporting.platform_ui import render_platform_status
    render_platform_status()
elif page == "Visualization Studio":
    from chart_ui import render_charts
    render_charts(df)
elif page == "Executive Reports":
    from metricloom_reporting.ui import render_reports
    render_reports(df, source, example)
elif df is None:
    st.info("Choose the sample dataset or upload a CSV to begin.")
elif page == "Executive Overview":
    render_overview(df, source == "Superstore sample")
else:
    a, b, c, d = st.columns(4)
    a.metric("Rows", f"{len(df):,}")
    b.metric("Columns", len(df.columns))
    c.metric("Missing cells", f"{int(df.isna().sum().sum()):,}")
    d.metric("Duplicate rows", f"{int(df.duplicated().sum()):,}")
    if page == "Data Workspace":
        st.subheader("Dataset preview")
        st.dataframe(df.head(100), hide_index=True, use_container_width=True)
        st.subheader("Column quality")
        table = profile(df)
        st.dataframe(table, hide_index=True, use_container_width=True)
        st.download_button("Export column profile", safe_csv(table), "column_profile.csv", "text/csv")
    elif page == "Automated EDA":
        from eda_ui import render_eda
        render_eda(df, st.session_state["dataset_key"])
    elif page == "AI Data Analyst":
        st.subheader("Ask your data")
        st.caption("Totals, group rankings, monthly sums, negative-profit groups and percentage margins.")
        question = st.text_input("Business question", max_chars=600, placeholder="What is the total revenue?")
        if st.button("Analyze", type="primary", disabled=not question.strip()):
            st.session_state.pop("result", None)
            started = time.monotonic()
            with st.spinner("Generating a restricted plan locally…"):
                try:
                    plan = request_plan(question, df)
                    result = calculate(df, plan)
                    st.session_state["result"] = (question, plan, result)
                    record_ai(st.session_state, question, plan, result, time.monotonic() - started, name)
                except Exception as exc:
                    st.error(f"Analysis unavailable: {exc}")
        if "result" in st.session_state:
            asked, plan, result = st.session_state["result"]
            st.write(asked)
            if len(result) == 1 and "value" in result:
                label = str(result.iloc[0, 0]).replace("_", " ").title()
                percent = plan["operation"] == "group_margin"
                curr = source == "Superstore sample" and plan.get("metric") in ("sales", "profit") and not percent
                st.metric(label, fmt(result.iloc[0]["value"], currency=curr, percent=percent))
            elif plan["operation"] == "negative_groups":
                st.caption(f"{len(result):,} negative groups displayed (maximum 1,000).")
            st.dataframe(result, hide_index=True, use_container_width=True)
            with st.expander("Validated analytical plan"):
                st.json(plan)
            st.download_button("Download result", safe_csv(result), "analysis.csv", "text/csv")
