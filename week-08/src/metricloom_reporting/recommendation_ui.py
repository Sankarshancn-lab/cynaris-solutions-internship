"""Business actions presented within the executive reporting workspace."""
import os

import streamlit as st

from .insights import Context
from .recommendations import recommend


def render_recommendations(context: Context, consent: bool) -> None:
    st.subheader("Business recommendations")
    st.caption("Observed evidence, proposed action and KPI to monitor. No predicted outcomes.")
    a, b = st.columns(2)
    local = a.button("Generate local recommendations", key="m2_local")
    cloud = b.button("Rank recommendations with Groq", type="primary", key="m2_cloud",
                     disabled=not (context.cloud_allowed and consent and os.environ.get("GROQ_API_KEY")))
    identity = context.identity()
    if local or cloud:
        with st.spinner("Preparing evidence-linked actions..."):
            st.session_state["m8_recommendations"] = (
                identity, recommend(context, request_cloud=cloud, consent=consent))
    saved = st.session_state.get("m8_recommendations")
    if not saved or saved[0] != identity:
        st.info("Generate recommendations to review the suggested action plan.")
        return
    report = saved[1]
    st.caption(f"{report.source} | {report.status}")
    if not report.actions:
        st.info("No evidence-supported actions are available for this dataset.")
        return
    columns = st.columns(3)
    for column, priority in zip(columns, ("High", "Medium", "Low")):
        column.metric(f"{priority} priority", sum(a.priority == priority for a in report.actions))
    st.download_button("Download recommendations", report.markdown().encode("utf-8"),
                       "metricloom_business_recommendations.md", "text/markdown")
    for item in report.actions:
        with st.container(border=True):
            st.markdown(f"### {item.title}")
            st.caption(f"{item.priority} priority | Evidence ID: {item.evidence_id}")
            st.write(item.finding)
            st.markdown(f"**Supporting metric:** {item.supporting_metric}")
            st.markdown(f"**Business implication:** {item.implication}")
            st.markdown(f"**Proposed action:** {item.action}")
            st.markdown(f"**KPI to monitor:** {item.monitor}")
            st.caption(f"Limitations: {item.limitation}")
