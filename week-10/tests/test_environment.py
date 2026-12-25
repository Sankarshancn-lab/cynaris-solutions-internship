"""Check the installed forecasting stack without using business data."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from prophet import Prophet
from sklearn.ensemble import IsolationForest
from statsmodels.tsa.arima.model import ARIMA


def test_model_interfaces():
    series = np.random.default_rng(42).normal(size=64)
    result = ARIMA(series, order=(1, 0, 0)).fit().forecast(4)
    assert len(result) == 4 and np.isfinite(result).all()
    flags = IsolationForest(random_state=42, n_estimators=10).fit_predict(
        series[:, None]
    )
    assert set(flags) <= {-1, 1}


def test_prophet_runtime():
    """Exercise the bundled Stan executable with a synthetic signal."""
    frame = pd.DataFrame(
        {"ds": pd.date_range("2000-01-01", periods=60), "y": np.sin(np.arange(60))}
    )
    model = Prophet(n_changepoints=3, uncertainty_samples=0).fit(frame)
    prediction = model.predict(model.make_future_dataframe(2, include_history=False))
    assert len(prediction) == 2 and np.isfinite(prediction["yhat"]).all()


def test_chart_interface():
    assert callable(st.plotly_chart)
    assert go.Figure(go.Scatter(y=[1, 2])).data[0].type == "scatter"
