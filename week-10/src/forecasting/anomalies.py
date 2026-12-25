"""Monitor annual changes using a fixed reference and trailing robust scores."""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def detect(y: pd.Series) -> pd.DataFrame:
    if len(y) < 156 or not np.isfinite(y).all():
        raise ValueError("Need at least 156 valid observations")
    delta = y - y.shift(52)
    past = delta.shift(1).rolling(26)
    center = past.median()
    mad = past.apply(lambda x: np.median(abs(x - np.median(x))), raw=True)
    scale = (1.4826 * mad).clip(lower=0.01)
    expected = y.shift(52) + center
    z = (y - expected) / scale
    features = pd.DataFrame(
        {"annual_change": delta, "weekly_change": y.diff(), "robust_z": z}
    ).dropna()
    reference = features.iloc[:52]
    current = features.iloc[52:]
    forest = IsolationForest(
        n_estimators=200, random_state=42, contamination="auto"
    ).fit(reference)
    result = pd.DataFrame({"actual": y, "expected": expected, "robust_z": z}).loc[
        current.index
    ]
    result["isolation_score"] = -forest.decision_function(current)
    statistical = result.robust_z.abs() > 3.5
    isolated = result.isolation_score > 0
    result["method"] = np.select(
        [statistical & isolated, statistical, isolated],
        ["Both", "Robust Z", "Isolation Forest"],
        default="None",
    )
    result["severity"] = np.select(
        [statistical & isolated, statistical | isolated],
        ["High", "Review"],
        default="Normal",
    )
    return result
