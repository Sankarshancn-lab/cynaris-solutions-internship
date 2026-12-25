import json
import os
from pathlib import Path

import pandas as pd
from metricloom_reporting.groq_service import DEFAULT_MODEL
from metricloom_reporting.insights import from_frame, from_industries
from metricloom_reporting.recommendations import candidates, recommend
from streamlit.testing.v1 import AppTest


def test_action_traceability_and_rules():
    df = pd.DataFrame({"sales": [100.0, 100.0], "profit": [-20.0, 30.0],
                       "product_id": ["p1", "p2"], "discount": [0.5, 0.0]})
    context = from_frame(df, sample_verified=True)
    actions = candidates(context)
    ids = {e.id for e in context.evidence}
    assert all(item.evidence_id in ids for item in actions)
    assert len({a.id for a in actions}) == len(actions)
    by_id = {a.evidence_id: a for a in actions}
    assert by_id["gross_loss"].priority == "High"
    assert by_id["loss_products"].priority == "Medium"
    assert by_id["high_discount_margin"].priority == "High"
    assert "p1" not in json.dumps(context.cloud_payload())
    assert all(a.monitor and a.limitation and a.action for a in actions)


def test_priority_threshold():
    context = from_frame(pd.DataFrame({"sales": [1000.0], "profit": [-1.0]}))
    assert next(a for a in candidates(context) if a.evidence_id == "gross_loss").priority == "Medium"


def test_no_cloud_for_upload():
    context = from_frame(pd.DataFrame({"sales": [100.0], "profit": [5.0]}))
    def forbidden(*args):
        raise AssertionError("Cloud called for upload")
    report = recommend(context, request_cloud=True, consent=True, api_key="test", transport=forbidden)
    assert report.source == "Deterministic fallback"


def test_no_consent():
    context = from_industries([("Example", 4), ("Other", 1)], sample_verified=True)
    def forbidden(*args):
        raise AssertionError("Cloud called without consent")
    report = recommend(context, request_cloud=True, api_key="test", transport=forbidden)
    assert report.source == "Deterministic fallback"


def test_valid_ai_ranking():
    context = from_frame(pd.DataFrame({"sales": [100, 100], "profit": [-20, 30]}), sample_verified=True)
    actions = candidates(context)
    def fake(path, key, payload=None):
        if path == "/models":
            return {"data": [{"id": os.environ.get("METRICLOOM_GROQ_MODEL", DEFAULT_MODEL)}]}
        ids = [a.id for a in reversed(actions)]
        return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"ordered_ids": ids})}}]}
    report = recommend(context, request_cloud=True, consent=True, api_key="test", transport=fake)
    assert report.source == "Groq AI-ranked recommendations"
    assert {a.id for a in report.actions} == {a.id for a in actions}
    assert report.actions[0].priority == "High"
    assert "Proposed action:" in report.markdown()


def test_invented_action_rejected():
    context = from_industries([("Example", 4), ("Other", 1)], sample_verified=True)
    def fake(path, key, payload=None):
        if path == "/models":
            return {"data": [{"id": os.environ.get("METRICLOOM_GROQ_MODEL", DEFAULT_MODEL)}]}
        return {"choices": [{"finish_reason": "stop", "message": {"content": '{"ordered_ids":["invented"]}'}}]}
    report = recommend(context, request_cloud=True, consent=True, api_key="test", transport=fake)
    assert report.source == "Deterministic fallback"
    assert "invented" not in report.markdown()


def test_network_failure():
    context = from_industries([("Example", 4)], sample_verified=True)
    def fail(*args):
        raise OSError("private error")
    report = recommend(context, request_cloud=True, consent=True, api_key="test", transport=fail)
    assert report.source == "Deterministic fallback"
    assert "private error" not in report.status


def test_nse_snapshot_scope():
    report = recommend(from_industries([("Example", 4), ("Other", 1)], sample_verified=True))
    assert len(report.actions) == 1
    assert "not market-cap" in report.actions[0].limitation


def test_m2_app():
    app = Path(__file__).resolve().parents[1] / "app/app.py"
    at = AppTest.from_file(str(app), default_timeout=30).run()
    next(w for w in at.sidebar.radio if w.label == "Workspace").set_value("Executive Reports").run()
    next(w for w in at.radio if w.label == "Report type").set_value("Business recommendations").run()
    next(w for w in at.button if w.label == "Generate local recommendations").click().run()
    assert not at.exception
    assert any("Investigate loss-making transactions" in w.value for w in at.markdown)
