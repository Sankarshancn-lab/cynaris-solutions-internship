import math

import pandas as pd
import streamlit as st
from chart_data import make_chart
from chart_renderers import plotly_figure


def fmt(value, currency=False, percent=False):
    if value is None:
        return "—"
    try:
        x = float(value)
    except (ValueError, TypeError):
        return str(value)
    if not math.isfinite(x):
        return "—"
    if percent:
        return f"{x:,.2f}%"
    if currency:
        return f"${x:,.2f}"
    return f"{x:,.0f}" if x.is_integer() else f"{x:,.2f}"


def kpis(df):
    result = {"rows": len(df), "columns": len(df.columns)}
    for col in ("sales", "profit"):
        if col in df and pd.api.types.is_numeric_dtype(df[col]):
            result[col] = float(df[col].sum(min_count=1))
    if "order_id" in df:
        result["orders"] = int(df["order_id"].nunique())
    if "customer_id" in df:
        result["customers"] = int(df["customer_id"].nunique())
    if "sales" in result and "profit" in result and result["sales"]:
        result["margin_pct"] = 100 * result["profit"] / result["sales"]
    return result


def render_overview(df, is_superstore):
    st.subheader("Executive Overview")
    stats = kpis(df)
    if "sales" in stats and "profit" in stats:
        a, b, c, d = st.columns(4)
        a.metric("Revenue", fmt(stats["sales"], currency=is_superstore))
        b.metric("Profit", fmt(stats["profit"], currency=is_superstore))
        c.metric("Profit margin", fmt(stats.get("margin_pct"), percent=True))
        d.metric("Distinct orders" if "orders" in stats else "Rows",
                 fmt(stats.get("orders", stats["rows"])))
        if "customers" in stats:
            st.caption(f"Customers: {stats['customers']:,} • Transaction rows: {stats['rows']:,}")
        charts = []
        for kind, x, y in [("Line", "order_date", "sales"), ("Bar", "region", "profit")]:
            if x in df and y in df:
                try:
                    charts.append(make_chart(df, kind, x, y, "sum"))
                except ValueError:
                    pass
        if charts:
            cols = st.columns(len(charts))
            for col, chart in zip(cols, charts):
                with col:
                    st.plotly_chart(plotly_figure(chart), use_container_width=True,
                                    key="overview_" + chart["kind"])
    else:
        a, b, c, d = st.columns(4)
        a.metric("Rows", f"{len(df):,}")
        b.metric("Columns", len(df.columns))
        c.metric("Missing cells", f"{int(df.isna().sum().sum()):,}")
        d.metric("Duplicate rows", f"{int(df.duplicated().sum()):,}")
        st.info("Business KPI cards appear when compatible sales and profit fields are present.")
