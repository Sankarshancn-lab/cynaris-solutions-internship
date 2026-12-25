"""Weekly revenue forecasts with a one-week reporting gap."""

from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import acf, adfuller, pacf

from .evaluation import compare, score, splits

ORDERS = {"ARIMA(1,0,0)": (1, 0, 0), "ARIMA(0,1,1)": (0, 1, 1)}
MODELS = ("Last value", "Seasonal 52", *ORDERS)


def predict(y: pd.Series, model: str, steps: int):
    if model == "Last value":
        return np.repeat(y.iloc[-1], steps), None
    if model == "Seasonal 52":
        return np.resize(y.iloc[-52:].to_numpy(), steps), None
    fit = ARIMA(y, order=ORDERS[model]).fit()
    if not fit.mle_retvals["converged"]:
        raise RuntimeError(f"{model} did not converge at {y.index[-1]}")
    return np.asarray(fit.forecast(steps)), fit


def diagnostics(full: pd.Series, end: int, out: Path) -> dict:
    y = full.iloc[:end]
    result = STL(y, period=52, robust=True).fit()
    pd.DataFrame(
        dict(
            actual=full,
            mean13=full.rolling(13).mean(),
            std13=full.rolling(13).std(),
            trend=result.trend,
            seasonal=result.seasonal,
            residual=result.resid,
        )
    ).to_csv(out / "history.csv")
    pd.DataFrame(
        dict(lag=range(53), acf=acf(y, nlags=52), pacf=pacf(y, nlags=52, method="ywm"))
    ).to_csv(out / "correlations.csv", index=False)
    return {
        "training_end": str(y.index[-1].date()),
        "adf_level_p": float(adfuller(y)[1]),
        "adf_difference_p": float(adfuller(y.diff().dropna())[1]),
    }


def forecast_sales(y: pd.Series, out: Path, horizon: int = 4) -> dict:
    if (
        not 1 <= horizon <= 8
        or len(y) < 156
        or not y.index.equals(pd.date_range(y.index[0], periods=len(y), freq="W-SUN"))
    ):
        raise ValueError("Expected a regular weekly series and horizon 1-8")
    windows = list(splits(len(y), horizon, 1))
    report = diagnostics(y, windows[0][1], out)
    records = []
    for phase, end, target in windows:
        train, actual = y.iloc[:end], y.iloc[target]
        if phase == "test":
            ranking = compare(pd.concat(records))
            winner = ranking.iloc[0].model
            report["selected"] = winner
        for model in MODELS:
            pred, fit = predict(train, model, horizon + 1)
            frame = pd.DataFrame(
                dict(
                    phase=phase,
                    origin=train.index[-1],
                    date=actual.index,
                    actual=actual.values,
                    model=model,
                    prediction=pred[1:],
                )
            )
            if fit is not None:
                limits = np.asarray(fit.get_forecast(horizon + 1).conf_int(alpha=0.1))[
                    1:
                ]
                frame["lower90"], frame["upper90"] = limits.T
            records.append(frame)
    backtest = pd.concat(records, ignore_index=True)
    backtest.to_csv(out / "backtest.csv", index=False)
    compare(backtest).to_csv(out / "scores.csv", index=False)
    dates = pd.date_range(y.index[-1], periods=horizon + 2, freq="W-SUN")[2:]
    futures = []
    for model in MODELS:
        pred, fit = predict(y, model, horizon + 1)
        frame = pd.DataFrame(
            dict(date=dates, model=model, prediction=pred[1:], selected=model == winner)
        )
        if fit is not None:
            bounds = np.asarray(fit.get_forecast(horizon + 1).conf_int(alpha=0.1))[1:]
            frame["lower90"], frame["upper90"] = bounds.T
            report[model + "_ljung_box_p"] = float(
                acorr_ljungbox(
                    fit.resid.iloc[1:], lags=[12], model_df=1, return_df=True
                ).iloc[0, 1]
            )
        else:
            valid = backtest[
                (backtest.phase == "validation") & (backtest.model == model)
            ]
            radius = np.quantile(
                abs(valid.actual - valid.prediction), 0.9, method="higher"
            )
            frame["lower90"] = pred[1:] - radius
            frame["upper90"] = pred[1:] + radius
        if (
            not np.isfinite(frame[["prediction", "lower90", "upper90"]]).all().all()
            or (frame.lower90 > frame.upper90).any()
        ):
            raise ValueError("Invalid sales forecast")
        futures.append(frame)
    pd.concat(futures).to_csv(out / "future.csv", index=False)
    held = backtest[(backtest.phase == "test") & (backtest.model == winner)]
    report.update(
        weeks=len(y),
        origin=str(y.index[-1].date()),
        first_week_end=str(dates[0].date()),
        test=score(held.actual, held.prediction),
    )
    return report
