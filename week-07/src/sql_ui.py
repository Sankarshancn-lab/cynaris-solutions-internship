import datetime

import pandas as pd
import streamlit as st
from chart_data import make_chart, numeric_columns
from chart_renderers import plotly_figure
from data_workspace import safe_csv
from sql_catalog import validate_question
from sql_service import SCOPES, worker_call


def render_sql():
    st.subheader("SQL Analyst")
    st.caption("Natural language → Vanna SQL → read-only SQLite execution")
    scope = st.radio("Approved data source", SCOPES, horizontal=True, key="sql_scope")
    if st.session_state.get("sql_active_scope") != scope:
        st.session_state["sql_active_scope"] = scope
        st.session_state.pop("sql_draft", None)
        st.session_state.pop("sql_result", None)
        st.session_state.pop("sql_schema", None)
    if "sql_schema" not in st.session_state:
        try:
            st.session_state["sql_schema"] = worker_call(scope, "inspect")
        except Exception as exc:
            st.error(str(exc))
            return
    catalog = st.session_state["sql_schema"]
    a, b, c = st.columns(3)
    a.metric("Database", "internship.db")
    b.metric("Approved table", catalog["table"])
    c.metric("Rows", f"{catalog['rows']:,}")
    with st.expander("Available columns"):
        st.dataframe(pd.DataFrame(catalog["columns"]), hide_index=True, use_container_width=True)
    question = st.text_input("SQL business question", max_chars=600,
                             placeholder="What is the total revenue?" if scope == "Superstore" else "How many companies are listed?")
    if st.button("Generate SQL", type="primary", disabled=not question.strip()):
        st.session_state.pop("sql_draft", None)
        st.session_state.pop("sql_result", None)
        with st.spinner("Retrieving schema and generating SQL locally…"):
            try:
                valid_question = validate_question(question)
                st.session_state["sql_draft"] = (scope, valid_question, worker_call(scope, "generate", question=valid_question))
            except Exception as exc:
                st.error(str(exc))
    draft = st.session_state.get("sql_draft")
    if draft:
        _, asked, generated = draft
        st.write(asked)
        st.code(generated["sql"], language="sql")
        st.caption(f"Validated SELECT and SQLite preparation • {generated.get('attempts', 1)} generation attempt(s). Execution remains read-only.")
        with st.expander("Vanna retrieval evidence"):
            st.json(generated["retrieval"])
        if st.button("Execute SQL"):
            try:
                with st.spinner("Running read-only query…"):
                    response = worker_call(scope, "execute", sql=generated["sql"])
                st.session_state["sql_result"] = response
                history = st.session_state.setdefault("sql_history", [])
                history.insert(0, {"time": datetime.datetime.now().isoformat(timespec="seconds"),
                                  "scope": scope, "question": asked, "sql": generated["sql"],
                                  "rows": len(response["rows"]), "seconds": response["seconds"]})
                del history[30:]
            except Exception as exc:
                st.session_state.pop("sql_result", None)
                st.error(str(exc))
    result = st.session_state.get("sql_result")
    if result is not None:
        df = pd.DataFrame(result["rows"], columns=result["columns"])
        st.subheader("Query results")
        if df.shape == (1, 1):
            from business_overview import fmt
            value = df.iloc[0, 0]
            label = str(df.columns[0])
            curr = scope == "Superstore" and any(word in label.casefold() for word in ("sales", "revenue", "profit", "loss")) and "margin" not in label.casefold()
            st.metric(label.replace("_", " ").title(), fmt(value, currency=curr, percent="margin" in label.casefold()))
        st.caption(f"{len(df):,} rows returned in {result['seconds']:.4f}s")
        if result["truncated"]:
            st.warning("Results are limited to 1,000 rows.")
        st.dataframe(df, hide_index=True, use_container_width=True)
        st.download_button("Download SQL result", safe_csv(df), "sql_result.csv", "text/csv")
        if len(df) > 1:
            nums = numeric_columns(df)
            cats = [c for c in df.columns if c not in nums]
            if nums and cats and df[cats[0]].is_unique:
                try:
                    spec = make_chart(df, "Bar", cats[0], nums[0], "sum", 20)
                    st.plotly_chart(plotly_figure(spec), use_container_width=True)
                except ValueError:
                    pass
    history = st.session_state.get("sql_history", [])
    if history:
        with st.expander("SQL query history"):
            st.dataframe(pd.DataFrame(history), hide_index=True, use_container_width=True)
            st.download_button("Export SQL history", safe_csv(pd.DataFrame(history)), "sql_history.csv", "text/csv")
