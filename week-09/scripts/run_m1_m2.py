"""Run the tracked pipeline against the private server."""
import os
import sys
from pathlib import Path

for key in list(os.environ):
    if key.startswith("MLFLOW_"):
        del os.environ[key]
os.environ["MPLBACKEND"] = "Agg"
os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from metricloom_experiments.pipeline import run  # noqa: E402

if __name__ == "__main__":
    run()
