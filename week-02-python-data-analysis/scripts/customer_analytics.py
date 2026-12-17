"""Comprehensive EDA, customer cohorts and revenue-based segmentation."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from initial_visualizations import configure_style, revenue_formatter
from matplotlib.ticker import FuncFormatter

WEEK = Path(__file__).resolve().parents[1]
SOURCE = WEEK.parent / "data/processed/superstore_cleaned.csv"
EXPORTS = WEEK / "outputs/exports"
FIGURES = WEEK / "outputs/figures/day_03"
REPORTS = WEEK / "reports"

NAVY = "#17324D"
BLUE = "#2563EB"
TEAL = "#176B70"
SLATE = "#456078"
AMBER = "#D97706"
GRID = "#E2E8F0"

NUMERICAL_COLUMNS = ("sales", "quantity", "discount", "profit")

TIERS = ("Low value", "Medium value", "High value")

TIER_COLORS = {
    "Low value": SLATE,
    "Medium value": BLUE,
    "High value": TEAL,
}


def prepare_directories() -> None:
    """Create analytical output directories."""
    for directory in (EXPORTS, FIGURES, REPORTS):
        directory.mkdir(parents=True, exist_ok=True)


def load_customer_data(path: Path = SOURCE) -> pd.DataFrame:
    """Load and validate required transaction-level customer data."""
    frame = pd.read_csv(path)

    required = [
        "order_id",
        "order_date",
        "customer_id",
        "region",
        "category",
        "sales",
        "quantity",
        "discount",
        "profit",
    ]

    missing = set(required) - set(frame.columns)

    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    frame = frame[required].copy()

    if frame.empty or frame.isna().any().any():
        raise ValueError("Required data must be nonempty and complete")

    frame["order_date"] = pd.to_datetime(
        frame["order_date"],
        errors="raise",
    )

    if frame["order_date"].isna().any():
        raise ValueError("Invalid order dates")

    for column in NUMERICAL_COLUMNS:
        frame[column] = pd.to_numeric(
            frame[column],
            errors="raise",
        )

        if not np.isfinite(frame[column]).all():
            raise ValueError(f"Nonfinite values in {column}")

    if (frame["sales"] < 0).any():
        raise ValueError("Negative sales values detected")

    if (frame["quantity"] <= 0).any():
        raise ValueError("Quantity must be positive")

    if not frame["discount"].between(0, 1).all():
        raise ValueError("Discount must be between zero and one")

    for column in ("order_id", "customer_id", "region", "category"):
        if frame[column].astype(str).str.strip().eq("").any():
            raise ValueError(f"Empty identifiers or labels in {column}")

    return frame.sort_values("order_date").reset_index(drop=True)


def descriptive_statistics(frame: pd.DataFrame) -> pd.DataFrame:
    """Summarize meaningful numerical business variables."""
    numeric = frame[list(NUMERICAL_COLUMNS)]

    statistics = numeric.describe().T

    statistics["median"] = numeric.median()
    statistics["skewness"] = numeric.skew()
    statistics["missing"] = numeric.isna().sum()

    statistics.index.name = "variable"

    return statistics


def iqr_analysis(frame: pd.DataFrame) -> pd.DataFrame:
    """Identify statistical outliers without deleting valid observations."""
    records = []

    for column in NUMERICAL_COLUMNS:
        values = frame[column]

        q1 = float(values.quantile(0.25))
        q3 = float(values.quantile(0.75))
        iqr = q3 - q1

        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr

        lower_count = int((values < lower).sum())
        upper_count = int((values > upper).sum())
        count = lower_count + upper_count

        records.append(
            {
                "variable": column,
                "q1": q1,
                "q3": q3,
                "iqr": iqr,
                "lower_bound": lower,
                "upper_bound": upper,
                "lower_outliers": lower_count,
                "upper_outliers": upper_count,
                "outlier_count": count,
                "outlier_pct": count / len(frame) * 100,
            }
        )

    return pd.DataFrame(records)


def correlation_matrix(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate Pearson correlations for numerical business variables."""
    return frame[list(NUMERICAL_COLUMNS)].corr(method="pearson")


def cohort_retention(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Calculate distinct-customer monthly cohort retention."""
    if frame.empty:
        raise ValueError("Cohort input must not be empty")

    activity = frame[["customer_id", "order_date"]].copy()

    activity["order_month"] = activity["order_date"].dt.to_period("M")

    activity["cohort_month"] = activity.groupby("customer_id")["order_month"].transform(
        "min"
    )

    activity["cohort_age"] = activity["order_month"].astype("int64") - activity[
        "cohort_month"
    ].astype("int64")

    counts = activity.pivot_table(
        index="cohort_month",
        columns="cohort_age",
        values="customer_id",
        aggfunc="nunique",
    )

    last_month = activity["order_month"].max()

    max_age = last_month.ordinal - activity["cohort_month"].min().ordinal

    counts = counts.reindex(columns=range(max_age + 1))
    counts = counts.sort_index()

    for cohort in counts.index:
        observable_age = last_month.ordinal - cohort.ordinal

        observed_columns = counts.columns[counts.columns <= observable_age]

        counts.loc[cohort, observed_columns] = counts.loc[
            cohort, observed_columns
        ].fillna(0)

        future_columns = counts.columns[counts.columns > observable_age]

        counts.loc[cohort, future_columns] = np.nan

    if counts[0].isna().any() or (counts[0] <= 0).any():
        raise ValueError("Invalid initial cohort population")

    retention = counts.div(counts[0], axis=0) * 100

    observed = retention.stack()

    if not observed.between(0, 100).all():
        raise ValueError("Retention outside valid percentage range")

    if not np.allclose(retention[0], 100):
        raise ValueError("Initial cohort retention must equal 100%")

    if int(counts[0].sum()) != frame["customer_id"].nunique():
        raise ValueError("Initial cohort counts do not reconcile")

    counts.index.name = "cohort_month"
    retention.index.name = "cohort_month"

    return counts, retention


def segment_customers(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, float, float]:
    """Assign customer tiers using total historical revenue terciles."""
    customers = frame.groupby("customer_id").agg(
        revenue=("sales", "sum"),
        profit=("profit", "sum"),
        orders=("order_id", "nunique"),
        quantity=("quantity", "sum"),
        first_purchase=("order_date", "min"),
        last_purchase=("order_date", "max"),
    )

    if len(customers) < 3:
        raise ValueError("At least three customers are required")

    lower = float(customers["revenue"].quantile(1 / 3))
    upper = float(customers["revenue"].quantile(2 / 3))

    customers["customer_tier"] = np.select(
        [
            customers["revenue"] <= lower,
            customers["revenue"] <= upper,
        ],
        [
            "Low value",
            "Medium value",
        ],
        default="High value",
    )

    customers["average_order_value"] = customers["revenue"] / customers["orders"]

    if customers["customer_tier"].nunique() != 3:
        raise ValueError("Revenue ties prevent three distinct customer tiers")

    if not np.isclose(
        customers["revenue"].sum(),
        frame["sales"].sum(),
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Customer revenue reconciliation failed")

    return customers, lower, upper


def build_segment_profiles(
    frame: pd.DataFrame,
    customers: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Summarize customer tiers, regional reach and category preferences."""
    transactions = frame.merge(
        customers[["customer_tier"]],
        left_on="customer_id",
        right_index=True,
        how="left",
        validate="many_to_one",
    )

    if len(transactions) != len(frame):
        raise ValueError("Customer segmentation merge changed row count")

    if transactions["customer_tier"].isna().any():
        raise ValueError("Unassigned customer tier")

    profiles = customers.groupby("customer_tier").agg(
        customers=("revenue", "size"),
        total_revenue=("revenue", "sum"),
        total_profit=("profit", "sum"),
        average_customer_revenue=("revenue", "mean"),
        total_orders=("orders", "sum"),
    )

    profiles["average_order_value"] = (
        profiles["total_revenue"] / profiles["total_orders"]
    )

    profiles["revenue_share_pct"] = (
        profiles["total_revenue"] / profiles["total_revenue"].sum() * 100
    )

    profiles = profiles.reindex(TIERS)

    regional = pd.pivot_table(
        transactions,
        index="customer_tier",
        columns="region",
        values="customer_id",
        aggfunc="nunique",
        fill_value=0,
    ).reindex(TIERS)

    preferences = pd.pivot_table(
        transactions,
        index="customer_tier",
        columns="category",
        values="sales",
        aggfunc="sum",
        fill_value=0,
    ).reindex(TIERS)

    if not np.isclose(
        profiles["total_revenue"].sum(),
        frame["sales"].sum(),
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Segment revenue reconciliation failed")

    if not np.isclose(
        preferences.to_numpy().sum(),
        frame["sales"].sum(),
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Category preference reconciliation failed")

    if profiles["customers"].sum() != frame["customer_id"].nunique():
        raise ValueError("Customer count reconciliation failed")

    return profiles, regional, preferences


def save_figure(fig: plt.Figure, filename: str) -> None:
    """Export high-resolution PNG visualization."""
    fig.savefig(
        FIGURES / filename,
        dpi=220,
        bbox_inches="tight",
        pad_inches=0.25,
        facecolor="white",
    )

    plt.close(fig)


def plot_distributions(frame: pd.DataFrame) -> None:
    """Display distributions of meaningful numerical features."""
    fig, axes = plt.subplots(
        2,
        2,
        figsize=(14, 9),
        layout="constrained",
    )

    colors = (BLUE, TEAL, SLATE, AMBER)

    for ax, column, color in zip(
        axes.flat,
        NUMERICAL_COLUMNS,
        colors,
        strict=True,
    ):
        sns.histplot(
            data=frame,
            x=column,
            bins=40,
            color=color,
            ax=ax,
        )

        ax.set_title(
            f"{column.title()} Distribution",
            fontsize=14,
        )

        ax.set_ylabel("Order-line count")
        ax.grid(axis="y", color=GRID)

    fig.suptitle(
        "Numerical Feature Distributions",
        fontsize=19,
        fontweight="bold",
        color=NAVY,
    )

    save_figure(fig, "11_numerical_distributions.png")


def plot_regional_boxplots(frame: pd.DataFrame) -> None:
    """Compare sales and profit distributions across regions."""
    fig, axes = plt.subplots(
        1,
        2,
        figsize=(15, 6),
        layout="constrained",
    )

    for ax, column, color in zip(
        axes,
        ("sales", "profit"),
        (BLUE, TEAL),
        strict=True,
    ):
        sns.boxplot(
            data=frame,
            x="region",
            y=column,
            color=color,
            ax=ax,
            flierprops={
                "markersize": 2,
                "alpha": 0.35,
            },
        )

        ax.set_title(f"{column.title()} by Region")
        ax.set_ylabel(f"{column.title()} (dataset units)")
        ax.grid(axis="y", color=GRID)

    fig.suptitle(
        "Regional Distributions and Statistical Outliers",
        fontsize=19,
        fontweight="bold",
        color=NAVY,
    )

    save_figure(fig, "12_regional_boxplots.png")


def plot_correlation(matrix: pd.DataFrame) -> None:
    """Visualize Pearson correlations."""
    fig, ax = plt.subplots(
        figsize=(8, 7),
        layout="constrained",
    )

    sns.heatmap(
        matrix,
        annot=True,
        fmt=".2f",
        cmap="vlag",
        center=0,
        vmin=-1,
        vmax=1,
        square=True,
        linewidths=1,
        ax=ax,
        cbar_kws={"label": "Pearson correlation"},
    )

    ax.set_title(
        "Numerical Feature Correlation",
        pad=18,
    )

    ax.tick_params(axis="y", labelrotation=0)

    save_figure(fig, "13_correlation_heatmap.png")


def plot_cohort_retention(retention: pd.DataFrame) -> None:
    """Visualize observed retention while masking unavailable periods."""
    fig, ax = plt.subplots(
        figsize=(19, 12),
        layout="constrained",
    )

    sns.heatmap(
        retention,
        mask=retention.isna(),
        cmap="Blues",
        vmin=0,
        vmax=100,
        linewidths=0.15,
        linecolor="white",
        ax=ax,
        cbar_kws={"label": "Customer retention (%)"},
    )

    ax.set_title("Monthly Customer Cohort Retention", pad=20)
    ax.set_xlabel("Months since first purchase")
    ax.set_ylabel("First recorded purchase month")

    ax.tick_params(axis="x", labelrotation=0, labelsize=8)
    ax.tick_params(axis="y", labelrotation=0, labelsize=9)

    save_figure(fig, "14_cohort_retention_heatmap.png")


def plot_segment_profiles(profiles: pd.DataFrame) -> None:
    """Compare customer counts, revenue and average order value."""
    fig, axes = plt.subplots(
        1,
        3,
        figsize=(16, 5.5),
        layout="constrained",
    )

    specifications = (
        ("customers", "Customer Count"),
        ("total_revenue", "Total Revenue"),
        ("average_order_value", "Average Order Value"),
    )

    colors = [TIER_COLORS[tier] for tier in profiles.index]

    for ax, (column, title) in zip(
        axes,
        specifications,
        strict=True,
    ):
        bars = ax.bar(
            profiles.index,
            profiles[column],
            color=colors,
        )

        ax.bar_label(
            bars,
            labels=[f"{value:,.0f}" for value in profiles[column]],
            padding=5,
            fontsize=10,
        )

        ax.set_ylim(0, profiles[column].max() * 1.2)
        ax.set_title(title, fontsize=14)
        ax.grid(axis="y", color=GRID)
        ax.tick_params(axis="x", labelrotation=15)

        if column != "customers":
            ax.yaxis.set_major_formatter(FuncFormatter(revenue_formatter))
            ax.set_ylabel("Revenue units")

    fig.suptitle(
        "Revenue-Based Customer Segment Profiles",
        fontsize=19,
        fontweight="bold",
        color=NAVY,
    )

    save_figure(fig, "15_customer_segment_profiles.png")


def plot_segment_distribution(regional: pd.DataFrame) -> None:
    """Compare distinct customer reach by tier and region."""
    fig, ax = plt.subplots(
        figsize=(11, 6),
        layout="constrained",
    )

    regional.plot(
        kind="bar",
        ax=ax,
        color=[BLUE, TEAL, SLATE, AMBER][: len(regional.columns)],
        width=0.75,
    )

    ax.set_title("Customer Reach by Segment and Region", pad=18)
    ax.set_xlabel("Customer tier")
    ax.set_ylabel("Distinct customers")
    ax.tick_params(axis="x", labelrotation=0)
    ax.legend(title="Region", frameon=False)
    ax.grid(axis="y", color=GRID)

    save_figure(fig, "16_segment_regional_distribution.png")


def plot_category_preferences(preferences: pd.DataFrame) -> None:
    """Display the revenue composition of each customer tier."""
    shares = (
        preferences.div(
            preferences.sum(axis=1),
            axis=0,
        )
        * 100
    )

    palette = {
        "Technology": TEAL,
        "Furniture": "#254B83",
        "Office Supplies": SLATE,
    }

    colors = [palette.get(category, BLUE) for category in shares.columns]

    fig, ax = plt.subplots(
        figsize=(12, 6),
        layout="constrained",
    )

    shares.plot(
        kind="barh",
        stacked=True,
        color=colors,
        ax=ax,
        width=0.6,
    )

    for container in ax.containers:
        labels = [
            f"{bar.get_width():.1f}%" if bar.get_width() >= 5 else ""
            for bar in container
        ]

        ax.bar_label(
            container,
            labels=labels,
            label_type="center",
            color="white",
            fontsize=10,
            fontweight="bold",
        )

    ax.set_title("Category Revenue Mix by Customer Tier", pad=18)
    ax.set_xlabel("Share of tier revenue (%)")
    ax.set_ylabel("Customer tier")
    ax.set_xlim(0, 100)

    ax.legend(
        title="Category",
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        ncol=3,
        frameon=False,
    )

    save_figure(fig, "17_segment_category_preferences.png")


def create_report(
    frame: pd.DataFrame,
    outliers: pd.DataFrame,
    correlations: pd.DataFrame,
    counts: pd.DataFrame,
    retention: pd.DataFrame,
    customers: pd.DataFrame,
    profiles: pd.DataFrame,
    lower: float,
    upper: float,
) -> None:
    """Generate the consolidated Day 3 technical report."""
    total = float(frame["sales"].sum())
    profit = float(frame["profit"].sum())

    negative_profit = int((frame["profit"] < 0).sum())

    sales_outliers = outliers.loc[
        outliers["variable"] == "sales",
        "outlier_count",
    ].iloc[0]

    discount_profit = correlations.loc["discount", "profit"]

    eligible = retention[1].notna()

    eligible_customers = counts.loc[eligible, 0].sum()

    month_one = (
        counts.loc[eligible, 1].sum() / eligible_customers * 100
        if eligible_customers > 0
        else float("nan")
    )

    high = profiles.loc["High value"]
    low = profiles.loc["Low value"]

    report = f"""# Day 3 - EDA and Customer Analytics

## 1. Objectives

- Analyze numerical distributions.
- Identify statistical outliers using IQR.
- Examine numerical correlations.
- Measure monthly customer cohort retention.
- Build three revenue-based customer tiers.
- Analyze customer value and category preferences.

## 2. Dataset

- Records: {len(frame):,}
- Unique customers: {frame["customer_id"].nunique():,}
- Unique orders: {frame["order_id"].nunique():,}
- Total revenue: {total:,.4f}
- Total profit: {profit:,.4f}
- Revenue unit: Original dataset units

## 3. W2D3T1 - Comprehensive EDA

Numerical analysis uses sales, quantity, discount and profit.
Identifiers and postal codes are excluded.

![Distributions](../outputs/figures/day_03/11_numerical_distributions.png)

![Regional boxplots](../outputs/figures/day_03/12_regional_boxplots.png)

![Correlation](../outputs/figures/day_03/13_correlation_heatmap.png)

### Outlier methodology

IQR = Q3 - Q1

Lower bound = Q1 - 1.5 * IQR

Upper bound = Q3 + 1.5 * IQR

Observations outside these bounds are flagged,
not automatically removed.

### Three business insights

1. Sales contains {sales_outliers:,} IQR-flagged observations,
   demonstrating the presence of unusually sized order lines.

2. There are {negative_profit:,} negative-profit order lines.
   These legitimate business observations warrant investigation
   rather than automatic deletion.

3. Discount-profit Pearson correlation is
   {discount_profit:.4f}. This describes a linear association,
   not a causal effect of discounts on profit.

All original records are retained.

## 4. W2D3T2 - Cohort Retention

Cohort month is each customer's first recorded purchase month
within the available dataset.

Cohort age is the number of calendar months since that purchase.

Retention = Distinct active customers at cohort age /
Initial distinct cohort customers * 100.

- Cohorts: {len(retention)}
- Total initial cohort customers: {int(counts[0].sum()):,}
- Initial retention: 100%
- Weighted month-one retention: {month_one:.2f}%

Weighted retention includes only cohorts with an observable
month-one period.

Observed periods without active customers are zero.
Unavailable future periods remain blank.

![Cohort retention](../outputs/figures/day_03/14_cohort_retention_heatmap.png)

## 5. Revenue-Based Customer Segmentation

Customer tiers use historical total customer revenue.

Thresholds:

- Low value: revenue <= {lower:,.2f}
- Medium value: revenue > {lower:,.2f}
  and <= {upper:,.2f}
- High value: revenue > {upper:,.2f}

Thresholds are calculated at the one-third and two-thirds
revenue quantiles. Displayed thresholds are rounded only
for reporting.

These tiers are separate from the original Superstore
Consumer, Corporate and Home Office segments.

Average order value equals total tier revenue divided
by the number of customer-specific distinct orders.

### Business findings

- Total segmented customers: {len(customers):,}
- High-value customer count: {int(high["customers"]):,}
- High-value revenue: {high["total_revenue"]:,.2f}
- High-value revenue share: {high["revenue_share_pct"]:.2f}%
- High-value average order value: {high["average_order_value"]:,.2f}
- Low-value average order value: {low["average_order_value"]:,.2f}

![Segment profiles](../outputs/figures/day_03/15_customer_segment_profiles.png)

![Regional reach](../outputs/figures/day_03/16_segment_regional_distribution.png)

![Category preferences](../outputs/figures/day_03/17_segment_category_preferences.png)

Regional distribution counts distinct customers within each region.
Customers may purchase in multiple regions, so regional customer
counts are not necessarily additive.

Category preferences measure the share of recorded tier revenue
attributed to each category.

## 6. Validation

| Check | Status |
|---|---|
| Original records preserved | PASS |
| Distinct cohort customers reconciled | PASS |
| Cohort age-zero retention | PASS |
| Future cohort periods masked | PASS |
| Three customer tiers generated | PASS |
| Customer count reconciliation | PASS |
| Segment revenue reconciliation | PASS |
| Category preference reconciliation | PASS |

## 7. Limitations

Customer first purchase means first recorded purchase, not
necessarily the customer's first-ever purchase.

The final observation month has incomplete date coverage.

IQR flags are statistical indicators, not proof of data errors.

Customer segmentation is retrospective and does not predict
future customer lifetime value.

Correlations do not establish causality.

## 8. Conclusion

The analysis identifies transaction characteristics,
historical customer retention and customer revenue concentration.

Final verification requires executed notebooks,
automated tests and inspected visualization files.
"""

    (REPORTS / "day03_customer_analytics_report.md").write_text(
        report,
        encoding="utf-8",
    )


def run_eda(source: Path = SOURCE) -> dict:
    """Execute comprehensive exploratory data analysis."""
    prepare_directories()
    configure_style()

    frame = load_customer_data(source)

    statistics = descriptive_statistics(frame)
    outliers = iqr_analysis(frame)
    correlations = correlation_matrix(frame)

    statistics.to_csv(EXPORTS / "descriptive_statistics.csv")
    outliers.to_csv(EXPORTS / "outlier_analysis.csv", index=False)
    correlations.to_csv(EXPORTS / "correlation_matrix.csv")

    plot_distributions(frame)
    plot_regional_boxplots(frame)
    plot_correlation(correlations)

    return {
        "records": len(frame),
        "revenue": float(frame["sales"].sum()),
        "profit": float(frame["profit"].sum()),
        "numerical_features": len(NUMERICAL_COLUMNS),
        "records_removed": 0,
        "negative_profit_records": int((frame["profit"] < 0).sum()),
        "eda_charts": 3,
    }


def run_customer_analytics(source: Path = SOURCE) -> dict:
    """Execute cohort retention and revenue-based segmentation."""
    prepare_directories()
    configure_style()

    frame = load_customer_data(source)

    counts, retention = cohort_retention(frame)

    customers, lower, upper = segment_customers(frame)

    profiles, regional, preferences = build_segment_profiles(
        frame,
        customers,
    )

    counts.to_csv(EXPORTS / "cohort_customer_counts.csv")
    retention.to_csv(EXPORTS / "cohort_retention.csv")
    customers.to_csv(EXPORTS / "customer_segments.csv")
    profiles.to_csv(EXPORTS / "segment_profiles.csv")

    regional.to_csv(EXPORTS / "segment_regional_distribution.csv")

    preferences.to_csv(EXPORTS / "segment_category_preferences.csv")

    plot_cohort_retention(retention)
    plot_segment_profiles(profiles)
    plot_segment_distribution(regional)
    plot_category_preferences(preferences)

    create_report(
        frame,
        iqr_analysis(frame),
        correlation_matrix(frame),
        counts,
        retention,
        customers,
        profiles,
        lower,
        upper,
    )

    return {
        "customers": len(customers),
        "cohorts": len(retention),
        "tiers": len(profiles),
        "segmented_revenue": float(profiles["total_revenue"].sum()),
        "low_threshold": lower,
        "high_threshold": upper,
        "high_value_revenue_share": float(
            profiles.loc["High value", "revenue_share_pct"]
        ),
        "customer_charts": 4,
    }


if __name__ == "__main__":
    print("W2D3T1:", run_eda())
    print("W2D3T2:", run_customer_analytics())
