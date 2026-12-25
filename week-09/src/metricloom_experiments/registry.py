"""Registry versions, validation-only selection and local trusted inference."""
import mlflow
import mlflow.sklearn
import numpy as np

from .config import MODEL_NAME
from .data import synthetic_example
from .training import log_evaluation


def select(runs: list[dict]) -> list[dict]:
    """Rank non-baseline models by AP, then F1 and stable algorithm name."""
    return sorted((r for r in runs if r["algorithm"] != "dummy"),
                  key=lambda r: (-r["metrics"]["validation_average_precision"],
                                 -r["metrics"]["validation_f1"], r["algorithm"]))


def register(client, runs, fingerprint, test) -> dict:
    ranked = select(runs)
    baseline = next(r for r in runs if r["algorithm"] == "dummy")
    versions = []
    for row in ranked[:2]:
        try:
            existing = client.search_model_versions(f"name = '{MODEL_NAME}'")
        except mlflow.exceptions.MlflowException as exc:
            if exc.error_code != "RESOURCE_DOES_NOT_EXIST":
                raise
            existing = []
        matches = [v for v in existing if v.run_id == row["run_id"]
                   and v.tags.get("pipeline_fingerprint") == fingerprint]
        if matches:
            entry = matches[0]
        else:
            # Only register model URIs emitted by this pipeline's own tracking runs.
            entry = mlflow.register_model(row["model_uri"], MODEL_NAME,
                                          tags={"pipeline_fingerprint": fingerprint,
                                                "algorithm": row["algorithm"],
                                                "purpose": "research"})
        entry = client.get_model_version(MODEL_NAME, entry.version)
        if entry.status != "READY" or entry.run_id != row["run_id"]:
            raise RuntimeError("Registered version not ready or source lineage mismatch")
        client.update_model_version(
            MODEL_NAME, entry.version,
            description=f"{row['algorithm']}; validation AP "
                        f"{row['metrics']['validation_average_precision']:.4f}. "
                        "Educational candidate; not deployed.")
        versions.append({"algorithm": row["algorithm"], "version": str(entry.version),
                         "run_id": row["run_id"]})
    client.update_registered_model(
        MODEL_NAME, description="Superstore quote-time loss risk research; no production deployment.")
    selected = versions[0]
    winner = ranked[0]
    # Load only own registered local model after confirming source run and fingerprint.
    uri = f"models:/{MODEL_NAME}/{selected['version']}"
    model = mlflow.sklearn.load_model(uri)
    example = synthetic_example()
    np.testing.assert_array_equal(model.predict(example), winner["synthetic_predictions"])
    np.testing.assert_allclose(model.predict_proba(example)[:, 1],
                               winner["synthetic_probabilities"], rtol=1e-8, atol=1e-10)
    run = client.get_run(winner["run_id"])
    if run.data.tags.get("holdout_evaluated") == "true":
        test_metrics = {k[5:]: v for k, v in run.data.metrics.items() if k.startswith("test_")}
        if "average_precision" not in test_metrics:
            raise RuntimeError("Holdout evaluation tag present but metrics missing")
    else:
        with mlflow.start_run(run_id=winner["run_id"]):
            test_metrics = log_evaluation(mlflow, model, test, "test")
            mlflow.set_tag("holdout_evaluated", "true")
    # Alias denotes selection by validation performance, never production.
    beat_baseline = (winner["metrics"]["validation_average_precision"] >
                     baseline["metrics"]["validation_average_precision"])
    client.set_registered_model_alias(MODEL_NAME, "selected_candidate", selected["version"])
    client.set_model_version_tag(MODEL_NAME, selected["version"], "beats_validation_baseline",
                                 str(beat_baseline).lower())
    alias = client.get_model_version_by_alias(MODEL_NAME, "selected_candidate")
    if str(alias.version) != selected["version"]:
        raise RuntimeError("Registry alias verification failed")
    return {"name": MODEL_NAME, "versions": versions, "selected": selected,
            "selection_metric": "validation_average_precision",
            "beats_validation_baseline": beat_baseline,
            "holdout_metrics": test_metrics, "registered_inference": "PASS",
            "alias": "selected_candidate", "alias_verification": "PASS"}
