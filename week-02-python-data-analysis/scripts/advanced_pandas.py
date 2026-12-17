"""Advanced Pandas analytics and seasonal revenue decomposition."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from advanced_visualizations import load_data
from initial_visualizations import configure_style, revenue_formatter
from matplotlib.ticker import FuncFormatter
from statsmodels.tsa.seasonal import seasonal_decompose

WEEK = Path(__file__).resolve().parents[1]
SOURCE = WEEK.parent / "data/processed/superstore_cleaned.csv"
EXPORTS = WEEK / "outputs/exports"
FIGURES = WEEK / "outputs/figures/day_02"
REPORTS = WEEK / "reports"

NAVY = "#17324D"
BLUE = "#2563EB"
TEAL = "#176B70"
AMBER = "#D97706"
SLATE = "#456078"
GRID = "#E2E8F0"

MONTH_NAMES = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def prepare_directories() -> None:
    """Create required output directories."""
    for directory in (EXPORTS, FIGURES, REPORTS):
        directory.mkdir(parents=True, exist_ok=True)


def revenue_pivot(frame: pd.DataFrame) -> pd.DataFrame:
    """Build a region-category revenue pivot with total margins."""
    if frame.empty:
        raise ValueError("Dataset must not be empty")

    pivot = pd.pivot_table(
        frame,
        index="region",
        columns="category",
        values="sales",
        aggfunc="sum",
        fill_value=0,
        margins=True,
        margins_name="Total",
    )

    total = float(frame["sales"].sum())

    if not np.isclose(
        pivot.loc["Total", "Total"],
        total,
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Pivot revenue reconciliation failed")

    return pivot


def daily_revenue(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate daily revenue and a trailing seven-day moving average."""
    if frame.empty:
        raise ValueError("Dataset must not be empty")

    ordered = frame.sort_values("order_date")

    daily = (
        ordered.set_index("order_date")["sales"]
        .resample("D")
        .sum()
        .rename("daily_revenue")
        .to_frame()
    )

    daily["rolling_7_day_revenue"] = (
        daily["daily_revenue"].rolling(window=7, min_periods=7).mean()
    )

    daily.index.name = "order_date"

    if not np.isclose(
        daily["daily_revenue"].sum(),
        frame["sales"].sum(),
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Daily revenue reconciliation failed")

    return daily


def monthly_revenue(daily: pd.DataFrame) -> pd.Series:
    """Aggregate daily observations into calendar-month revenue."""
    monthly = (
        daily["daily_revenue"]
        .resample("MS")
        .sum()
        .asfreq("MS")
        .rename("monthly_revenue")
    )

    if monthly.isna().any():
        raise ValueError("Unexpected missing monthly observations")

    if not np.isclose(
        monthly.sum(),
        daily["daily_revenue"].sum(),
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Monthly revenue reconciliation failed")

    return monthly


def decompose_revenue(
    monthly: pd.Series,
    period: int = 12,
) -> pd.DataFrame:
    """Apply additive seasonal decomposition to regular monthly data."""
    if period < 2:
        raise ValueError("Seasonal period must be at least two")

    if len(monthly) < 2 * period:
        raise ValueError("Seasonal decomposition requires at least two complete cycles")

    if not isinstance(monthly.index, pd.DatetimeIndex):
        raise ValueError("Monthly revenue requires a DatetimeIndex")

    expected_index = pd.date_range(
        monthly.index.min(),
        monthly.index.max(),
        freq="MS",
    )

    if not monthly.index.equals(expected_index):
        raise ValueError("Monthly observations must be regular and chronological")

    if not np.isfinite(monthly.to_numpy()).all():
        raise ValueError("Monthly revenue must contain finite values")

    result = seasonal_decompose(
        monthly,
        model="additive",
        period=period,
        extrapolate_trend=0,
    )

    components = pd.DataFrame(
        {
            "observed": result.observed,
            "trend": result.trend,
            "seasonal": result.seasonal,
            "residual": result.resid,
        }
    )

    reconstructed = (
        components["trend"] + components["seasonal"] + components["residual"]
    )

    valid = reconstructed.notna()

    if not valid.any():
        raise ValueError("No valid reconstructed observations")

    if not np.allclose(
        reconstructed.loc[valid],
        components.loc[valid, "observed"],
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Seasonal reconstruction failed")

    components.index.name = "order_month"

    return components


def seasonal_profile(components: pd.DataFrame) -> pd.Series:
    """Calculate the average seasonal contribution for each month."""
    profile = (
        components["seasonal"]
        .groupby(components.index.month)
        .mean()
        .reindex(range(1, 13))
    )

    profile.index.name = "calendar_month"
    profile.name = "seasonal_contribution"

    return profile


def save_figure(fig: plt.Figure, filename: str) -> None:
    """Save a publication-quality visualization."""
    fig.savefig(
        FIGURES / filename,
        dpi=220,
        bbox_inches="tight",
        pad_inches=0.25,
        facecolor="white",
    )

    plt.close(fig)


def plot_daily_revenue(daily: pd.DataFrame) -> None:
    """Plot daily revenue and its trailing seven-day average."""
    fig, ax = plt.subplots(
        figsize=(15, 6),
        layout="constrained",
    )

    ax.plot(
        daily.index,
        daily["daily_revenue"],
        color=SLATE,
        alpha=0.25,
        linewidth=0.8,
        label="Daily revenue",
    )

    ax.plot(
        daily.index,
        daily["rolling_7_day_revenue"],
        color=BLUE,
        linewidth=1.8,
        label="7-day rolling average",
    )

    ax.set_title(
        "Daily Revenue and Seven-Day Moving Average",
        pad=18,
    )

    ax.set_xlabel("Order date")
    ax.set_ylabel("Revenue (dataset units)")
    ax.yaxis.set_major_formatter(FuncFormatter(revenue_formatter))
    ax.grid(axis="y", color=GRID)
    ax.legend(frameon=False, loc="upper left")

    save_figure(fig, "08_daily_rolling_revenue.png")


def plot_decomposition(components: pd.DataFrame) -> None:
    """Plot observed, trend, seasonal and residual components."""
    fig, axes = plt.subplots(
        4,
        1,
        figsize=(14, 11),
        sharex=True,
        layout="constrained",
    )

    specifications = (
        ("observed", "Observed Revenue", BLUE),
        ("trend", "Estimated Trend", TEAL),
        ("seasonal", "Seasonal Component", AMBER),
        ("residual", "Residual Component", SLATE),
    )

    for ax, (column, title, color) in zip(
        axes,
        specifications,
        strict=True,
    ):
        ax.plot(
            components.index,
            components[column],
            color=color,
            linewidth=2,
        )

        ax.set_title(
            title,
            loc="left",
            fontsize=13,
            pad=10,
        )

        ax.yaxis.set_major_formatter(FuncFormatter(revenue_formatter))

        ax.grid(axis="y", color=GRID)
        ax.set_ylabel("Revenue units")

        if column in {"seasonal", "residual"}:
            ax.axhline(
                0,
                color=NAVY,
                linewidth=0.8,
                alpha=0.6,
            )

    axes[-1].set_xlabel("Order month")

    fig.suptitle(
        "Additive Seasonal Decomposition of Monthly Revenue",
        fontsize=19,
        fontweight="bold",
        color=NAVY,
    )

    save_figure(fig, "09_seasonal_decomposition.png")


def plot_seasonal_profile(profile: pd.Series) -> None:
    """Show the recurring seasonal contribution by calendar month."""
    fig, ax = plt.subplots(
        figsize=(13, 6),
        layout="constrained",
    )

    colors = [TEAL if value >= 0 else SLATE for value in profile]

    ax.bar(
        MONTH_NAMES,
        profile.values,
        color=colors,
        width=0.65,
    )

    ax.axhline(
        0,
        color=NAVY,
        linewidth=1,
    )

    ax.set_title(
        "Estimated Monthly Seasonal Revenue Pattern",
        pad=18,
    )

    ax.set_xlabel("Calendar month")
    ax.set_ylabel("Seasonal contribution (revenue units)")
    ax.yaxis.set_major_formatter(FuncFormatter(revenue_formatter))
    ax.grid(axis="y", color=GRID)

    save_figure(fig, "10_monthly_seasonal_pattern.png")


def create_report(
    frame: pd.DataFrame,
    pivot: pd.DataFrame,
    daily: pd.DataFrame,
    monthly: pd.Series,
    components: pd.DataFrame,
    profile: pd.Series,
) -> None:
    """Document both Day 2 tasks and their validated calculations."""
    total = float(frame["sales"].sum())

    peak_date = daily["daily_revenue"].idxmax()

    rolling_peak_date = daily["rolling_7_day_revenue"].idxmax()

    peak_month = monthly.idxmax()

    peak_season = int(profile.idxmax())
    low_season = int(profile.idxmin())

    report = f"""# Day 2 - Advanced Pandas and Seasonal Analysis

## 1. Objectives

- Build region-category revenue pivot tables.
- Perform daily time-series aggregation.
- Calculate trailing seven-day rolling average revenue.
- Decompose monthly revenue into four components.
- Identify recurring seasonal revenue patterns.

## 2. Dataset

- Dataset: Superstore Sales
- Records: {len(frame):,}
- Total revenue: {total:,.4f}
- First order date: {frame["order_date"].min():%Y-%m-%d}
- Last order date: {frame["order_date"].max():%Y-%m-%d}
- Daily observations: {len(daily)}
- Monthly observations: {len(monthly)}

Revenue is measured in original dataset units.

## 3. W2D2T1 - Pivot Tables and Time Series

The revenue pivot uses pandas.pivot_table() with
region as rows and category as columns.

### Revenue reconciliation

| Aggregation | Revenue |
|---|---:|
| Source dataset | {total:,.4f} |
| Pivot grand total | {pivot.loc["Total", "Total"]:,.4f} |
| Daily revenue | {daily["daily_revenue"].sum():,.4f} |
| Monthly revenue | {monthly.sum():,.4f} |

All aggregation totals reconcile successfully.

### Rolling average methodology

Transactions are aggregated into consecutive calendar days.

Days without recorded orders receive zero recorded revenue.

The rolling average uses seven consecutive daily observations.
The first six rolling values remain undefined because a full
seven-day window is not yet available.

### Business findings

- Highest recorded daily revenue: {peak_date:%Y-%m-%d}
- Daily revenue: {daily["daily_revenue"].max():,.2f}
- Highest seven-day average date: {rolling_peak_date:%Y-%m-%d}
- Seven-day average: {daily["rolling_7_day_revenue"].max():,.2f}

![Daily Revenue](../outputs/figures/day_02/08_daily_rolling_revenue.png)

## 4. W2D2T2 - Seasonal Decomposition

Monthly revenue is derived from the daily revenue series.

Classical additive decomposition is applied with a
12-month seasonal period.

Observed = Trend + Seasonal + Residual

A 12-month period represents an annual seasonal cycle.
The additive model expresses seasonal effects in absolute
revenue units and does not require strictly positive values.

This is a descriptive modeling choice, not a claim that
the additive model is superior to every alternative.

Boundary trend and residual values are intentionally
left undefined rather than fabricated or extrapolated.

### Business findings

- Highest observed month: {peak_month:%B %Y}
- Highest observed monthly revenue: {monthly.max():,.2f}
- Strongest estimated seasonal month: {MONTH_NAMES[peak_season - 1]}
- Seasonal contribution: {profile.max():,.2f}
- Weakest estimated seasonal month: {MONTH_NAMES[low_season - 1]}
- Seasonal contribution: {profile.min():,.2f}
- Missing boundary trend values: {components["trend"].isna().sum()}

The highest observed revenue month is distinguished from
the strongest recurring seasonal contribution.

![Decomposition](../outputs/figures/day_02/09_seasonal_decomposition.png)

![Seasonal Pattern](../outputs/figures/day_02/10_monthly_seasonal_pattern.png)

## 5. Validation

| Check | Result |
|---|---|
| Pivot reconciliation | PASS |
| Daily revenue reconciliation | PASS |
| Monthly revenue reconciliation | PASS |
| Regular monthly frequency | PASS |
| Minimum seasonal history | PASS |
| Additive reconstruction | PASS |

## 6. Deliverables

- revenue_pivot.csv
- daily_rolling_revenue.csv
- seasonal_components.csv
- Three high-resolution PNG visualizations
- Two executable notebooks

## 7. Limitations

Missing transaction dates represent zero recorded revenue.
This assumes the source dataset is complete within its
observed date range.

The first and last calendar months have partial observed
date coverage, which may influence seasonal estimates.

Seasonal decomposition describes historical patterns.
It is not a validated forecasting model.

## 8. Conclusion

The analysis provides reconciled revenue summaries,
smoothed daily trends and interpretable monthly
seasonal patterns.

Final approval requires automated tests, notebook execution
and visual inspection.
"""

    (REPORTS / "day02_advanced_pandas_report.md").write_text(
        report,
        encoding="utf-8",
    )


def run_pandas(source: Path = SOURCE) -> dict:
    """Execute W2D2T1 and export the Pandas deliverables."""
    prepare_directories()
    configure_style()

    frame = load_data(source)
    pivot = revenue_pivot(frame)
    daily = daily_revenue(frame)

    pivot.to_csv(EXPORTS / "revenue_pivot.csv")
    daily.to_csv(EXPORTS / "daily_rolling_revenue.csv")

    plot_daily_revenue(daily)

    return {
        "records": len(frame),
        "total_revenue": float(frame["sales"].sum()),
        "pivot_total": float(pivot.loc["Total", "Total"]),
        "daily_observations": len(daily),
        "undefined_rolling_values": int(daily["rolling_7_day_revenue"].isna().sum()),
    }


def run_seasonal(source: Path = SOURCE) -> dict:
    """Execute W2D2T2 independently and export seasonal results."""
    prepare_directories()
    configure_style()

    frame = load_data(source)

    pivot = revenue_pivot(frame)
    daily = daily_revenue(frame)
    monthly = monthly_revenue(daily)

    components = decompose_revenue(monthly)
    profile = seasonal_profile(components)

    components.to_csv(EXPORTS / "seasonal_components.csv")

    plot_decomposition(components)
    plot_seasonal_profile(profile)

    create_report(
        frame,
        pivot,
        daily,
        monthly,
        components,
        profile,
    )

    return {
        "monthly_observations": len(monthly),
        "monthly_revenue_total": float(monthly.sum()),
        "seasonal_period": 12,
        "model": "additive",
        "peak_observed_month": str(monthly.idxmax().date()),
        "peak_observed_revenue": float(monthly.max()),
        "peak_seasonal_month": MONTH_NAMES[int(profile.idxmax()) - 1],
        "peak_seasonal_contribution": float(profile.max()),
        "undefined_trend_values": int(components["trend"].isna().sum()),
    }


if __name__ == "__main__":
    print("W2D2T1:", run_pandas())
    print("W2D2T2:", run_seasonal())
