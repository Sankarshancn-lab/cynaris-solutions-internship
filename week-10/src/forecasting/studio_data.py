"""Read the local forecast contract without fitting models in UI callbacks."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / ".runtime/analysis"


def read_table(
    folder: Path, name: str, date: str, numeric: tuple[str, ...]
) -> pd.DataFrame:
    frame = pd.read_csv(folder / f"{name}.csv", keep_default_na=False, na_values=[""])
    frame[date] = pd.to_datetime(frame[date], errors="raise")
    if (
        frame.empty
        or frame[date].isna().any()
        or not np.isfinite(frame[list(numeric)].astype(float)).all().all()
    ):
        raise ValueError(f"Missing or invalid values in {name}.csv")
    return frame.sort_values(date)


def load_sales(base: Path = OUTPUT) -> dict:
    folder = base / "sales"
    meta = json.loads((folder / "summary.json").read_text(encoding="utf-8"))["sales"]
    hist = read_table(folder, "history", "week_end", ("actual",))
    future = read_table(folder, "future", "date", ("prediction", "lower90", "upper90"))
    trials = read_table(folder, "backtest", "date", ("actual", "prediction"))
    alerts = read_table(
        folder,
        "anomalies",
        "week_end",
        ("actual", "expected", "robust_z", "isolation_score"),
    )
    scores = pd.read_csv(folder / "scores.csv")
    if (
        hist.week_end.duplicated().any()
        or len(hist) != meta["weeks"]
        or hist.week_end.max() != pd.Timestamp(meta["origin"])
    ):
        raise ValueError("History and forecast origin disagree")
    models = set(future.model)
    if (
        models != set(trials.model)
        or meta["selected"] not in models
        or (future.lower90 > future.upper90).any()
    ):
        raise ValueError("Inconsistent forecast models or intervals")
    for _, part in future.groupby("model"):
        expected = pd.date_range(
            hist.week_end.max() + pd.Timedelta(days=14), periods=4, freq="W-SUN"
        )
        if not pd.DatetimeIndex(part.date).equals(expected):
            raise ValueError("Expected four weeks after the reporting gap")
    return dict(
        meta=meta,
        history=hist,
        future=future,
        trials=trials,
        alerts=alerts,
        scores=scores,
    )


def market_status(base: Path = OUTPUT):
    state = json.loads((base / "summary.json").read_text(encoding="utf-8"))
    return state.get("market", "Analysis is still running.")


def filter_alerts(frame: pd.DataFrame, priority: str) -> pd.DataFrame:
    if priority == "All monitored":
        return frame
    if priority == "All flagged":
        return frame[frame.severity != "Normal"]
    return frame[frame.severity == priority]


def forecast_slice(data: dict, model: str, count: int) -> pd.DataFrame:
    rows = data["future"]
    result = rows.loc[rows.model == model].head(count).copy()
    if count < 1 or len(result) != count:
        raise ValueError("Invalid model or horizon")
    return result
