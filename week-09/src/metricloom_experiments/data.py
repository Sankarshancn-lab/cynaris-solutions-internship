"""Feature allow-list, loss target and audited chronological partitions."""
from dataclasses import dataclass

import pandas as pd

from .config import CSV, TEST_START, VALIDATION_START

CATEGORICAL = ["segment", "region", "category", "sub_category"]
NUMERIC = ["sales", "quantity", "discount", "order_month", "order_weekday"]
FEATURES = CATEGORICAL + NUMERIC


@dataclass(frozen=True)
class Partition:
    x: pd.DataFrame
    y: pd.Series


def features(frame: pd.DataFrame) -> pd.DataFrame:
    """Conservative quote-time inputs; shipping mode excluded until verified."""
    result = frame[CATEGORICAL + NUMERIC[:3]].copy()
    dates = pd.to_datetime(frame["order_date"], format="%Y-%m-%d", errors="raise")
    result["order_month"] = dates.dt.month.astype(float)
    result["order_weekday"] = dates.dt.dayofweek.astype(float)
    result[NUMERIC] = result[NUMERIC].astype(float)
    if result.isna().any().any():
        raise ValueError("Missing feature values")
    return result[FEATURES]


def partitions(frame: pd.DataFrame) -> dict[str, Partition]:
    dates = pd.to_datetime(frame["order_date"], format="%Y-%m-%d", errors="raise")
    first, second = pd.Timestamp(VALIDATION_START), pd.Timestamp(TEST_START)
    masks = {"train": dates < first, "validation": (dates >= first) & (dates < second),
             "test": dates >= second}
    groups = {key: set(frame.loc[mask, "order_id"]) for key, mask in masks.items()}
    if any(groups[a] & groups[b] for a, b in
           (("train", "validation"), ("train", "test"), ("validation", "test"))):
        raise ValueError("Order leakage across partitions")
    result = {}
    for name, mask in masks.items():
        selected = frame.loc[mask]
        y = (selected["profit"] < 0).astype(int)
        if set(y.unique()) != {0, 1}:
            raise ValueError(f"Missing class in {name}")
        result[name] = Partition(features(selected), y)
    return result


def load_partitions() -> dict[str, Partition]:
    frame = pd.read_csv(CSV)
    if frame.shape != (9994, 21) or frame.isna().any().any() or frame.duplicated().any():
        raise ValueError("Dataset no longer matches M0 audit")
    result = partitions(frame)
    expected = {"train": (4970, 946), "validation": (2231, 398), "test": (2793, 527)}
    for key, (rows, losses) in expected.items():
        part = result[key]
        if (len(part.y), int(part.y.sum())) != (rows, losses):
            raise ValueError(f"Partition {key} differs from audited counts")
    return result


def synthetic_example() -> pd.DataFrame:
    """Invented product-order inputs, never a real customer transaction."""
    return pd.DataFrame([
        ["Consumer", "West", "Furniture", "Chairs", 180.0, 2.0, 0.2, 6.0, 2.0],
        ["Corporate", "East", "Technology", "Accessories", 65.0, 1.0, 0.0, 9.0, 4.0],
    ], columns=FEATURES)
