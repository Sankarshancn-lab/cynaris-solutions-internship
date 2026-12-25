"""Start a temporary private Uvicorn server; test actual loopback HTTP endpoints."""
import os
import secrets
import socket
import subprocess
import sys
import time
import zipfile
from io import BytesIO
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    key = secrets.token_urlsafe(32)
    env = os.environ.copy()
    env["METRICLOOM_API_KEY"] = key
    env.pop("GROQ_API_KEY", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", "api.main:app",
                             "--host", "127.0.0.1", "--port", str(port), "--no-access-log", "--no-proxy-headers"],
                             cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    headers = {"X-MetricLoom-Key": key}
    session = requests.Session()
    # This is only local loopback, not an external provider request.
    session.trust_env = False
    def get(path, expected=200, auth=True):
        r = session.get(base + path, headers=headers if auth else {}, timeout=30)
        assert r.status_code == expected, f"{path}: {r.status_code} != {expected}"
        print(f"GET {path}: {r.status_code} PASS", flush=True)
        return r

    def post(path, body, expected=200):
        r = session.post(base + path, json=body, headers=headers, timeout=90)
        assert r.status_code == expected, f"{path}: {r.status_code} != {expected}"
        print(f"POST {path}: {r.status_code} PASS", flush=True)
        return r

    try:
        for _ in range(60):
            if proc.poll() is not None:
                raise RuntimeError("Local API process exited.")
            try:
                if session.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except requests.RequestException:
                time.sleep(0.5)
        else:
            raise RuntimeError("Local API startup timed out.")
        get("/health", auth=False)
        get("/docs", auth=False)
        get("/openapi.json", auth=False)
        get("/api/v1/metrics", expected=401, auth=False)
        metrics = get("/api/v1/metrics").json()
        revenue = next(e["value"] for e in metrics["metrics"] if e["id"] == "sales")
        assert abs(revenue - 2297200.86) < 0.01
        get("/api/v1/insights?scope=nse500")
        post("/api/v1/executive-summary", {"scope": "superstore"})
        post("/api/v1/recommendations", {"scope": "superstore"})
        post("/api/v1/recommendations", {"use_groq": True}, expected=400)
        report = post("/api/v1/reports/pptx", {"scope": "superstore"})
        with zipfile.ZipFile(BytesIO(report.content)) as archive:
            assert archive.testzip() is None
        print("Actual local HTTP benchmark: 10/10 checks passed.")
        print("Cloud API calls: none. Public exposure: none.")
        return 0
    finally:
        session.close()
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
