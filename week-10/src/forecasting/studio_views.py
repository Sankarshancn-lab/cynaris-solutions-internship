"""Presentation components for the locally computed evidence."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .studio_charts import GOLD, NAVY, TEAL, layout, line, monitored, projected
from .studio_data import (
    OUTPUT,
    filter_alerts,
    forecast_slice,
    market_status,
    read_table,
)


def display_table(frame):
    """Keep export precision and column names separate from display formatting."""
    formatted = frame.copy()
    for field in ("date", "week_end"):
        if field in formatted:
            formatted[field] = pd.to_datetime(formatted[field]).dt.date
    return formatted.rename(
        columns={
            "date": "Date",
            "week_end": "Week ending",
            "phase": "Period",
            "model": "Model",
            "mae": "MAE",
            "rmse": "RMSE",
            "bias": "Bias",
            "wape_pct": "WAPE (%)",
            "actual": "Sales ($)",
            "expected": "Expected ($)",
            "robust_z": "Robust z-score",
            "isolation_score": "Isolation score",
            "method": "Method",
            "severity": "Priority",
            "prediction": "Forecast (points)",
            "lower90": "Lower 90%",
            "upper90": "Upper 90%",
        }
    )


def cards(items):
    for column, (label, value) in zip(st.columns(len(items)), items):
        column.metric(label, value, border=True)


def chart(fig):
    st.plotly_chart(
        fig, use_container_width=True, theme=None, config={"displaylogo": False}
    )


def export(frame, label):
    st.download_button(
        "Download " + label.replace("_", " ") + " CSV",
        frame.to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8-sig"),
        label + ".csv",
        "text/csv",
    )


def sales(data):
    selected = data["meta"]["selected"]
    models = [selected] + sorted(set(data["future"].model) - {selected})
    left, middle, right = st.columns([2, 1, 1])
    model = left.selectbox("Forecast model", models)
    count = middle.selectbox("Weeks shown", [4, 3, 2, 1])
    lookback = right.selectbox("History in weeks", [26, 52, 104, 207])
    future = forecast_slice(data, model, count)
    hist = data["history"].tail(lookback).rename(columns={"week_end": "date"})
    trials = data["trials"]
    test = trials[(trials.phase == "test") & (trials.model == model)]
    errors = test.prediction - test.actual
    total = future.prediction.sum()
    cards(
        [
            (f"{count}-week forecast", f"${total:,.0f}"),
            ("Mean per week", f"${total / count:,.0f}"),
            ("4-week test MAE", f"${errors.abs().mean():,.0f}"),
            (
                "4-week test bias",
                f"{errors.mean():+,.0f}".replace("+", "+$").replace("-", "-$"),
            ),
        ]
    )
    st.subheader("Weekly revenue")
    st.caption(
        f"Validation winner · {selected}   /   Last complete week · {data['meta']['origin']}   /   Dec 25–31 excluded as incomplete"
    )
    chart(projected(hist, test, future, "USD"))
    st.caption(
        "Choose how many January 2018 weeks to display. The test metrics always cover four December 2017 weeks."
    )
    if (
        count > 1
        and future.prediction.round(2).nunique() == 1
        and model == "ARIMA(0,1,1)"
    ):
        st.caption(
            "This model has no drift. Its weekly estimate stays flat while its uncertainty grows."
        )
    st.dataframe(
        future[["date", "prediction", "lower90", "upper90"]].round(2),
        hide_index=True,
        use_container_width=True,
        column_config={
            "date": st.column_config.DateColumn("Week ending"),
            "prediction": "Forecast ($)",
            "lower90": "Lower ($)",
            "upper90": "Upper ($)",
        },
    )
    st.caption(
        "ARIMA bands use model assumptions. Benchmark bands use 16 validation errors. Coverage is uncertain."
    )
    export(future, "sales_forecast")


def comparison(data):
    scores = data["scores"]
    phase = st.radio("Evaluation period", ["validation", "test"], horizontal=True)
    ranking = scores[scores.phase == phase].sort_values("mae")
    st.caption(
        "The lowest validation MAE determines selection. The test covers only four weeks and never changes the winner."
    )
    fig = go.Figure(
        go.Bar(
            x=ranking.mae,
            y=ranking.model,
            orientation="h",
            marker_color=[
                TEAL if m == data["meta"]["selected"] else NAVY for m in ranking.model
            ],
            text=ranking.mae.round(0),
            textposition="auto",
        )
    )
    fig.update_layout(
        template="plotly_white",
        height=265,
        margin=dict(t=10, b=10),
        xaxis_title="Mean absolute error · USD",
        yaxis_autorange="reversed",
    )
    chart(fig)
    st.dataframe(
        display_table(ranking.round(2)), hide_index=True, use_container_width=True
    )
    st.caption(
        "Positive bias means overforecasting. WAPE is total absolute error divided by total absolute sales."
    )
    trials = data["trials"]
    rows = trials[
        (trials.model == data["meta"]["selected"]) & (trials.phase == phase)
    ].copy()
    rows["error"] = rows.prediction - rows.actual
    st.subheader("Errors for " + data["meta"]["selected"])
    chart(
        layout(
            go.Figure(
                go.Bar(
                    x=rows.date,
                    y=rows.error,
                    marker_color=[GOLD if x > 0 else TEAL for x in rows.error],
                )
            ),
            "USD",
            255,
        )
    )
    export(ranking, "model_scores")
    export(trials[trials.phase == phase], "backtest")


def patterns(data):
    history = data["history"]
    meta = data["meta"]
    st.caption(
        "STL decomposition and unit-root tests use only the initial training window through "
        + meta["training_end"]
        + "."
    )
    component = st.selectbox(
        "Historical view",
        [
            "Sales and rolling mean",
            "Trend",
            "Seasonal",
            "Residual",
            "Rolling deviation",
        ],
    )
    if component.startswith("Sales"):
        fig = go.Figure(
            [
                line(history, "week_end", "actual", "Sales", NAVY),
                line(history, "week_end", "mean13", "13-week mean", TEAL),
            ]
        )
    else:
        key = "std13" if component == "Rolling deviation" else component.lower()
        fig = go.Figure(
            [line(history.dropna(subset=[key]), "week_end", key, component, TEAL)]
        )
    chart(layout(fig, "USD", 295))
    st.subheader("Sales by week-ending month")
    st.caption(
        "Totals grouped by the month of each Sunday week end. Boundary months may be partial."
    )
    pivot = (
        history.groupby(
            [
                history.week_end.dt.year.rename("year"),
                history.week_end.dt.month.rename("month"),
            ]
        )
        .actual.sum()
        .unstack()
    )
    heat = go.Figure(
        go.Heatmap(
            z=pivot.values,
            x=list("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()),
            y=pivot.index.astype(str),
            colorscale=[[0, "#edf6f5"], [1, TEAL]],
            hovertemplate="%{x} %{y} · $%{z:,.0f}<extra></extra>",
        )
    )
    heat.update_layout(
        height=280,
        margin=dict(t=10, b=55),
        xaxis=dict(type="category", showticklabels=True, dtick=1, automargin=True),
        yaxis_type="category",
    )
    chart(heat)
    with st.expander("Statistical diagnostics"):
        st.write({k: v for k, v in meta.items() if k.endswith("_p")})
        st.caption(
            "ADF tests the unit-root null. Ljung–Box tests residual autocorrelation through lag 12 on refitted ARIMA models."
        )
        st.dataframe(pd.read_csv(OUTPUT / "sales/correlations.csv"), hide_index=True)
    export(history, "weekly_history")


def anomalies(data):
    rows = data["alerts"]
    cards(
        [
            ("Monitored weeks", len(rows)),
            ("Flagged weeks", int((rows.severity != "Normal").sum())),
            ("Both methods", int((rows.severity == "High").sum())),
        ]
    )
    priority = st.radio(
        "Show", ["All flagged", "High", "Review", "All monitored"], horizontal=True
    )
    visible = filter_alerts(rows, priority)
    chart(monitored(rows, visible))
    st.caption(
        "High means both methods flagged the week. Review means one method did. Check promotions, discounting and order mix before attributing a cause."
    )
    if visible.empty:
        st.info("No matching weeks.")
        return
    st.dataframe(
        display_table(visible.sort_values("week_end", ascending=False).round(3)),
        hide_index=True,
        use_container_width=True,
    )
    export(visible, "monitoring")


def market():
    meta = market_status()
    st.caption(
        "Educational analysis in index points. Verify future dates against the exchange calendar."
    )
    if not isinstance(meta, dict):
        st.info(str(meta))
        st.link_button(
            "Open NIFTY historical data",
            "https://www.niftyindices.com/reports/historical-data",
        )
        st.write(
            "Save NIFTY 50 historical CSV files with Date and Close in the folder below. Use at least 120 sessions. Run the market-only command in CMD, then refresh."
        )
        st.code(str(OUTPUT.parent / "market"))
        st.code(
            r'.venv\Scripts\python.exe "%USERPROFILE%\week10-installers\week10_m1_m3_v2.py" --market-only'
        )
        return
    folder = OUTPUT / "market"
    history = read_table(folder, "history", "ds", ("y",)).rename(
        columns={"ds": "date", "y": "actual"}
    )
    trials = read_table(folder, "backtest", "date", ("actual", "prediction"))
    test = trials[(trials.phase == "test") & (trials.model == "Prophet")]
    future = read_table(
        folder, "future", "ds", ("yhat", "yhat_lower", "yhat_upper")
    ).rename(
        columns={
            "ds": "date",
            "yhat": "prediction",
            "yhat_lower": "lower90",
            "yhat_upper": "upper90",
        }
    )
    cards(
        [
            ("Sessions", f"{len(history):,}"),
            ("Last close", f"{history.actual.iloc[-1]:,.2f}"),
            ("Validation leader", meta["validation_leader"]),
        ]
    )
    st.caption(meta["calendar"] + " · Prophet scenario")
    window = st.selectbox("Recent sessions", [60, 100, 250, len(history)])
    chart(projected(history.tail(window), test, future, "Index points"))
    scores = pd.read_csv(folder / "scores.csv")
    errors = scores.loc[scores.phase == "test"].set_index("model").mae
    st.info(
        f"Ten-session test MAE in index points · Last close {errors['Last close']:,.2f} · Prophet {errors['Prophet']:,.2f}. The chart shows the required Prophet scenario."
    )
    st.dataframe(display_table(scores.round(3)), hide_index=True)
    st.dataframe(
        display_table(future.drop(columns="trend", errors="ignore").round(2)),
        hide_index=True,
    )
    export(future, "nifty_forecast")
