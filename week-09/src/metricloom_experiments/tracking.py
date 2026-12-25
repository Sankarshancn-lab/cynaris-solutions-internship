"""Real MLflow run logging and safe resume by source fingerprint."""
import json
import subprocess
import time
from importlib.metadata import version

import mlflow
import mlflow.sklearn
from mlflow import MlflowClient
from mlflow.models import infer_signature

from .config import (
    CSV,
    EXPERIMENT,
    HASHES,
    ROOT,
    SEED,
    TEST_START,
    URI,
    VALIDATION_START,
)
from .data import FEATURES, synthetic_example
from .training import importance, log_evaluation, models


def connect() -> MlflowClient:
    mlflow.set_tracking_uri(URI)
    mlflow.set_registry_uri(URI)
    return MlflowClient(tracking_uri=URI, registry_uri=URI)


def train_runs(parts, fingerprint: str, client: MlflowClient) -> list[dict]:
    experiment = mlflow.set_experiment(EXPERIMENT)
    results = []
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    for name, model in models().items():
        query = (f"tags.pipeline_fingerprint = '{fingerprint}' AND "
                 f"tags.algorithm = '{name}' AND attributes.status = 'FINISHED'")
        previous = client.search_runs([experiment.experiment_id], filter_string=query)
        complete = [run for run in previous if run.data.tags.get("model_uri")
                    and run.data.tags.get("synthetic_predictions")
                    and "validation_average_precision" in run.data.metrics]
        if complete:
            saved = complete[0]
            print(f"Reusing verified finished run: {name} {saved.info.run_id}", flush=True)
        else:
            with mlflow.start_run(run_name=name, experiment_id=experiment.experiment_id,
                                  tags={"pipeline_fingerprint": fingerprint,
                                        "algorithm": name, "git_revision": revision,
                                        "purpose": "internship research, not production"}) as run:
                mlflow.log_params({
                    "seed": SEED, "dataset_sha256": HASHES[CSV],
                    "validation_start": VALIDATION_START,
                    "test_start": TEST_START, "split": "chronological_and_order_isolated",
                    "feature_names": ",".join(FEATURES),
                    "target": "profit<0", "train_rows": len(parts["train"].y),
                    "validation_rows": len(parts["validation"].y),
                    **{f"model_{k}": str(v) for k, v in
                       model.named_steps["classifier"].get_params().items()},
                })
                mlflow.log_dict({"prediction_time": "order quote after price and discount",
                                 "sales_assumption": "recorded sales proxy for quoted sales",
                                 "features": FEATURES, "ship_mode_excluded": True,
                                 "selection_metric": "validation_average_precision",
                                 "threshold": "estimator default; no tuning on holdout"},
                                "methodology.json")
                start = time.perf_counter()
                model.fit(parts["train"].x, parts["train"].y)
                mlflow.log_metric("training_seconds", time.perf_counter() - start)
                log_evaluation(mlflow, model, parts["validation"], "validation")
                mlflow.log_dict(importance(model), "validation/feature_importance.json")
                example = synthetic_example()
                preds = model.predict(example)
                info = mlflow.sklearn.log_model(
                    model, name="loss_risk_model", serialization_format="cloudpickle",
                    input_example=example, signature=infer_signature(example, preds),
                    pip_requirements=[f"{pkg}=={version(pkg)}" for pkg in (
                        "mlflow", "cloudpickle", "scikit-learn", "numpy", "pandas", "scipy",
                        "joblib", "threadpoolctl")],
                    metadata={"algorithm": name, "pipeline_fingerprint": fingerprint,
                              "intended_use": "local educational evaluation"},
                )
                mlflow.set_tags({"model_uri": info.model_uri,
                                 "synthetic_predictions": json.dumps(preds.tolist()),
                                 "synthetic_probabilities": json.dumps(
                                     model.predict_proba(example)[:, 1].tolist())})
                run_id = run.info.run_id
            saved = client.get_run(run_id)
        if saved.info.status != "FINISHED":
            raise RuntimeError(f"Tracking run not finished: {name}")
        artifacts = {artifact.path for artifact in client.list_artifacts(
            saved.info.run_id, "validation")}
        if not {"validation/confusion_matrix.png", "validation/classification_report.json",
                "validation/precision_recall.png"} <= artifacts:
            raise RuntimeError(f"Run artifacts missing: {name}")
        results.append({"algorithm": name, "run_id": saved.info.run_id,
                        "model_uri": saved.data.tags["model_uri"],
                        "metrics": dict(saved.data.metrics),
                        "synthetic_predictions": json.loads(
                            saved.data.tags["synthetic_predictions"]),
                        "synthetic_probabilities": json.loads(
                            saved.data.tags["synthetic_probabilities"])})
        print(f"PASS tracked {name}: AP={saved.data.metrics['validation_average_precision']:.4f}",
              flush=True)
    return results
