"""Generate and reconcile advanced Superstore revenue visualizations."""

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

WEEK = Path(__file__).resolve().parents[1]
SOURCE = WEEK.parent / "data/processed/superstore_cleaned.csv"
FIGURES = WEEK / "outputs/figures/day_01"

NAVY = "#17324D"
BLUE = "#2563EB"
AMBER = "#D97706"


def load_data(path: Path) -> pd.DataFrame:
    """Read and validate processed data without modifying the source."""

    frame = pd.read_csv(path)

    frame.columns = (
        frame.columns.str.strip()
        .str.lower()
        .str.replace(r"[^a-z0-9]+", "_", regex=True)
        .str.strip("_")
    )

    required = [
        "order_date",
        "region",
        "category",
        "sub_category",
        "sales",
    ]

    if "subcategory" in frame and "sub_category" not in frame:
        frame = frame.rename(columns={"subcategory": "sub_category"})

    missing = set(required) - set(frame.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    frame = frame[required].copy()

    if frame.empty or frame.isna().any().any():
        raise ValueError("Required data must be nonempty and complete")

    frame["order_date"] = pd.to_datetime(
        frame["order_date"],
        errors="raise",
    )

    if frame["order_date"].isna().any():
        raise ValueError("Order dates must be valid")

    frame["sales"] = pd.to_numeric(
        frame["sales"],
        errors="raise",
    )

    if not np.isfinite(frame["sales"]).all() or (frame["sales"] < 0).any():
        raise ValueError("Sales must be finite and nonnegative for treemap")

    return frame


def summarize(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, int, float, float]:
    """Aggregate revenue and reconcile visualization inputs."""

    months = frame["order_date"].dt.to_period("M")

    heat = frame.assign(month=months).pivot_table(
        index="region",
        columns="month",
        values="sales",
        aggfunc="sum",
        fill_value=0,
    )

    heat = heat.reindex(
        columns=pd.period_range(
            months.min(),
            months.max(),
            freq="M",
        ),
        fill_value=0,
    )

    tree = frame.groupby(
        ["category", "sub_category"],
        as_index=False,
    )["sales"].sum()

    annual = frame.groupby(frame["order_date"].dt.year)["sales"].sum()

    year = int(annual.index.max())

    if year - 1 not in annual or annual.loc[year - 1] <= 0:
        raise ValueError("Positive prior calendar year revenue required")

    total = frame["sales"].sum()

    if not np.allclose(
        [
            heat.to_numpy().sum(),
            tree["sales"].sum(),
        ],
        total,
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Revenue reconciliation failed")

    return (
        heat,
        tree,
        year,
        float(annual.loc[year]),
        float(annual.loc[year - 1]),
    )


def create_heatmap(heat: pd.DataFrame) -> None:
    """Generate a professional regional monthly revenue heatmap."""

    sns.set_theme(
        style="white",
        font_scale=1.1,
    )

    fig, ax = plt.subplots(
        figsize=(16, 5.5),
        layout="constrained",
    )

    sns.heatmap(
        heat,
        cmap="Blues",
        ax=ax,
        linewidths=0.25,
        linecolor="white",
        cbar_kws={
            "label": "Revenue (dataset units)",
        },
    )

    ticks = np.arange(
        0,
        len(heat.columns),
        3,
    )

    ax.set_xticks(
        ticks + 0.5,
        [str(heat.columns[i]) for i in ticks],
        rotation=45,
        ha="right",
    )

    ax.tick_params(
        axis="y",
        labelrotation=0,
    )

    for i, month in enumerate(heat.columns):
        if i and month.month == 1:
            ax.axvline(
                i,
                color=NAVY,
                linewidth=1.1,
                alpha=0.7,
            )

    ax.set_title(
        "Monthly Revenue by Region",
        fontsize=19,
        fontweight="bold",
        color=NAVY,
        pad=18,
    )

    ax.set(
        xlabel="Order Month",
        ylabel="Region",
    )

    fig.savefig(
        FIGURES / "05_region_month_heatmap.png",
        dpi=220,
        facecolor="white",
    )

    plt.close(fig)


def create_treemap(tree: pd.DataFrame) -> None:
    """Generate hierarchical category and subcategory revenue."""

    treemap = px.treemap(
        tree,
        path=["category", "sub_category"],
        values="sales",
        color="category",
        color_discrete_map={
            "Technology": "#176B70",
            "Furniture": "#254B83",
            "Office Supplies": "#456078",
        },
    )

    treemap.update_traces(
        texttemplate=("%{label}<br>%{value:,.0f}<br>%{percentRoot:.1%}"),
        textfont={
            "color": "white",
            "size": 15,
        },
        marker={
            "line": {
                "color": "white",
                "width": 2,
            }
        },
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Revenue: %{value:,.2f}<br>"
            "Share of total: %{percentRoot:.2%}"
            "<extra></extra>"
        ),
    )

    treemap.update_layout(
        title={
            "text": (
                "<b>Revenue by Category and Subcategory</b>"
                "<br><sup>Area = Revenue | Dataset units | "
                "Share of total</sup>"
            ),
            "x": 0.03,
        },
        template="plotly_white",
        font={
            "family": "Arial",
            "color": NAVY,
        },
        uniformtext={
            "minsize": 11,
            "mode": "hide",
        },
        margin={
            "t": 95,
            "l": 20,
            "r": 20,
            "b": 20,
        },
    )

    treemap.write_image(
        FIGURES / "06_category_treemap.png",
        width=1200,
        height=750,
        scale=2,
    )


def create_bullet_chart(
    year: int,
    actual: float,
    benchmark: float,
) -> None:
    """Compare recorded annual revenue with a historical benchmark."""

    change = (actual / benchmark - 1) * 100

    bullet = go.Figure(
        go.Indicator(
            mode="gauge",
            value=actual,
            domain={
                "x": [0.04, 0.96],
                "y": [0.30, 0.65],
            },
            gauge={
                "shape": "bullet",
                "axis": {
                    "range": [
                        0,
                        max(actual, benchmark) * 1.15,
                    ],
                    "tickformat": "~s",
                },
                "bar": {
                    "color": BLUE,
                    "thickness": 0.55,
                },
                "bgcolor": "#E8EEF5",
                "borderwidth": 0,
                "threshold": {
                    "value": benchmark,
                    "line": {
                        "color": AMBER,
                        "width": 5,
                    },
                    "thickness": 0.9,
                },
            },
        )
    )

    bullet.update_layout(
        title={
            "text": (f"<b>{year} Revenue vs {year - 1} Historical Benchmark</b>"),
            "x": 0.04,
        },
        template="plotly_white",
        font={
            "family": "Arial",
            "color": NAVY,
            "size": 15,
        },
        margin={
            "l": 55,
            "r": 55,
            "t": 85,
            "b": 55,
        },
        annotations=[
            {
                "text": (f"<b>Actual: {actual:,.2f}</b> | YoY: {change:+.2f}%"),
                "x": 0.04,
                "y": 0.93,
                "xref": "paper",
                "yref": "paper",
                "xanchor": "left",
                "showarrow": False,
                "font": {
                    "size": 23,
                    "color": BLUE,
                },
            },
            {
                "text": (f"Historical benchmark: {benchmark:,.2f} (amber marker)"),
                "x": 0.04,
                "y": 0.76,
                "xref": "paper",
                "yref": "paper",
                "xanchor": "left",
                "showarrow": False,
                "font": {
                    "size": 16,
                    "color": "#92400E",
                },
            },
            {
                "text": (
                    "Revenue in dataset units. "
                    "Prior-year comparison; not an official target."
                ),
                "x": 0.04,
                "y": 0.02,
                "xref": "paper",
                "yref": "paper",
                "xanchor": "left",
                "showarrow": False,
                "font": {
                    "size": 13,
                },
            },
        ],
    )

    bullet.write_image(
        FIGURES / "07_revenue_bullet.png",
        width=1150,
        height=450,
        scale=2,
    )


def create_report(
    frame: pd.DataFrame,
    heat: pd.DataFrame,
    tree: pd.DataFrame,
    year: int,
    actual: float,
    benchmark: float,
) -> None:
    """Generate a business report with embedded visualization evidence."""

    change = (actual / benchmark - 1) * 100

    peak_region, peak_month = heat.stack().idxmax()

    peak_revenue = heat.loc[
        peak_region,
        peak_month,
    ]

    top = tree.loc[tree["sales"].idxmax()]

    category_revenue = tree.groupby("category")["sales"].sum()

    top_category = category_revenue.idxmax()

    total = float(frame["sales"].sum())

    report = f"""# W2D1T2 — Advanced Visualizations

## 1. Objective

Develop advanced business intelligence visualizations using
Seaborn and Plotly to analyze regional revenue trends,
product hierarchy and annual revenue performance.

## 2. Dataset

- Dataset: Superstore Sales
- Records analyzed: {len(frame):,}
- Total revenue: {total:,.4f}
- Revenue unit: Original dataset units

Revenue is calculated by summing order-line sales.
No additional quantity or discount multiplication is applied.

## 3. Regional Revenue Heatmap

![Heatmap](../outputs/figures/day_01/05_region_month_heatmap.png)

### Business interpretation

- Highest revenue region-month: {peak_region}, {peak_month}
- Recorded revenue: {peak_revenue:,.2f}
- Darker colors indicate higher recorded monthly revenue.
- Calendar-year separators improve chronological comparison.

Missing region-month combinations represent zero recorded revenue.

## 4. Category and Subcategory Treemap

![Treemap](../outputs/figures/day_01/06_category_treemap.png)

### Business interpretation

- Leading category: {top_category}
- Category revenue: {category_revenue.loc[top_category]:,.2f}
- Leading category/subcategory pair:
  {top["category"]} / {top["sub_category"]}
- Subcategory revenue: {top["sales"]:,.2f}

Rectangle areas represent revenue contributions.
Larger rectangles indicate higher recorded revenue.

## 5. Revenue Benchmark Bullet Chart

![Bullet Chart](../outputs/figures/day_01/07_revenue_bullet.png)

| KPI | Value |
|---|---:|
| Actual revenue ({year}) | {actual:,.2f} |
| Historical benchmark ({year - 1}) | {benchmark:,.2f} |
| Revenue difference | {actual - benchmark:,.2f} |
| Year-over-year change | {change:+.2f}% |
| Historical benchmark achievement | {actual / benchmark * 100:.2f}% |

The historical benchmark is previous-year recorded revenue.
It is not an official company KPI target.
The comparison does not adjust for differences in date coverage.

## 6. Calculation Validation

| Validation | Status |
|---|---|
| Regional-month revenue reconciliation | PASS |
| Category-subcategory revenue reconciliation | PASS |
| Positive historical benchmark | PASS |
| Required data completeness | PASS |

Reconciled total revenue: {total:,.4f}.

## 7. Conclusion

The visualizations demonstrate regional revenue patterns,
product revenue concentration and annual performance
relative to a historical benchmark.

Final submission approval requires notebook execution,
automated testing and visual inspection of the exported charts.
"""

    report_directory = WEEK / "reports"

    report_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = report_directory / "w2d1t2_advanced_visualizations.md"

    report_path.write_text(
        report,
        encoding="utf-8",
    )


def run(source: Path = SOURCE) -> dict:
    """Execute the complete advanced visualization workflow."""

    frame = load_data(source)

    heat, tree, year, actual, benchmark = summarize(frame)

    FIGURES.mkdir(
        parents=True,
        exist_ok=True,
    )

    create_heatmap(heat)

    create_treemap(tree)

    create_bullet_chart(
        year,
        actual,
        benchmark,
    )

    create_report(
        frame,
        heat,
        tree,
        year,
        actual,
        benchmark,
    )

    return {
        "rows": len(frame),
        "revenue": float(frame["sales"].sum()),
        "actual": actual,
        "historical_benchmark": benchmark,
        "change_pct": (actual / benchmark - 1) * 100,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--source",
        type=Path,
        default=SOURCE,
    )

    arguments = parser.parse_args()

    print(run(arguments.source))
