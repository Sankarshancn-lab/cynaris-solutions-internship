"""Generate initial Superstore KPI visualizations and business insights."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from advanced_visualizations import load_data
from matplotlib.ticker import FuncFormatter

WEEK = Path(__file__).resolve().parents[1]
SOURCE = WEEK.parent / "data/processed/superstore_cleaned.csv"
FIGURES = WEEK / "outputs/figures/day_01"
REPORTS = WEEK / "reports"

NAVY = "#17324D"
BLUE = "#2563EB"
TEAL = "#176B70"
SLATE = "#456078"
GRID = "#E2E8F0"

CATEGORY_COLORS = {
    "Technology": TEAL,
    "Furniture": "#254B83",
    "Office Supplies": SLATE,
}

CHART_NAMES = (
    "01_monthly_revenue_trend.png",
    "02_regional_revenue.png",
    "03_category_distribution.png",
    "04_subcategory_revenue.png",
)


def aggregate_revenue(
    frame: pd.DataFrame,
) -> dict[str, pd.Series]:
    """Calculate and reconcile revenue across business dimensions."""
    if frame.empty:
        raise ValueError("Dataset must not be empty")

    monthly = frame.set_index("order_date")["sales"].resample("MS").sum().sort_index()

    regional = frame.groupby("region")["sales"].sum().sort_values(ascending=False)

    category = frame.groupby("category")["sales"].sum().sort_values(ascending=False)

    subcategory = (
        frame.groupby(["category", "sub_category"])["sales"]
        .sum()
        .sort_values(ascending=False)
    )

    results = {
        "monthly": monthly,
        "regional": regional,
        "category": category,
        "subcategory": subcategory,
    }

    total = float(frame["sales"].sum())

    if not np.isfinite(total) or total <= 0:
        raise ValueError("Total revenue must be finite and positive")

    for name, values in results.items():
        if not np.isclose(
            values.sum(),
            total,
            rtol=0,
            atol=1e-6,
        ):
            raise ValueError(f"{name} revenue reconciliation failed")

    return results


def configure_style() -> None:
    """Apply consistent presentation standards."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.titlesize": 18,
            "axes.titleweight": "bold",
            "axes.titlecolor": NAVY,
            "axes.labelcolor": NAVY,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": NAVY,
            "ytick.color": NAVY,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.axisbelow": True,
        }
    )


def revenue_formatter(value: float, _: int) -> str:
    """Format axis values without assuming a currency."""
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.0f}k"
    return f"{value:,.0f}"


def save_chart(fig: plt.Figure, filename: str) -> None:
    """Export a high-resolution chart and release resources."""
    fig.savefig(
        FIGURES / filename,
        dpi=220,
        bbox_inches="tight",
        pad_inches=0.25,
        facecolor="white",
    )
    plt.close(fig)


def plot_monthly_revenue(monthly: pd.Series) -> None:
    """Visualize chronological monthly revenue performance."""
    fig, ax = plt.subplots(
        figsize=(14, 6),
        layout="constrained",
    )

    ax.plot(
        monthly.index,
        monthly.values,
        color=BLUE,
        linewidth=2.4,
        marker="o",
        markersize=3.5,
    )

    ax.fill_between(
        monthly.index,
        monthly.values,
        alpha=0.08,
        color=BLUE,
    )

    peak_date = monthly.idxmax()
    peak_value = float(monthly.max())

    ax.scatter(
        peak_date,
        peak_value,
        color=TEAL,
        s=90,
        zorder=5,
    )

    ax.annotate(
        f"Peak: {peak_value:,.0f}\n{peak_date:%b %Y}",
        xy=(peak_date, peak_value),
        xytext=(-20, 28),
        textcoords="offset points",
        ha="right",
        color=NAVY,
        fontweight="bold",
        arrowprops={"arrowstyle": "->", "color": TEAL},
    )

    ax.set_ylim(0, peak_value * 1.30)
    ax.set_title("Monthly Revenue Trend", pad=20)
    ax.set_xlabel("Order month")
    ax.set_ylabel("Revenue (dataset units)")
    ax.yaxis.set_major_formatter(FuncFormatter(revenue_formatter))
    ax.grid(axis="y", color=GRID)

    save_chart(fig, CHART_NAMES[0])


def plot_regional_revenue(regional: pd.Series) -> None:
    """Compare total revenue across geographical regions."""
    ordered = regional.sort_values()

    colors = [BLUE if name == regional.idxmax() else SLATE for name in ordered.index]

    fig, ax = plt.subplots(
        figsize=(11, 5.5),
        layout="constrained",
    )

    bars = ax.barh(
        ordered.index,
        ordered.values,
        color=colors,
        height=0.55,
    )

    ax.bar_label(
        bars,
        labels=[f"{value:,.0f}" for value in ordered],
        padding=9,
        color=NAVY,
        fontweight="bold",
    )

    ax.set_xlim(0, ordered.max() * 1.27)
    ax.set_title("Revenue by Region", pad=20)
    ax.set_xlabel("Revenue (dataset units)")
    ax.set_ylabel("Region")
    ax.xaxis.set_major_formatter(FuncFormatter(revenue_formatter))
    ax.grid(axis="x", color=GRID)

    save_chart(fig, CHART_NAMES[1])


def plot_category_distribution(category: pd.Series) -> None:
    """Display each product category's share of total revenue."""
    colors = [CATEGORY_COLORS.get(name, BLUE) for name in category.index]

    fig, ax = plt.subplots(
        figsize=(10, 6),
        layout="constrained",
    )

    wedges, _, percentages = ax.pie(
        category.values,
        colors=colors,
        startangle=90,
        counterclock=False,
        autopct="%1.1f%%",
        pctdistance=0.72,
        wedgeprops={
            "edgecolor": "white",
            "linewidth": 2,
        },
    )

    for text in percentages:
        text.set_color("white")
        text.set_fontweight("bold")
        text.set_fontsize(13)

    labels = [f"{name}: {value:,.0f}" for name, value in category.items()]

    ax.legend(
        wedges,
        labels,
        title="Category revenue",
        loc="center left",
        bbox_to_anchor=(1.0, 0.5),
        frameon=False,
    )

    ax.set_title(
        "Revenue Distribution by Category",
        pad=20,
    )

    save_chart(fig, CHART_NAMES[2])


def plot_subcategory_revenue(subcategory: pd.Series) -> None:
    """Compare all product subcategories using category colors."""
    ordered = subcategory.sort_values()

    labels = [f"{name} ({category})" for category, name in ordered.index]

    colors = [CATEGORY_COLORS.get(category, BLUE) for category, _ in ordered.index]

    fig, ax = plt.subplots(
        figsize=(13, 9),
        layout="constrained",
    )

    bars = ax.barh(
        labels,
        ordered.values,
        color=colors,
        height=0.65,
    )

    ax.bar_label(
        bars,
        labels=[f"{value:,.0f}" for value in ordered],
        padding=6,
        color=NAVY,
        fontsize=10,
    )

    ax.set_xlim(0, ordered.max() * 1.25)
    ax.set_title("Revenue by Product Subcategory", pad=20)
    ax.set_xlabel("Revenue (dataset units)")
    ax.set_ylabel("Product subcategory")
    ax.xaxis.set_major_formatter(FuncFormatter(revenue_formatter))
    ax.grid(axis="x", color=GRID)

    save_chart(fig, CHART_NAMES[3])


def create_report(
    frame: pd.DataFrame,
    summaries: dict[str, pd.Series],
) -> None:
    """Generate a report containing charts and calculated insights."""
    monthly = summaries["monthly"]
    regional = summaries["regional"]
    category = summaries["category"]
    subcategory = summaries["subcategory"]

    total = float(frame["sales"].sum())

    peak_month = monthly.idxmax()
    peak_region = regional.idxmax()
    peak_category = category.idxmax()
    parent, child = subcategory.idxmax()

    report = f"""# W2D1T1 - Initial KPI Visualizations

## 1. Objective

Analyze Superstore revenue trends, regional performance,
category distribution and product subcategory performance
using four business intelligence visualizations.

## 2. Dataset

- Dataset: Superstore Sales
- Records analyzed: {len(frame):,}
- Total revenue: {total:,.4f}
- Revenue unit: Original dataset units
- Monthly observations: {len(monthly)}
- Regions: {len(regional)}
- Categories: {len(category)}
- Category-subcategory combinations: {len(subcategory)}

Revenue is calculated as the sum of order-line sales.
Quantity and discounts are not applied a second time.

## 3. Monthly Revenue Trend

![Monthly Revenue](../outputs/figures/day_01/{CHART_NAMES[0]})

The highest revenue month was {peak_month:%B %Y},
with recorded revenue of {monthly.max():,.2f}.

Missing months represent zero recorded revenue.

## 4. Revenue by Region

![Regional Revenue](../outputs/figures/day_01/{CHART_NAMES[1]})

The leading region was {peak_region},
generating {regional.max():,.2f}, equivalent to
{regional.max() / total * 100:.2f}% of total revenue.

The lowest revenue region was {regional.idxmin()},
generating {regional.min():,.2f}.

## 5. Category Distribution

![Category Distribution](../outputs/figures/day_01/{CHART_NAMES[2]})

The leading category was {peak_category},
generating {category.max():,.2f}, or
{category.max() / total * 100:.2f}% of total revenue.

The pie chart measures revenue contribution,
not transaction count or product quantity.

## 6. Additional Subcategory Visualization

![Subcategory Revenue](../outputs/figures/day_01/{CHART_NAMES[3]})

The leading category-subcategory combination was
{parent} / {child}, generating {subcategory.max():,.2f}.

This is the additional fourth visualization required
by the task deliverable.

## 7. Revenue Reconciliation

| Aggregation | Total Revenue |
|---|---:|
| Source dataset | {total:,.4f} |
| Monthly revenue | {monthly.sum():,.4f} |
| Regional revenue | {regional.sum():,.4f} |
| Category revenue | {category.sum():,.4f} |
| Subcategory revenue | {subcategory.sum():,.4f} |

All four aggregation totals reconciled successfully.

## 8. Conclusion

The four visualizations provide complementary views
of revenue performance and product contribution.

These results describe historical business performance
and do not establish causal relationships.

Submission verification requires executed notebook,
passing automated tests and inspected PNG outputs.
"""

    REPORTS.mkdir(parents=True, exist_ok=True)

    (REPORTS / "w2d1t1_initial_visualizations.md").write_text(
        report,
        encoding="utf-8",
    )


def run(source: Path = SOURCE) -> dict:
    """Execute the initial KPI visualization workflow."""
    frame = load_data(source)
    summaries = aggregate_revenue(frame)

    FIGURES.mkdir(parents=True, exist_ok=True)
    configure_style()

    plot_monthly_revenue(summaries["monthly"])
    plot_regional_revenue(summaries["regional"])
    plot_category_distribution(summaries["category"])
    plot_subcategory_revenue(summaries["subcategory"])

    create_report(frame, summaries)

    return {
        "rows": len(frame),
        "total_revenue": float(frame["sales"].sum()),
        "months": len(summaries["monthly"]),
        "regions": len(summaries["regional"]),
        "categories": len(summaries["category"]),
        "subcategories": len(summaries["subcategory"]),
        "charts_generated": len(CHART_NAMES),
    }


if __name__ == "__main__":
    print(run())
