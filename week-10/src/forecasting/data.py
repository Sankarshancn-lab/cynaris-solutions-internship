"""Strict loaders for sales transactions and locally sourced index closes."""

from pathlib import Path

import numpy as np
import pandas as pd


def weekly_sales(path: Path) -> pd.Series:
    df = pd.read_csv(path, usecols=["row_id", "order_date", "sales"])
    if df.empty or df.isna().any().any() or df.row_id.duplicated().any():
        raise ValueError("Empty sales, missing fields or duplicate row IDs")
    dates = pd.to_datetime(df.order_date, format="%Y-%m-%d")
    amounts = pd.to_numeric(df.sales)
    if not np.isfinite(amounts).all():
        raise ValueError("Invalid sales amount")
    series = pd.Series(amounts.to_numpy(), index=dates, name="sales")
    totals = series.resample("W-SUN").sum(min_count=1)
    totals = totals[
        (totals.index - pd.Timedelta(days=6) >= dates.min())
        & (totals.index <= dates.max())
    ]
    if len(totals) < 156 or totals.isna().any():
        raise ValueError("Need 156+ complete consecutive weeks with observations")
    totals.index.name = "week_end"
    return totals


def market_history(files: list[Path]) -> pd.DataFrame:
    parts = []
    for path in files:
        raw = pd.read_csv(path, dtype=str, encoding="utf-8-sig", skipinitialspace=True)
        raw.columns = raw.columns.str.lower().str.replace("[^a-z0-9]", "", regex=True)
        raw = raw.rename(
            columns={
                "historicaldate": "date",
                "closingindexvalue": "close",
                "closeprice": "close",
                "indexdate": "date",
            }
        )
        if not {"date", "close"} <= set(raw) or raw.columns.has_duplicates or raw.empty:
            raise ValueError(
                f"{path.name} needs Date and Close from historical index data"
            )
        for col in ("indexname", "index", "symbol"):
            if (
                col in raw
                and not raw[col]
                .str.upper()
                .str.replace(" ", "")
                .isin(["NIFTY50", "NSEI", "^NSEI"])
                .all()
            ):
                raise ValueError("Use NIFTY 50 data only")
        values = raw.date.str.strip()
        dates = pd.to_datetime(values, format="%Y-%m-%d", errors="coerce")
        for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%d-%b-%y"):
            dates = dates.fillna(pd.to_datetime(values, format=fmt, errors="coerce"))
        prices = pd.to_numeric(raw.close.str.replace(",", "", regex=False))
        if dates.isna().any() or not np.isfinite(prices).all() or (prices <= 0).any():
            raise ValueError("Invalid date or close in " + path.name)
        parts.append(pd.DataFrame({"ds": dates, "y": prices.astype(float)}))
    df = pd.concat(parts).drop_duplicates().sort_values("ds").reset_index(drop=True)
    if df.ds.duplicated().any() or len(df) < 120 or df.y.nunique() < 2:
        raise ValueError("Need 120+ varying closes without conflicting dates")
    if df.ds.diff().dt.days.max() > 10 or df.ds.max() > pd.Timestamp.now(
        tz="Asia/Kolkata"
    ).tz_localize(None):
        raise ValueError("Review market history for long gaps or future observations")
    return df
