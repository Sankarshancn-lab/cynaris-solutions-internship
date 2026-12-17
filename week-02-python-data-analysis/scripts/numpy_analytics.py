"""NumPy revenue growth, moving averages and retrospective features."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from data_cleaning import CLEANED, REQUIRED_COLUMNS
from initial_visualizations import configure_style, revenue_formatter
from matplotlib.ticker import FuncFormatter
from numpy.lib.stride_tricks import sliding_window_view

WEEK = Path(__file__).resolve().parents[1]
EXPORTS = WEEK / "outputs/exports"
FIGURES = WEEK / "outputs/figures/day_05"
REPORTS = WEEK / "reports"

NAVY = "#17324D"
BLUE = "#2563EB"
TEAL = "#176B70"
SLATE = "#456078"
AMBER = "#D97706"
GRID = "#E2E8F0"

FEATURE_COLUMNS = (
    "revenue_month",
    "week_start",
    "monthly_revenue",
    "monthly_growth_pct",
    "weekly_revenue",
    "moving_average_4_weeks",
)


def prepare_directories() -> None:
    """Create required output directories."""
    for directory in (EXPORTS, FIGURES, REPORTS):
        directory.mkdir(parents=True, exist_ok=True)


def load_data(path: Path = CLEANED) -> pd.DataFrame:
    """Load the verified Day 4 cleaned dataset."""
    frame = pd.read_csv(
        path,
        dtype={"postal_code": "string"},
    )

    missing = set(REQUIRED_COLUMNS) - set(frame.columns)

    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    if frame.empty:
        raise ValueError("Dataset must not be empty")

    if frame[list(REQUIRED_COLUMNS)].isna().any().any():
        raise ValueError("Unexpected missing source values")

    if frame.duplicated().any():
        raise ValueError("Duplicate source records detected")

    for column in ("order_date", "ship_date"):
        frame[column] = pd.to_datetime(
            frame[column],
            format="%Y-%m-%d",
            errors="raise",
        )

    for column in ("sales", "profit"):
        frame[column] = pd.to_numeric(
            frame[column],
            errors="raise",
        )

        if not np.isfinite(frame[column]).all():
            raise ValueError(f"Nonfinite values in {column}")

    if (frame["sales"] < 0).any():
        raise ValueError("Negative sales values detected")

    if not frame["row_id"].is_unique:
        raise ValueError("Row identifiers must be unique")

    return frame


def validate_array(values: np.ndarray) -> np.ndarray:
    """Validate a one-dimensional finite numerical array."""
    array = np.asarray(values, dtype=np.float64)

    if array.ndim != 1:
        raise ValueError("A one-dimensional array is required")

    if array.size == 0:
        raise ValueError("Array must not be empty")

    if not np.isfinite(array).all():
        raise ValueError("Array must contain finite values")

    return array


def calculate_growth(values: np.ndarray) -> np.ndarray:
    """Calculate percentage growth using NumPy differences."""
    array = validate_array(values)

    growth = np.full(
        array.size,
        np.nan,
        dtype=np.float64,
    )

    if array.size < 2:
        return growth

    previous = array[:-1]
    differences = np.diff(array)

    np.divide(
        differences,
        previous,
        out=growth[1:],
        where=previous != 0,
    )

    growth[1:] *= 100

    return growth


def moving_average(
    values: np.ndarray,
    window: int = 4,
) -> np.ndarray:
    """Calculate a trailing moving average using NumPy windows."""
    array = validate_array(values)

    if not isinstance(window, (int, np.integer)):
        raise ValueError("Window must be an integer")

    if window < 1:
        raise ValueError("Window must be positive")

    result = np.full(
        array.size,
        np.nan,
        dtype=np.float64,
    )

    if array.size < window:
        return result

    windows = sliding_window_view(
        array,
        window_shape=window,
    )

    result[window - 1 :] = windows.mean(axis=1)

    return result


def build_monthly_features(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate calendar-month revenue and calculate growth."""
    monthly = (
        frame.set_index("order_date")["sales"]
        .resample("MS")
        .sum()
        .rename("monthly_revenue")
        .to_frame()
    )

    monthly["monthly_growth_pct"] = calculate_growth(
        monthly["monthly_revenue"].to_numpy()
    )

    monthly.index.name = "revenue_month"

    if not np.isclose(
        monthly["monthly_revenue"].sum(),
        frame["sales"].sum(),
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Monthly revenue reconciliation failed")

    return monthly


def build_weekly_features(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate Monday-start weekly revenue and four-week averages."""
    weekly = (
        frame.set_index("order_date")["sales"]
        .resample(
            "W-MON",
            label="left",
            closed="left",
        )
        .sum()
        .rename("weekly_revenue")
        .to_frame()
    )

    weekly["moving_average_4_weeks"] = moving_average(
        weekly["weekly_revenue"].to_numpy(),
        window=4,
    )

    weekly.index.name = "week_start"

    if not np.isclose(
        weekly["weekly_revenue"].sum(),
        frame["sales"].sum(),
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Weekly revenue reconciliation failed")

    return weekly


def identify_extreme_months(
    monthly: pd.DataFrame,
) -> dict:
    """Identify maximum and minimum recorded revenue months."""
    values = validate_array(monthly["monthly_revenue"].to_numpy())

    maximum_index = int(np.argmax(values))
    minimum_index = int(np.argmin(values))

    return {
        "maximum_month": monthly.index[maximum_index],
        "maximum_revenue": float(values[maximum_index]),
        "minimum_month": monthly.index[minimum_index],
        "minimum_revenue": float(values[minimum_index]),
    }


def enrich_dataset(
    frame: pd.DataFrame,
    monthly: pd.DataFrame,
    weekly: pd.DataFrame,
) -> pd.DataFrame:
    """Append retrospective revenue features without losing records."""
    collisions = set(FEATURE_COLUMNS) & set(frame.columns)

    if collisions:
        raise ValueError(f"Feature columns already exist: {sorted(collisions)}")

    enriched = frame.copy(deep=True)

    original_rows = len(frame)
    original_revenue = float(frame["sales"].sum())
    original_profit = float(frame["profit"].sum())

    enriched["revenue_month"] = (
        enriched["order_date"].dt.to_period("M").dt.to_timestamp()
    )

    enriched["week_start"] = enriched["order_date"].dt.normalize() - pd.to_timedelta(
        enriched["order_date"].dt.weekday,
        unit="D",
    )

    enriched = enriched.merge(
        monthly,
        left_on="revenue_month",
        right_index=True,
        how="left",
        validate="many_to_one",
        sort=False,
    )

    enriched = enriched.merge(
        weekly,
        left_on="week_start",
        right_index=True,
        how="left",
        validate="many_to_one",
        sort=False,
    )

    if len(enriched) != original_rows:
        raise ValueError("Enrichment changed the original row count")

    if enriched[["monthly_revenue", "weekly_revenue"]].isna().any().any():
        raise ValueError("Monthly or weekly feature alignment failed")

    if not np.isclose(
        enriched["sales"].sum(),
        original_revenue,
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Enrichment changed total revenue")

    if not np.isclose(
        enriched["profit"].sum(),
        original_profit,
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Enrichment changed total profit")

    pd.testing.assert_frame_equal(
        enriched[list(frame.columns)].reset_index(drop=True),
        frame.reset_index(drop=True),
    )

    return enriched


def save_figure(fig: plt.Figure, filename: str) -> None:
    """Export a high-resolution PNG chart."""
    fig.savefig(
        FIGURES / filename,
        dpi=220,
        bbox_inches="tight",
        pad_inches=0.25,
        facecolor="white",
    )

    plt.close(fig)


def plot_monthly_growth(monthly: pd.DataFrame) -> None:
    """Visualize positive and negative monthly revenue growth."""
    growth = monthly["monthly_growth_pct"].dropna()

    fig, ax = plt.subplots(
        figsize=(15, 6),
        layout="constrained",
    )

    colors = [TEAL if value >= 0 else AMBER for value in growth]

    ax.bar(
        growth.index,
        growth.values,
        width=22,
        color=colors,
    )

    ax.axhline(
        0,
        color=NAVY,
        linewidth=1,
    )

    ax.set_title(
        "Month-over-Month Revenue Growth",
        pad=18,
    )

    ax.set_xlabel("Order month")
    ax.set_ylabel("Revenue growth (%)")

    ax.grid(
        axis="y",
        color=GRID,
    )

    save_figure(
        fig,
        "18_monthly_revenue_growth.png",
    )


def plot_weekly_average(weekly: pd.DataFrame) -> None:
    """Compare recorded weekly revenue with its moving average."""
    fig, ax = plt.subplots(
        figsize=(15, 6),
        layout="constrained",
    )

    ax.plot(
        weekly.index,
        weekly["weekly_revenue"],
        color=SLATE,
        alpha=0.45,
        linewidth=1,
        label="Weekly revenue",
    )

    ax.plot(
        weekly.index,
        weekly["moving_average_4_weeks"],
        color=BLUE,
        linewidth=2.3,
        label="Four-week moving average",
    )

    ax.set_title(
        "Weekly Revenue and Four-Week Moving Average",
        pad=18,
    )

    ax.set_xlabel("Week starting Monday")
    ax.set_ylabel("Revenue (dataset units)")

    ax.yaxis.set_major_formatter(FuncFormatter(revenue_formatter))

    ax.grid(
        axis="y",
        color=GRID,
    )

    ax.legend(
        frameon=False,
        loc="upper left",
    )

    save_figure(
        fig,
        "19_weekly_moving_average.png",
    )


def create_report(
    frame: pd.DataFrame,
    monthly: pd.DataFrame,
    weekly: pd.DataFrame,
    enriched: pd.DataFrame,
    extremes: dict,
) -> None:
    """Generate the Day 5 NumPy technical report."""
    valid_growth = monthly["monthly_growth_pct"].dropna()

    valid_average = weekly["moving_average_4_weeks"].dropna()

    highest_growth = (
        f"{valid_growth.max():+.2f}%" if not valid_growth.empty else "Unavailable"
    )

    lowest_growth = (
        f"{valid_growth.min():+.2f}%" if not valid_growth.empty else "Unavailable"
    )

    peak_average = (
        f"{valid_average.max():,.2f}" if not valid_average.empty else "Unavailable"
    )

    report = f"""# Day 5 - NumPy Time-Series Analysis

## 1. Objectives

- Calculate monthly revenue growth with NumPy.
- Compute a trailing four-week moving average.
- Identify maximum and minimum revenue months.
- Append retrospective analytical features.
- Preserve original transaction records.

## 2. Dataset

- Input: Day 4 clean_data.csv
- Input rows: {len(frame):,}
- Input columns: {len(frame.columns)}
- Total revenue: {frame["sales"].sum():,.4f}
- Total profit: {frame["profit"].sum():,.4f}

Revenue is expressed in original dataset units.

## 3. Monthly Revenue Growth

Monthly revenue is calculated using calendar-month sales totals.

NumPy np.diff() computes consecutive monthly differences.

Growth percentage equals the current revenue minus previous
revenue, divided by previous revenue, multiplied by 100.

The initial month and periods with zero previous-month revenue
have undefined growth values rather than fabricated percentages.

### Results

| Metric | Result |
|---|---:|
| Monthly observations | {len(monthly)} |
| Highest monthly growth | {highest_growth} |
| Lowest monthly growth | {lowest_growth} |
| Undefined growth values | {monthly["monthly_growth_pct"].isna().sum()} |

![Monthly growth](../outputs/figures/day_05/18_monthly_revenue_growth.png)

## 4. Four-Week Moving Average

Weekly revenue is aggregated into Monday-start,
Sunday-end calendar weeks.

NumPy sliding_window_view() creates four-observation windows.

The average is calculated from the current week and
the preceding three weeks.

The initial three moving-average values remain undefined
because complete four-week histories are unavailable.

### Results

| Metric | Result |
|---|---:|
| Weekly observations | {len(weekly)} |
| Moving-average window | 4 weeks |
| Highest moving average | {peak_average} |
| Undefined moving averages | {weekly["moving_average_4_weeks"].isna().sum()} |

![Weekly average](../outputs/figures/day_05/19_weekly_moving_average.png)

## 5. Revenue Extremes

NumPy argmax() and argmin() identify the recorded revenue
extremes. Ties return the first chronological occurrence.

| Metric | Result |
|---|---|
| Maximum revenue month | {extremes["maximum_month"]:%B %Y} |
| Maximum monthly revenue | {extremes["maximum_revenue"]:,.2f} |
| Minimum revenue month | {extremes["minimum_month"]:%B %Y} |
| Minimum monthly revenue | {extremes["minimum_revenue"]:,.2f} |

## 6. Dataset Enrichment

Six additional fields are appended:

- revenue_month
- week_start
- monthly_revenue
- monthly_growth_pct
- weekly_revenue
- moving_average_4_weeks

Monthly features are joined using calendar-month keys.
Weekly features are joined using Monday-start week keys.

Both joins enforce many-to-one relationships.

### Reconciliation

| Validation | Result |
|---|---:|
| Input rows | {len(frame):,} |
| Output rows | {len(enriched):,} |
| Output columns | {len(enriched.columns)} |
| Appended columns | {len(FEATURE_COLUMNS)} |
| Original revenue | {frame["sales"].sum():,.4f} |
| Enriched revenue | {enriched["sales"].sum():,.4f} |
| Original profit | {frame["profit"].sum():,.4f} |
| Enriched profit | {enriched["profit"].sum():,.4f} |

All original transaction-level fields are preserved.

## 7. Validation

| Check | Status |
|---|---|
| Monthly revenue reconciliation | PASS |
| Weekly revenue reconciliation | PASS |
| Feature-key alignment | PASS |
| Original row-count preservation | PASS |
| Revenue preservation | PASS |
| Profit preservation | PASS |
| Original field preservation | PASS |

## 8. Limitations

These features are retrospective descriptive analytics.

Monthly and weekly aggregates are repeated across matching
transaction rows. They must not be summed at transaction level.

Full-period revenue features include information from later
transactions within the same period. They would cause temporal
data leakage if directly used as forecasting inputs.

Days or periods without transactions are interpreted as
zero recorded revenue within the observation range.

Boundary weeks and months may contain partial date coverage.

Undefined growth and moving-average values are intentional.

## 9. Deliverables

- monthly_revenue_growth.csv
- weekly_moving_average.csv
- numpy_enriched_data.csv
- Two high-resolution PNG visualizations
- Executed NumPy notebook
- Automated tests

## 10. Conclusion

The NumPy implementation provides vectorized revenue-growth
calculations, smoothed weekly revenue patterns and auditable
transaction-level feature enrichment.

Final verification requires successful notebook execution,
automated testing and deliverable inspection.
"""

    (REPORTS / "day05_numpy_analysis_report.md").write_text(
        report,
        encoding="utf-8",
    )


def run(source: Path = CLEANED) -> dict:
    """Execute the complete W2D5T1 analytical workflow."""
    prepare_directories()
    configure_style()

    frame = load_data(source)

    monthly = build_monthly_features(frame)
    weekly = build_weekly_features(frame)

    extremes = identify_extreme_months(monthly)

    enriched = enrich_dataset(
        frame,
        monthly,
        weekly,
    )

    monthly.to_csv(
        EXPORTS / "monthly_revenue_growth.csv",
        date_format="%Y-%m-%d",
    )

    weekly.to_csv(
        EXPORTS / "weekly_moving_average.csv",
        date_format="%Y-%m-%d",
    )

    enriched.to_csv(
        EXPORTS / "numpy_enriched_data.csv",
        index=False,
        date_format="%Y-%m-%d",
    )

    plot_monthly_growth(monthly)
    plot_weekly_average(weekly)

    create_report(
        frame,
        monthly,
        weekly,
        enriched,
        extremes,
    )

    return {
        "input_rows": len(frame),
        "output_rows": len(enriched),
        "output_columns": len(enriched.columns),
        "features_added": len(FEATURE_COLUMNS),
        "monthly_observations": len(monthly),
        "weekly_observations": len(weekly),
        "undefined_monthly_growth": int(monthly["monthly_growth_pct"].isna().sum()),
        "undefined_weekly_average": int(weekly["moving_average_4_weeks"].isna().sum()),
        "maximum_month": str(extremes["maximum_month"].date()),
        "maximum_revenue": extremes["maximum_revenue"],
        "minimum_month": str(extremes["minimum_month"].date()),
        "minimum_revenue": extremes["minimum_revenue"],
        "total_revenue": float(enriched["sales"].sum()),
        "total_profit": float(enriched["profit"].sum()),
    }


if __name__ == "__main__":
    print(run())
