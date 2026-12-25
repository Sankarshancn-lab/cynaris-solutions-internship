"""Common scoring and time splits."""

import numpy as np
import pandas as pd


def score(actual, prediction) -> dict:
    y, p = np.asarray(actual, float), np.asarray(prediction, float)
    if not y.size or y.shape != p.shape or not np.isfinite([y, p]).all():
        raise ValueError("Invalid forecast pair")
    e = p - y
    scale = np.abs(y).sum()
    return {
        "mae": float(np.abs(e).mean()),
        "rmse": float(np.sqrt(np.mean(e**2))),
        "bias": float(e.mean()),
        "wape_pct": float(100 * np.abs(e).sum() / scale) if scale else None,
    }


def splits(n: int, horizon: int, gap: int, folds: int = 4):
    """Yield expanding training windows, then a reserved final window."""
    first = n - (folds + 1) * (horizon + gap)
    if first < 1 or horizon < 1 or gap < 0:
        raise ValueError("Insufficient data or invalid horizon")
    for k in range(folds + 1):
        end = first + k * (horizon + gap)
        yield (
            ("test" if k == folds else "validation"),
            end,
            slice(end + gap, end + gap + horizon),
        )


def compare(records: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (phase, model), g in records.groupby(["phase", "model"]):
        rows.append(dict(phase=phase, model=model, **score(g.actual, g.prediction)))
    return pd.DataFrame(rows).sort_values(["phase", "mae", "model"])
