"""Unified reporting and local-service readiness indicators."""
import os

import requests
import streamlit as st

from .report_service import PYTHON

HEALTH_URL = "http://127.0.0.1:8510/health"
DOCS_URL = "http://127.0.0.1:8510/docs"


def api_readiness(session_factory=None) -> str:
    try:
        factory = session_factory or requests.Session
        with factory() as session:
            session.trust_env = False  # loopback request only
            response = session.get(HEALTH_URL, timeout=(1, 2), allow_redirects=False)
            if response.status_code == 200 and response.json().get("status") == "ok":
                return "Ready"
            if response.status_code == 503:
                return "Degraded"
            return "Unexpected response"
    except (requests.exceptions.RequestException, ValueError, TypeError, AttributeError):
        return "Offline"


def render_platform_status() -> None:
    st.subheader("Reporting & API services")
    a, b, c = st.columns(3)
    a.metric("Groq credential", "Configured" if os.environ.get("GROQ_API_KEY") else "Not configured")
    b.metric("PowerPoint worker", "Available" if PYTHON.is_file() else "Missing")
    c.metric("Local API", api_readiness())
    st.caption("Groq credential presence does not prove live connectivity. API readiness uses a local health check.")
    st.link_button("Open API documentation", DOCS_URL)
    st.caption("Start the API separately using .venv-api\\Scripts\\python.exe scripts\\start_api.py.")
