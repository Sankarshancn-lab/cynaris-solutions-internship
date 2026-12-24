import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VANNA_PY = ROOT.parent.parent / "Vanna AI" / ".venv" / "Scripts" / "python.exe"
WORKER = ROOT / "scripts" / "sql_worker.py"
SCOPES = ("Superstore", "NSE 500")


def worker_call(scope, action, **fields):
    if scope not in SCOPES or action not in {"inspect", "generate", "execute"}:
        raise ValueError("Unapproved action or database scope.")
    if not VANNA_PY.is_file():
        raise RuntimeError("Existing Vanna environment is unavailable.")
    # All persistent Vanna state is under week-07; never run from the standalone project.
    with tempfile.TemporaryDirectory(prefix="cia_sql_") as folder:
        result = Path(folder) / "result.json"
        log = Path(folder) / "worker.log"
        try:
            with log.open("w", encoding="utf-8") as out:
                p = subprocess.run([str(VANNA_PY), str(WORKER), str(result)],
                                   input=json.dumps({"scope": scope, "action": action, **fields}),
                                   text=True, encoding="utf-8", stdout=out, stderr=subprocess.STDOUT,
                                   cwd=ROOT, env=dict(os.environ, PYTHONUTF8="1", ANONYMIZED_TELEMETRY="False"),
                                   timeout=150 if action == "generate" else 20)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("SQL worker timed out.") from exc
        if p.returncode or not result.is_file():
            detail = log.read_text(encoding="utf-8", errors="replace")[-800:]
            raise RuntimeError("SQL worker failed: " + detail)
        if result.stat().st_size > 5 * 1024 * 1024:
            raise RuntimeError("Oversized SQL result.")
        response = json.loads(result.read_text(encoding="utf-8"))
        if not response.get("ok"):
            raise ValueError(response.get("error", "SQL worker rejected request."))
        return response["result"]
