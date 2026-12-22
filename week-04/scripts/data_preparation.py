"""Validated data preparation for Week 4."""

import re
from pathlib import Path

import numpy as np
import pandas as pd

SOURCE = (
    Path(__file__).resolve().parents[2]
    / "week-02-python-data-analysis"
    / "outputs"
    / "exports"
    / "clean_data.csv"
)


def load_data(path: Path = SOURCE) -> pd.DataFrame:
    """Load data and reconcile the historical business baseline."""

    if not path.exists():
        raise FileNotFoundError(path)

    frame = pd.read_csv(path)

    print("Original columns:", frame.columns.tolist())
    print("Dataset dimensions:", frame.shape)

    if frame.shape != (9994, 21):
        raise ValueError(f"Unexpected dataset shape: {frame.shape}")

    frame.columns = [
        re.sub(
            r"[^a-z0-9]+",
            "_",
            str(column).strip().lower(),
        ).strip("_")
        for column in frame.columns
    ]

    if frame.columns.duplicated().any():
        raise ValueError("Duplicate normalized column names.")

    if "sales" in frame.columns and "revenue" not in frame.columns:
        frame = frame.rename(columns={"sales": "revenue"})

    required = {
        "revenue",
        "profit",
        "quantity",
        "discount",
        "region",
        "order_id",
        "customer_id",
        "product_id",
        "order_date",
    }

    missing = required.difference(frame.columns)

    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    if frame.isna().any().any():
        raise ValueError("Missing values detected.")

    if frame.duplicated().any():
        raise ValueError("Duplicate rows detected.")

    for column in ["revenue", "profit", "quantity", "discount"]:
        frame[column] = pd.to_numeric(
            frame[column],
            errors="raise",
        )

        if not np.isfinite(frame[column]).all():
            raise ValueError(f"Non-finite values in {column}")

    if not frame["discount"].between(0, 1).all():
        raise ValueError("Discount must be expressed as a fraction.")

    if (frame["revenue"] <= 0).any():
        raise ValueError("Nonpositive revenue detected.")

    if (frame["quantity"] <= 0).any():
        raise ValueError("Nonpositive quantity detected.")

    frame["order_date"] = pd.to_datetime(
        frame["order_date"],
        errors="raise",
    )

    months = frame["order_date"].dt.to_period("M")

    calculated = {
        "Revenue": frame["revenue"].sum(),
        "Profit": frame["profit"].sum(),
        "Orders": frame["order_id"].nunique(),
        "Customers": frame["customer_id"].nunique(),
        "Products": frame["product_id"].nunique(),
        "Quantity": frame["quantity"].sum(),
        "Monthly periods": months.nunique(),
        "Regions": frame["region"].nunique(),
    }

    expected = {
        "Revenue": 2297200.86,
        "Profit": 286397.02,
        "Orders": 5009,
        "Customers": 793,
        "Products": 1862,
        "Quantity": 37873,
        "Monthly periods": 48,
        "Regions": 4,
    }

    for metric, benchmark in expected.items():
        tolerance = 0.01 if metric in {"Revenue", "Profit"} else 0

        if not np.isclose(
            calculated[metric],
            benchmark,
            atol=tolerance,
            rtol=0,
        ):
            raise ValueError(
                f"Reconciliation failed for {metric}: "
                f"{calculated[metric]} != {benchmark}"
            )

        print(f"[PASS] {metric}: {calculated[metric]:,.2f}")

    if months.min() != pd.Period("2014-01"):
        raise ValueError("Unexpected start month.")

    if months.max() != pd.Period("2017-12"):
        raise ValueError("Unexpected end month.")

    print("[PASS] Historical dataset reconciliation")

    return frame
