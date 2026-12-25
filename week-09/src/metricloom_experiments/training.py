"""Leakage-safe sklearn training, scoring and aggregate evaluation artifacts."""
import time

import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    PrecisionRecallDisplay,
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from .config import SEED
from .data import CATEGORICAL, NUMERIC, Partition


def models() -> dict[str, Pipeline]:
    estimators = {
        "dummy": DummyClassifier(strategy="prior"),
        "logistic_regression": LogisticRegression(
            class_weight="balanced", max_iter=1000, random_state=SEED),
        "decision_tree": DecisionTreeClassifier(
            class_weight="balanced", max_depth=6, min_samples_leaf=20, random_state=SEED),
        "random_forest": RandomForestClassifier(
            n_estimators=150, max_depth=10, min_samples_leaf=10,
            class_weight="balanced", random_state=SEED, n_jobs=2),
    }
    return {
        name: Pipeline([
            ("prepare", ColumnTransformer([
                ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                 CATEGORICAL),
                ("numeric", StandardScaler(), NUMERIC),
            ])),
            ("classifier", estimator),
        ]) for name, estimator in estimators.items()
    }


def scores(model: Pipeline, part: Partition) -> tuple[dict, dict, object, object]:
    start = time.perf_counter()
    pred = model.predict(part.x)
    probabilities = model.predict_proba(part.x)[:, 1]
    metrics = {
        "average_precision": float(average_precision_score(part.y, probabilities)),
        "roc_auc": float(roc_auc_score(part.y, probabilities)),
        "accuracy": float(accuracy_score(part.y, pred)),
        "precision": float(precision_score(part.y, pred, zero_division=0)),
        "recall": float(recall_score(part.y, pred, zero_division=0)),
        "f1": float(f1_score(part.y, pred, zero_division=0)),
        "inference_seconds": time.perf_counter() - start,
    }
    report = classification_report(part.y, pred, labels=[0, 1],
                                   output_dict=True, zero_division=0)
    return metrics, report, pred, probabilities


def log_evaluation(mlflow, model: Pipeline, part: Partition, name: str) -> dict:
    metrics, report, pred, probabilities = scores(model, part)
    mlflow.log_metrics({f"{name}_{k}": v for k, v in metrics.items()})
    mlflow.log_dict(report, f"{name}/classification_report.json")
    fig, ax = plt.subplots(figsize=(5, 4))
    ConfusionMatrixDisplay(confusion_matrix(part.y, pred, labels=[0, 1]),
                           display_labels=["Non-loss", "Loss"]).plot(ax=ax, colorbar=False)
    fig.tight_layout()
    mlflow.log_figure(fig, f"{name}/confusion_matrix.png")
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 4))
    PrecisionRecallDisplay.from_predictions(part.y, probabilities, ax=ax)
    ax.axhline(part.y.mean(), color="grey", linestyle="--", label="Prevalence")
    ax.legend()
    fig.tight_layout()
    mlflow.log_figure(fig, f"{name}/precision_recall.png")
    plt.close(fig)
    return metrics


def importance(model: Pipeline) -> dict:
    classifier = model.named_steps["classifier"]
    names = model.named_steps["prepare"].get_feature_names_out()
    if hasattr(classifier, "feature_importances_"):
        values = classifier.feature_importances_
        kind = "impurity-based importance"
    elif hasattr(classifier, "coef_"):
        values = classifier.coef_[0]
        kind = "signed standardized coefficient"
    else:
        return {"method": "not applicable"}
    return {"method": kind, "values": {str(k): float(v) for k, v in zip(names, values)}}
