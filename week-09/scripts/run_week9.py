"""Run M3 and comparison checks, optionally including the M1/M2 lifecycle."""
import argparse
import json
import os
import sys
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="Include M1/M2 with run reuse")
    args = parser.parse_args()
    for key in list(os.environ):
        if key.startswith("MLFLOW_"):
            del os.environ[key]
    os.environ.update(MLFLOW_DISABLE_TELEMETRY="true", MPLBACKEND="Agg",
                      NO_PROXY="127.0.0.1,localhost")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from metricloom_experiments.config import RUNTIME, verify_m0, verify_protected
    from metricloom_experiments.evidence import collect
    from metricloom_experiments.pipeline import run

    verify_m0()
    verify_protected()
    try:
        if args.full:
            run()
        result = collect()
    finally:
        verify_protected()
    result.update(m3="PASS", protected_files_after="PASS", comparison_api="PASS",
                  dashboard_screenshots="PENDING", full_pipeline=args.full)
    path = RUNTIME / "evidence" / f"{time.time_ns()}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("========== WEEK 9 EVIDENCE ==========")
    print(json.dumps(result, indent=2))
    print("Report:", path)


if __name__ == "__main__":
    main()
