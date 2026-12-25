"""Reporting UI integrated into the original MetricLoom workspace."""
import os
import sqlite3
from pathlib import Path

import streamlit as st

from .groq_service import generate
from .insights import (
    SAMPLE_CSV_HASH,
    SAMPLE_DB_HASH,
    file_sha256,
    from_frame,
    from_industries,
)


def render_reports(df, source: str, sample_path: Path) -> None:
    from sql_catalog import DB, connect_readonly

    st.subheader("Executive Reports")
    st.caption("Verified analytics and governed AI narratives")
    scope = st.radio("Reporting scope", ["Current CSV workspace", "NSE 500 snapshot"], horizontal=True)
    try:
        if scope == "NSE 500 snapshot":
            verified = file_sha256(DB) == SAMPLE_DB_HASH
            conn = connect_readonly()
            try:
                columns = {row[1].casefold(): row[1] for row in conn.execute('PRAGMA table_info("nse500_companies")')}
                if "industry" not in columns:
                    raise ValueError("Industry field missing from approved table.")
                # Only retrieve aggregate industry counts, not company records.
                name = columns["industry"].replace('"', '""')
                counts = conn.execute(f'SELECT "{name}", COUNT(*) FROM "nse500_companies" '
                                      f'WHERE "{name}" IS NOT NULL GROUP BY "{name}"').fetchall()
            finally:
                conn.close()
            verified = verified and file_sha256(DB) == SAMPLE_DB_HASH
            context = from_industries(counts, sample_verified=verified)
        else:
            if df is None:
                st.info("Select or upload a dataset in the sidebar.")
                return
            dataset_key = st.session_state.get("dataset_key", ("", ""))
            verified = source == "Superstore sample" and dataset_key[1] == SAMPLE_CSV_HASH
            context = from_frame(df, sample_verified=verified)
    except (ValueError, OSError, RuntimeError, sqlite3.Error):
        st.error("The selected dataset could not be prepared for reporting.")
        return

    st.caption(context.scope)
    from .insights import display
    st.dataframe([{"Metric": e.label, "Value": display(e.value, e.unit), "Evidence": e.finding} for e in context.evidence],
                 hide_index=True, use_container_width=True)
    allowed = context.cloud_allowed
    st.write("Groq API key configured" if os.environ.get("GROQ_API_KEY") else "Groq API key not configured")
    consent = st.checkbox("I approve sending verified sample aggregates and evidence-based action candidates to Groq (no raw records).",
                          disabled=not allowed, key="m8_consent_" + context.identity()[:16])
    if not allowed:
        st.info("This scope is local-only. No uploaded records or unverified sample data can be sent.")
    report_type = st.radio("Report type", ["Executive summary", "Business recommendations", "PowerPoint report"], horizontal=True)
    if report_type == "PowerPoint report":
        from .report_ui import render_report_builder
        render_report_builder(context, df, counts if scope == "NSE 500 snapshot" else None)
        return
    if report_type == "Business recommendations":
        from .recommendation_ui import render_recommendations
        render_recommendations(context, consent)
        return
    a, b = st.columns(2)
    local = a.button("Generate local summary", type="secondary")
    cloud = b.button("Generate Groq summary", type="primary",
                     disabled=not (allowed and consent and os.environ.get("GROQ_API_KEY")))
    identity = context.identity()
    if local or cloud:
        with st.spinner("Preparing verified executive report..."):
            st.session_state["m8_report"] = (identity, generate(context, request_cloud=cloud, consent=consent))
    if "m8_report" in st.session_state:
        saved_identity, report = st.session_state["m8_report"]
        if saved_identity == identity:
            st.caption(report.status + (f" | {report.model}" if report.model else ""))
            st.markdown(report.text)
            st.download_button("Download executive summary", report.text.encode("utf-8"),
                               "metricloom_executive_summary.md", "text/markdown")
