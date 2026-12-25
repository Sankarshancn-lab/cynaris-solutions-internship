"""Start the private Week 9 MLflow server in the current console."""
import os
import subprocess
import sys
from pathlib import Path

WEEK = Path(__file__).resolve().parents[1]
TRACKING = WEEK / ".runtime" / "tracking"


def main() -> int:
    artifacts = TRACKING / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("MLFLOW_")}
    env.update({"MLFLOW_DISABLE_TELEMETRY": "true", "NO_PROXY": "127.0.0.1,localhost"})
    return subprocess.call([
        sys.executable, "-m", "mlflow", "server",
        "--backend-store-uri", "sqlite:///.runtime/tracking/mlflow.db",
        "--artifacts-destination", artifacts.as_uri(),
        "--host", "127.0.0.1", "--port", "5009", "--workers", "1",
        "--allowed-hosts", "127.0.0.1:5009,localhost:5009",
    ], cwd=WEEK, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
