"""Plotly views shared between sales and index forecasts."""

import pandas as pd
import plotly.graph_objects as go

NAVY = "#193959"
TEAL = "#00877E"
GOLD = "#C37916"
RED = "#CD4150"


def line(frame: pd.DataFrame, x: str, y: str, label: str, color: str, markers=False):
    return go.Scatter(
        x=frame[x],
        y=frame[y],
        name=label,
        mode="lines+markers" if markers else "lines",
        line=dict(color=color, width=2.3),
        hovertemplate="%{y:,.2f}<extra>" + label + "</extra>",
    )


def layout(fig: go.Figure, unit: str, height=380):
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(t=12, b=12, l=8, r=12),
        hovermode="x unified",
        legend=dict(orientation="h", y=-0.16),
        font=dict(color=NAVY),
        yaxis=dict(title=unit, gridcolor="#E6EDF2", tickformat=",.0f"),
    )
    return fig


def projected(history, test, future, unit):
    fig = go.Figure()
    fig.add_trace(line(history, "date", "actual", "Observed", NAVY))
    fig.add_trace(line(test, "date", "prediction", "Holdout", GOLD, True))
    fig.add_scatter(
        x=future.date,
        y=future.lower90,
        mode="lines",
        line_width=0,
        showlegend=False,
        hoverinfo="skip",
    )
    fig.add_scatter(
        x=future.date,
        y=future.upper90,
        mode="lines",
        line_width=0,
        fill="tonexty",
        fillcolor="rgba(0,135,126,.15)",
        name="90% nominal band",
        hoverinfo="skip",
    )
    fig.add_trace(line(future, "date", "prediction", "Forecast", TEAL, True))
    return layout(fig, unit)


def monitored(frame, visible):
    fig = go.Figure(
        [
            line(frame, "week_end", "actual", "Sales", NAVY),
            line(frame, "week_end", "expected", "Expected", TEAL),
        ]
    )
    for level, color in (("High", RED), ("Review", GOLD)):
        rows = visible[visible.severity == level]
        if not rows.empty:
            fig.add_scatter(
                x=rows.week_end,
                y=rows.actual,
                mode="markers",
                marker=dict(size=10, color=color),
                name=level,
                text=rows.method,
            )
    return layout(fig, "USD")
