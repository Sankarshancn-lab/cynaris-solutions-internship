"""M1/M2 pipeline: verify, fit, track, register and perform holdout evaluation."""
import json
import time

from .config import RUNTIME, fingerprint, verify_m0, verify_protected
from .data import load_partitions
from .registry import register
from .tracking import connect, train_runs


def run() -> dict:
    verify_m0()
    verify_protected()
    report = {"milestone": "M1_M2", "m1": "PENDING", "m2": "PENDING"}
    path = RUNTIME / "m1_m2" / f"{time.time_ns()}_status.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        key = fingerprint()
        parts = load_partitions()
        client = connect()
        runs = train_runs(parts, key, client)
        report.update({"m1": "PASS", "fingerprint": key, "runs": runs})
        report["registry"] = register(client, runs, key, parts["test"])
        report["m2"] = "PASS"
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        if report["m1"] == "PENDING":
            report["m1"] = "FAIL"
        else:
            report["m2"] = "FAIL"
        raise
    finally:
        try:
            verify_protected()
            report["protected_files_after"] = "PASS"
        except Exception:
            report["protected_files_after"] = "FAIL"
            raise
        finally:
            path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print("========== WEEK 9 M1/M2 REPORT ==========")
            print(json.dumps(report, indent=2))
            print(f"Report: {path}")
    return report
