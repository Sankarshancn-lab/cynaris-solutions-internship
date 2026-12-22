"""Descriptive statistical analysis of Superstore business KPIs."""

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

matplotlib.use("Agg")


METRICS = ["revenue", "quantity", "discount"]

PERCENTILES = [
    0.05,
    0.25,
    0.50,
    0.75,
    0.95,
]


def summarize(frame: pd.DataFrame) -> pd.DataFrame:
    """Compute descriptive statistics for the selected KPIs."""

    result = frame[METRICS].describe(percentiles=PERCENTILES).T

    result["median"] = frame[METRICS].median()
    result["skewness"] = frame[METRICS].skew()

    return result


def regional_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Compare descriptive statistics across regions."""

    return pd.concat(
        {str(region): summarize(group) for region, group in frame.groupby("region")},
        names=["region", "metric"],
    )


def anomaly_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Identify three distribution features requiring investigation."""

    revenue = frame["revenue"]
    discount = frame["discount"]

    q1 = revenue.quantile(0.25)
    q3 = revenue.quantile(0.75)

    iqr = q3 - q1
    upper_fence = q3 + 1.5 * iqr

    high_revenue_count = int((revenue > upper_fence).sum())

    zero_discount_count = int((discount == 0).sum())

    return pd.DataFrame(
        [
            {
                "finding": "High revenue IQR flags",
                "observed_value": high_revenue_count,
                "interpretation": (
                    f"Revenue above ${upper_fence:,.2f}. "
                    "Review high-value transaction lines. "
                    "Statistical flags do not establish data errors."
                ),
            },
            {
                "finding": "Revenue distribution asymmetry",
                "observed_value": revenue.skew(),
                "interpretation": (
                    f"Mean revenue: ${revenue.mean():,.2f}; "
                    f"median revenue: ${revenue.median():,.2f}. "
                    "Median and percentiles provide robust summaries."
                ),
            },
            {
                "finding": "Zero discount concentration",
                "observed_value": zero_discount_count,
                "interpretation": (
                    f"{discount.eq(0).mean():.2%} of transaction "
                    "lines have no discount. This may reflect "
                    "a distinct pricing regime."
                ),
            },
        ]
    )


def create_charts(
    frame: pd.DataFrame,
    directory: Path,
) -> None:
    """Create professional regional boxplots and violin plots."""

    directory.mkdir(parents=True, exist_ok=True)

    sns.set_theme(
        style="whitegrid",
        palette="deep",
    )

    plot_frame = frame.assign(log_revenue=np.log10(frame["revenue"]))

    order = sorted(frame["region"].unique())

    for kind in ["box", "violin"]:
        fig, ax = plt.subplots(figsize=(10, 6))

        if kind == "box":
            sns.boxplot(
                data=plot_frame,
                x="region",
                y="log_revenue",
                order=order,
                color="#2563EB",
                ax=ax,
            )

        else:
            sns.violinplot(
                data=plot_frame,
                x="region",
                y="log_revenue",
                order=order,
                inner="quartile",
                cut=0,
                color="#0D9488",
                ax=ax,
            )

        ax.set_title(
            f"Revenue Distribution by Region - {kind.title()} Plot",
            fontsize=16,
            fontweight="bold",
        )

        ax.set_xlabel("Business Region")
        ax.set_ylabel("Log10 transaction-line revenue (USD)")

        fig.tight_layout()

        filename = directory / f"01_revenue_{kind}_by_region.png"

        fig.savefig(
            filename,
            dpi=200,
            bbox_inches="tight",
        )

        plt.close(fig)

        print(f"[PASS] Chart generated: {filename.name}")
