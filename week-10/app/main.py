"""Streamlit entry point for MetricLoom BI."""

import logging

import streamlit as st
from forecasting import studio_views as views
from forecasting.studio_data import load_sales

st.set_page_config(page_title="MetricLoom BI | Forecasting Studio", layout="wide")
st.markdown(
    """<style>
.block-container {max-width:1340px;padding-top:3.4rem}
[data-testid="stSidebar"] {background:#f0f5f7}
[data-testid="stMetric"] {border-top:3px solid #00877e;background:white}
[data-testid="stMetricValue"] {color:#15354d;font-weight:650}
h1,h2,h3 {letter-spacing:-.025em;color:#163953}
</style>""",
    unsafe_allow_html=True,
)
pages = {
    "Sales forecast": views.sales,
    "Model comparison": views.comparison,
    "Sales patterns": views.patterns,
    "Anomaly review": views.anomalies,
    "NIFTY 50": views.market,
}
with st.sidebar:
    st.markdown("### MetricLoom BI")
    st.caption("FORECASTING STUDIO")
    st.divider()
    page = st.radio("Workspace", list(pages), label_visibility="collapsed")
    st.divider()
    st.caption("P74   /   WEEK 10")
    st.caption("Local analysis · Historical data")
st.caption(
    "FORECASTING STUDIO    /    "
    + ("INDIAN MARKET" if page == "NIFTY 50" else "SUPERSTORE  ·  USD")
)
st.title(page)
try:
    if page == "NIFTY 50":
        views.market()
    else:
        pages[page](load_sales())
except (OSError, ValueError, KeyError, TypeError, IndexError):
    logging.exception("Could not load forecast outputs")
    st.error(
        "Analysis files are incomplete or inconsistent. Run the analytical pipeline again, then refresh."
    )
