import zipfile
from io import BytesIO
from pathlib import Path

import pandas as pd
from metricloom_reporting.insights import from_frame, from_industries
from metricloom_reporting.report_service import export_pptx, make_payload
from streamlit.testing.v1 import AppTest


def test_superstore_export():
    df = pd.DataFrame({"sales": [100.0, 200.0], "profit": [-25.0, 40.0],
                       "order_date": ["2024-01-01", "2024-02-01"],
                       "region": ["East", "West"], "category": ["Furniture", "Technology"],
                       "product_id": ["A", "B"], "discount": [0.5, 0.0]})
    context = from_frame(df, sample_verified=True)
    payload = make_payload(context, df)
    assert len(payload["charts"]) == 3
    content = export_pptx(payload)
    with zipfile.ZipFile(BytesIO(content)) as archive:
        assert archive.testzip() is None
        assert any(name.startswith("ppt/charts/chart") for name in archive.namelist())
        assert b"MetricLoom BI" in archive.read("ppt/slides/slide1.xml")
        assert any(b"300.00" in archive.read(name) for name in archive.namelist()
                   if name.startswith("ppt/slides/slide") and name.endswith(".xml"))


def test_nse_and_generic_export():
    context = from_industries([("Example industry", 5), ("Other", 2)], sample_verified=True)
    assert export_pptx(make_payload(context, counts=[("Example industry", 5), ("Other", 2)]))[:2] == b"PK"
    generic = from_frame(pd.DataFrame({"x": [1, 2, 3]}))
    assert export_pptx(make_payload(generic))[:2] == b"PK"


def test_invalid_evidence_rejected():
    import pytest
    with pytest.raises(RuntimeError):
        export_pptx({"scope": "empty", "evidence": []})


def test_report_builder_ui():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app/app.py"), default_timeout=60).run()
    next(w for w in at.sidebar.radio if w.label == "Workspace").set_value("Executive Reports").run()
    next(w for w in at.radio if w.label == "Report type").set_value("PowerPoint report").run()
    next(w for w in at.button if w.label == "Build PowerPoint presentation").click().run()
    assert not at.exception
    assert any("PowerPoint presentation generated" in w.value for w in at.success)
