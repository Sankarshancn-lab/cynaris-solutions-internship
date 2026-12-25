import zipfile
from io import BytesIO

from api.main import create_app
from fastapi.testclient import TestClient

KEY = "local-test-key-1234567890"
HEADERS = {"X-MetricLoom-Key": KEY}


def client(limit=60):
    return TestClient(create_app(KEY, max_requests=limit))


def test_authentication():
    with client() as c:
        assert c.get("/api/v1/metrics").status_code == 401
        assert c.get("/api/v1/metrics", headers={"X-MetricLoom-Key": "wrong"}).status_code == 401


def test_metrics_and_insights():
    with client() as c:
        response = c.get("/api/v1/metrics", headers=HEADERS)
        assert response.status_code == 200
        values = {e["id"]: e["value"] for e in response.json()["metrics"]}
        assert values["rows"] == 9994
        assert abs(values["sales"] - 2297200.86) < 0.01
        response = c.get("/api/v1/insights?scope=nse500", headers=HEADERS)
        assert response.status_code == 200
        values = {e["id"]: e["value"] for e in response.json()["evidence"]}
        assert values["companies"] == 500 and values["industries"] == 20


def test_schema_docs_and_health():
    with client() as c:
        assert c.get("/health").status_code == 200
        assert c.get("/docs").status_code == 200
        document = c.get("/openapi.json").json()
        assert "MetricLoomKey" in document["components"]["securitySchemes"]
        assert "/api/v1/reports/pptx" in document["paths"]


def test_local_reports_and_consent():
    with client() as c:
        body = {"scope": "superstore", "use_groq": False, "cloud_consent": False}
        summary = c.post("/api/v1/executive-summary", json=body, headers=HEADERS)
        assert summary.status_code == 200 and summary.json()["source"] == "Deterministic local"
        rec = c.post("/api/v1/recommendations", json=body, headers=HEADERS)
        assert rec.status_code == 200 and len(rec.json()["actions"]) >= 2
        body["use_groq"] = True
        assert c.post("/api/v1/recommendations", json=body, headers=HEADERS).status_code == 400


def test_invalid_inputs_and_limit():
    with client() as c:
        assert c.get("/api/v1/metrics?scope=../../secret", headers=HEADERS).status_code == 422
        assert c.post("/api/v1/executive-summary", json={"scope": "superstore", "use_groq": "true"}, headers=HEADERS).status_code == 422
        assert c.post("/api/v1/reports/pptx", json={"scope": "superstore", "sql": "SELECT *"}, headers=HEADERS).status_code == 422
        assert c.post("/api/v1/executive-summary", content=b"x"*17000, headers=HEADERS).status_code == 413
        assert c.get("/api/v1/metrics", headers={**HEADERS, "Host": "example.org"}).status_code == 400


def test_rate_limit():
    with client(limit=2) as c:
        for _ in range(2):
            assert c.get("/api/v1/metrics", headers={"X-MetricLoom-Key": "bad"}).status_code == 401
        assert c.get("/api/v1/metrics", headers=HEADERS).status_code == 429


def test_pptx():
    with client() as c:
        response = c.post("/api/v1/reports/pptx", json={"scope": "superstore"}, headers=HEADERS)
        assert response.status_code == 200
        assert "presentationml.presentation" in response.headers["content-type"]
        with zipfile.ZipFile(BytesIO(response.content)) as archive:
            assert archive.testzip() is None
            assert "ppt/presentation.xml" in archive.namelist()
