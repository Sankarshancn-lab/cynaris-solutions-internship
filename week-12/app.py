"""Streamlit release entry point. M6 keeps the original pre-commit QA checks."""
from contextlib import closing
import p74_w12_m6 as app

def release_source():
    path = app.m5.safe_source(app.HERE.parent, "database/internship.db")
    expected = "305ea69ecac6af8c53750f4862f9a6ff6bcb325ce42be9133f290e115bb42b23"
    app.check(app.m2.sha256(path) == expected, "Source hash mismatch")
    with closing(app.m2.open_sqlite(path)) as src:
        projection, _ = app.m2.projection(src)
        app.check(app.m5.kpis_match(app.m2.get_kpis(src, projection)), "KPI mismatch")
    return {"source": path}, {"source_sha256": expected, "configuration_findings_open": 1}

if __name__ == "__main__":
    original = app.prerequisites
    try:
        app.prerequisites = release_source
        app.ui()
    finally:
        app.prerequisites = original
