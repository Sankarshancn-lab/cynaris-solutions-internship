"""Standalone offline Plotly evidence for the analytical pipeline."""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go


def render(folder: Path, market: bool = False) -> None:
    history = pd.read_csv(folder / "history.csv")
    actual = pd.read_csv(folder / "backtest.csv")
    future = pd.read_csv(folder / "future.csv")
    model = "Prophet" if market else future.loc[future.selected, "model"].iloc[0]
    test = actual[(actual.phase == "test") & (actual.model == model)]
    if market:
        future = future.rename(
            columns={
                "ds": "date",
                "yhat": "prediction",
                "yhat_lower": "lower90",
                "yhat_upper": "upper90",
            }
        )
    else:
        future = future[future.model == model]
    chart = go.Figure()
    chart.add_scatter(
        x=history.ds if market else history.week_end,
        y=history.y if market else history.actual,
        name="Observed",
        line_color="#173455",
    )
    chart.add_scatter(
        x=test.date, y=test.prediction, name="Holdout", line_color="#e89128"
    )
    chart.add_scatter(
        x=future.date, y=future.lower90, mode="lines", line_width=0, showlegend=False
    )
    chart.add_scatter(
        x=future.date,
        y=future.upper90,
        mode="lines",
        line_width=0,
        fill="tonexty",
        fillcolor="rgba(0,145,137,.18)",
        name="90% nominal band",
    )
    chart.add_scatter(
        x=future.date, y=future.prediction, name=model, line_color="#00847c"
    )
    if not market:
        alerts = pd.read_csv(folder / "anomalies.csv")
        alerts = alerts[alerts.severity != "Normal"]
        chart.add_scatter(
            x=alerts.week_end,
            y=alerts.actual,
            mode="markers",
            marker_color="#cd4556",
            name="Investigate",
            text=alerts.method,
        )
    title = (
        "NIFTY 50 · educational scenarios (index points)"
        if market
        else "Weekly revenue · USD"
    )
    chart.update_layout(
        template="plotly_white",
        title="MetricLoom BI | " + title,
        hovermode="x unified",
        xaxis_rangeslider_visible=True,
    )
    chart.write_html(folder / "review.html", include_plotlyjs=True, auto_open=False)
