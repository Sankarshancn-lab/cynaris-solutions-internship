"""PowerPoint report-builder UI; reuse saved results for the same evidence context."""
import hashlib
import subprocess

import streamlit as st

from .report_service import export_pptx, make_payload


def render_report_builder(context, df, counts=None):
    st.subheader("PowerPoint report")
    st.caption("Editable executive presentation. Export never starts a cloud request.")
    identity = context.identity()
    saved_summary = st.session_state.get("m8_report")
    saved_actions = st.session_state.get("m8_recommendations")
    summary = saved_summary[1] if saved_summary and saved_summary[0] == identity else None
    actions = saved_actions[1] if saved_actions and saved_actions[0] == identity else None
    st.write(f"Executive summary: {summary.source if summary else 'Deterministic local'}")
    st.write(f"Recommendations: {actions.source if actions else 'Deterministic local'}")
    export_identity = hashlib.sha256(repr((identity, summary, actions)).encode()).hexdigest()
    if st.button("Build PowerPoint presentation", type="primary", key="m3_build"):
        try:
            with st.spinner("Building editable PowerPoint slides..."):
                payload = make_payload(context, df, counts, summary, actions)
                result = export_pptx(payload)
            st.session_state["m8_pptx"] = (export_identity, result)
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
            st.error("PowerPoint generation failed. Run the local validation script.")
    saved = st.session_state.get("m8_pptx")
    if saved and saved[0] == export_identity:
        st.success("PowerPoint presentation generated and structurally validated.")
        st.download_button("Download PowerPoint (.pptx)", saved[1], "metricloom_executive_report.pptx",
                           "application/vnd.openxmlformats-officedocument.presentationml.presentation")
