import streamlit as st
from chart_data import (
    KINDS,
    chart_table,
    date_columns,
    make_chart,
    numeric_columns,
    recommendation,
)
from chart_renderers import echarts_options, plotly_figure
from data_workspace import safe_csv
from streamlit_echarts import st_echarts


def render_charts(df):
    st.subheader("Visualization Studio")
    import pandas as pd

    choices = ["Current dataset"] if df is not None else []
    result = st.session_state.get("result")
    sql_result = st.session_state.get("sql_result")
    if result is not None:
        choices.append("Latest AI result")
    if sql_result is not None:
        choices.append("Latest SQL result")
    if not choices:
        st.info("Select a CSV or execute an SQL query to create a chart.")
        return
    source = st.radio("Chart data source", choices, horizontal=True)
    if source == "Latest SQL result":
        data = pd.DataFrame(sql_result["rows"], columns=sql_result["columns"])
    elif source == "Latest AI result":
        data = result[2]
    else:
        data = df
    if data.empty:
        st.info("No data available for this chart source.")
        return
    nums = numeric_columns(data)
    dates = date_columns(data)
    if "month" in data.columns and "value" in data.columns:
        suggested = "Line"
    else:
        suggested = recommendation(data)
    choice = st.selectbox("Chart type", ["Automatic", *KINDS])
    kind = suggested if choice == "Automatic" else choice
    st.caption(f"Recommended: {suggested}. Showing {kind}.")
    left, mid, right = st.columns(3)
    x = y = None
    agg = "sum"
    limit = 15
    cats = [c for c in data.columns if c not in nums]
    def pick(container, label, choices, default=None, key=None):
        if not choices:
            return None
        index = choices.index(default) if default in choices else 0
        return container.selectbox(label, choices, index=index, key=key)
    metric_default = "sales" if "sales" in nums else ("value" if "value" in nums else (nums[0] if nums else None))
    if kind in {"Bar", "Donut", "Treemap", "Line"}:
        options = list(data.columns) if kind != "Line" else list(dict.fromkeys(dates + nums))
        if not options:
            st.info("No suitable axis columns.")
            return
        default = "order_date" if "order_date" in options and kind == "Line" else (
            dates[0] if dates and kind == "Line" else ("region" if "region" in options else (cats[0] if cats else options[0])))
        x = pick(left, "Group / axis", options, default, key="chart_x_" + kind)
        aggregates = ["sum", "count"] if kind in {"Donut", "Treemap"} else ["sum", "mean", "count"]
        agg = mid.selectbox("Aggregation", aggregates if nums else ["count"], key="chart_agg_" + kind)
        if agg != "count":
            y = pick(right, "Measure", nums, metric_default, key="chart_y_" + kind)
        if kind != "Line":
            limit = st.slider("Group limit", 3, 30, 15, key="chart_limit_" + kind)
    elif kind == "Scatter":
        if len(nums) < 2:
            st.info("Choose a dataset with two numeric measures.")
            return
        x = pick(left, "X measure", nums, metric_default, key="chart_scatter_x")
        alternatives = [c for c in nums if c != x]
        y = pick(mid, "Y measure", alternatives, "profit", key="chart_scatter_y")
    elif kind == "Histogram":
        x = pick(left, "Numerical measure", nums, metric_default, key="chart_hist")
    elif kind == "Box":
        y = pick(left, "Numerical measure", nums, metric_default, key="chart_box_y")
        x = pick(mid, "Group (optional)", [None, *cats], None, key="chart_box_x")
    engine = st.radio("Chart engine", ["Both", "Plotly", "ECharts"], horizontal=True)
    try:
        spec = make_chart(data, kind, x, y, agg, limit)
        if spec["note"]:
            st.caption(spec["note"])
        if engine == "Both":
            a, b = st.columns(2)
            with a:
                st.markdown("**Plotly**")
                st.plotly_chart(plotly_figure(spec), use_container_width=True, key="cia_plotly")
            with b:
                st.markdown("**Apache ECharts**")
                st_echarts(options=echarts_options(spec), height="445px", theme="dark", key="cia_echarts")
        elif engine == "Plotly":
            st.plotly_chart(plotly_figure(spec), use_container_width=True, key="cia_plotly")
        else:
            st_echarts(options=echarts_options(spec), height="445px", theme="dark", key="cia_echarts")
        with st.expander("Calculated chart data"):
            table = chart_table(spec)
            st.dataframe(table, hide_index=True, use_container_width=True)
            st.download_button("Download chart data", safe_csv(table), "chart_data.csv", "text/csv")
    except (ValueError, TypeError) as exc:
        st.warning(str(exc))
