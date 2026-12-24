import json
import urllib.request
from pathlib import Path

import streamlit as st
from sql_service import worker_call

ROOT = Path(__file__).resolve().parents[1]


def render_system():
    st.subheader("System Status")
    checks = []
    for name, file in [("CSV AI", "m1_status.json"), ("Automated EDA", "m2_status.json"),
                       ("Visualization", "m3_status.json"), ("SQL Analyst", "m4_status.json")]:
        p = ROOT / "reports" / file
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            status = "Validated" if data.get("tests") == "Validated" and data.get("deps") == "Validated" and (
                data.get("live") == "Validated" if name in ("CSV AI", "SQL Analyst") else
                data.get("charts") == "Validated" if name == "Visualization" else
                data.get("ydata") == data.get("sweetviz") == "Validated") else "Review required"
        except (OSError, ValueError):
            status = "No evidence"
        checks.append({"Module": name, "Last technical validation": status})
    st.dataframe(checks, hide_index=True, use_container_width=True)
    st.caption("Archived validation reports are separate from live service availability.")
    if st.button("Check live services"):
        results = []
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open("http://127.0.0.1:11434/api/tags", timeout=4) as response:
                models = json.loads(response.read(1000000)).get("models", [])
            found = any(m.get("name") == "qwen2.5-coder:3b" or m.get("model") == "qwen2.5-coder:3b" for m in models)
            results.append({"Service": "Ollama model", "Status": "Ready" if found else "Model not found"})
        except Exception:
            results.append({"Service": "Ollama model", "Status": "Unavailable"})
        for scope in ("Superstore", "NSE 500"):
            try:
                data = worker_call(scope, "inspect")
                results.append({"Service": scope + " database", "Status": f"Ready · {data['rows']:,} rows"})
            except Exception:
                results.append({"Service": scope + " database", "Status": "Unavailable"})
        st.session_state["live_services"] = results
    if "live_services" in st.session_state:
        st.dataframe(st.session_state["live_services"], hide_index=True, use_container_width=True)
    st.caption("All processing is local; query history and uploaded datasets reside in session memory.")
