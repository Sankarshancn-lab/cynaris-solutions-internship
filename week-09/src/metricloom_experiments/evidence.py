"""Verify the local model registry and persist a simulated A/B run."""
import hashlib
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import mlflow

from .ab_testing import PARAMS, interpretation, plot, simulate
from .config import MODEL_NAME, RUNTIME, URI
from .tracking import connect

AB_NAME = "MetricLoom - SIMULATED Checkout A-B"


def verify_models(client) -> list[dict]:
    files = sorted((RUNTIME / "m1_m2").glob("*_status.json"), reverse=True)
    if not files:
        raise RuntimeError("Missing M1/M2 report")
    saved = json.loads(files[0].read_text(encoding="utf-8"))
    if any(saved[k] != "PASS" for k in ("m1", "m2", "protected_files_after")):
        raise RuntimeError("Latest M1/M2 report did not pass")
    registry = saved["registry"]
    versions = {v["run_id"]: str(v["version"]) for v in registry["versions"]}
    alias = client.get_model_version_by_alias(MODEL_NAME, "selected_candidate")
    if len(set(versions.values())) != 2 or len(versions) != 2:
        raise RuntimeError("Expected two distinct versions")
    if (alias.run_id != registry["selected"]["run_id"]
            or str(alias.version) != versions[alias.run_id]
            or registry["registered_inference"] != "PASS"):
        raise RuntimeError("Selected candidate or inference evidence mismatch")
    rows = []
    for row in saved["runs"]:
        rid = row["run_id"]
        run = client.get_run(rid)
        if run.info.status != "FINISHED" or run.data.tags["algorithm"] != row["algorithm"]:
            raise RuntimeError("Unexpected run status or algorithm")
        if rid in versions:
            entry = client.get_model_version(MODEL_NAME, versions[rid])
            if entry.run_id != rid or entry.status != "READY":
                raise RuntimeError("Model version source mismatch")
        metrics = {}
        for name in ("average_precision", "precision", "recall", "f1", "roc_auc"):
            key = "validation_" + name
            value = run.data.metrics[key]
            if not math.isclose(value, row["metrics"][key], abs_tol=1e-10):
                raise RuntimeError(f"Metric mismatch: {key}")
            metrics[name] = value
        rows.append({"algorithm": row["algorithm"], "run_id": rid, "version": versions.get(rid),
                     "selected": rid == alias.run_id, **metrics})
    if len({r["run_id"] for r in rows}) != 4 or not versions.keys() <= {r["run_id"] for r in rows}:
        raise RuntimeError("Incomplete comparison")
    print("PASS Four live runs and two model versions verified")
    print("Selected holdout metrics:", json.dumps(registry["holdout_metrics"]))
    return sorted(rows, key=lambda r: -r["average_precision"])


def track_ab(client) -> dict:
    metrics = simulate()
    code = Path(__file__).with_name("ab_testing.py").read_bytes()
    key = hashlib.sha256(code + json.dumps(PARAMS, sort_keys=True).encode()).hexdigest()
    exp = mlflow.set_experiment(AB_NAME)
    previous = client.search_runs([exp.experiment_id],
        filter_string=f"tags.simulation_key = '{key}' AND attributes.status = 'FINISHED'")
    if previous:
        rid = previous[0].info.run_id
    else:
        with mlflow.start_run(experiment_id=exp.experiment_id,
                               run_name="SIMULATED - Standard vs simplified checkout",
                               tags={"simulation_key": key, "data_origin": "SIMULATED"}) as run:
            rid = run.info.run_id
            mlflow.log_params(PARAMS)
            mlflow.log_metrics(metrics)
            mlflow.log_dict({"origin": "SIMULATED", "parameters": PARAMS, "results": metrics,
                             "H0": "pB = pA", "H1": "pB != pA",
                             "method": "Two-sided pooled z test, unpooled 95% Wald interval",
                             "interpretation": interpretation(metrics)}, "SIMULATED_summary.json")
            fig = plot(metrics)
            try:
                mlflow.log_figure(fig, "SIMULATED_checkout.png")
            finally:
                plt.close(fig)
    actual = client.get_run(rid)
    if actual.info.status != "FINISHED" or actual.data.tags["data_origin"] != "SIMULATED":
        raise RuntimeError("Simulation status or label missing")
    if not all(math.isclose(actual.data.metrics[k], v, abs_tol=1e-10) for k, v in metrics.items()):
        raise RuntimeError("A/B metric verification failed")
    if any(actual.data.params.get(k) != str(v) for k, v in PARAMS.items()):
        raise RuntimeError("A/B parameter verification failed")
    artifacts = {a.path for a in client.list_artifacts(rid) if (a.file_size or 0) > 0}
    if not {"SIMULATED_checkout.png", "SIMULATED_summary.json"} <= artifacts:
        raise RuntimeError("Simulation artifacts missing")
    return {"experiment": AB_NAME, "run_id": rid, "reused": bool(previous),
            "metrics": metrics, "interpretation": interpretation(metrics)}


def collect() -> dict:
    client = connect()
    if mlflow.get_tracking_uri() != URI:
        raise RuntimeError("Unexpected tracking URI")
    return {"models": verify_models(client), "simulated_ab": track_ab(client)}
