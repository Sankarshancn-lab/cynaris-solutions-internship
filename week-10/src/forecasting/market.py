"""Prophet on observed NIFTY sessions, with a last-close benchmark."""

from pathlib import Path

import holidays
import numpy as np
import pandas as pd
from prophet import Prophet

from .evaluation import compare, splits


def sessions(last: pd.Timestamp, count: int) -> tuple[pd.DatetimeIndex, str]:
    days = pd.bdate_range(last + pd.Timedelta(days=1), periods=count + 20)
    try:
        closed = holidays.financial_holidays("XNSE", years=sorted(set(days.year)))
        if all(any(d.year == year for d in closed) for year in set(days.year)):
            return days[[d.date() not in closed for d in days]][
                :count
            ], "Estimated NSE sessions, excluding listed holidays"
    except (AttributeError, KeyError, NotImplementedError, ValueError):
        pass
    return days[:count], "Weekday scenarios only. Exchange holidays unverified"


def predict(history: pd.DataFrame, dates) -> pd.DataFrame:
    np.random.seed(42)
    model = Prophet(
        yearly_seasonality=False,
        weekly_seasonality=False,
        daily_seasonality=False,
        n_changepoints=8,
        changepoint_prior_scale=0.02,
        interval_width=0.9,
        uncertainty_samples=500,
    )
    model.fit(history, seed=42)
    forecast = model.predict(pd.DataFrame({"ds": list(dates)}))
    if (
        not np.isfinite(forecast[["yhat", "yhat_lower", "yhat_upper"]]).all().all()
        or (forecast.yhat_lower > forecast.yhat_upper).any()
    ):
        raise ValueError("Invalid Prophet prediction")
    return forecast[["ds", "trend", "yhat", "yhat_lower", "yhat_upper"]]


def forecast_market(df: pd.DataFrame, out: Path) -> dict:
    rows = []
    for phase, end, target in splits(len(df), 10, 0, folds=2):
        history = df.iloc[:end]
        actual = df.iloc[target]
        fc = predict(history, actual.ds)
        fc = fc.rename(
            columns={
                "ds": "date",
                "yhat": "prediction",
                "yhat_lower": "lower90",
                "yhat_upper": "upper90",
            }
        )
        fc = fc.assign(
            phase=phase,
            origin=history.ds.iloc[-1],
            actual=actual.y.values,
            model="Prophet",
        )
        baseline = fc.drop(columns=["lower90", "upper90", "trend"]).assign(
            model="Last close", prediction=history.y.iloc[-1]
        )
        rows.extend([fc, baseline])
    results = pd.concat(rows, ignore_index=True)
    results.to_csv(out / "backtest.csv", index=False)
    scores = compare(results)
    scores.to_csv(out / "scores.csv", index=False)
    dates, calendar = sessions(df.ds.iloc[-1], 10)
    future = predict(df, dates)
    future.to_csv(out / "future.csv", index=False)
    df.to_csv(out / "history.csv", index=False)
    return dict(
        rows=len(df),
        start=str(df.ds.min().date()),
        end=str(df.ds.max().date()),
        calendar=calendar,
        validation_leader=scores[scores.phase == "validation"].iloc[0].model,
        test=scores[scores.phase == "test"].to_dict("records"),
    )
