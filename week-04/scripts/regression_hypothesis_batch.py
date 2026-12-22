"""Week 4 regression and business hypothesis testing."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.oneway import anova_oneway
from statsmodels.stats.stattools import durbin_watson

from scripts.data_preparation import load_data
from scripts.statistical_batch import (
    create_notebook,
    monthly_revenue,
)

WEEK = Path(__file__).resolve().parents[1]
EXPORTS = WEEK / "outputs" / "exports"
FIGURES = WEEK / "outputs" / "figures"
REPORTS = WEEK / "reports"

ALPHA = 0.05
HIGH_DISCOUNT = 0.20
PEAK_MONTHS = (11, 12)


def section(title: str) -> None:
    """Print an execution heading."""

    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def prepare_orders(frame: pd.DataFrame) -> pd.DataFrame:
    """Aggregate transaction lines into individual business orders."""

    grouped = frame.groupby("order_id")

    for column in ["customer_id", "region", "order_date"]:
        if grouped[column].nunique().max() != 1:
            raise ValueError(f"An order contains multiple values for {column}.")

    orders = grouped.agg(
        revenue=("revenue", "sum"),
        profit=("profit", "sum"),
        discount=("discount", "mean"),
        quantity=("quantity", "sum"),
        customer_id=("customer_id", "first"),
        region=("region", "first"),
        order_date=("order_date", "first"),
    ).reset_index()

    if len(orders) != 5009:
        raise ValueError("Order count reconciliation failed.")

    if not np.isclose(
        orders["revenue"].sum(),
        frame["revenue"].sum(),
        atol=0.01,
        rtol=0,
    ):
        raise ValueError("Order revenue reconciliation failed.")

    return orders


def prepare_monthly_regression(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Create consistent monthly revenue and discount observations."""

    orders = prepare_orders(frame)

    revenue = monthly_revenue(frame)

    discount = orders.set_index("order_date")["discount"].resample("MS").mean()

    result = pd.DataFrame(
        {
            "revenue": revenue,
            "discount": discount,
        }
    ).reset_index(names="date")

    result["month_index"] = np.arange(len(result))

    if len(result) != 48:
        raise ValueError("Expected 48 monthly observations.")

    if result.isna().any().any():
        raise ValueError("Missing monthly regression observations.")

    return result


def regression_metrics(
    name: str,
    model,
) -> dict:
    """Calculate regression fit and residual diagnostics."""

    residuals = np.asarray(model.resid)

    shapiro = stats.shapiro(residuals)

    bp_stat, bp_p, _, _ = het_breuschpagan(
        residuals,
        model.model.exog,
    )

    return {
        "model": name,
        "observations": int(model.nobs),
        "r_squared": model.rsquared,
        "adjusted_r_squared": model.rsquared_adj,
        "in_sample_rmse": np.sqrt(np.mean(residuals**2)),
        "in_sample_mae": np.mean(np.abs(residuals)),
        "durbin_watson": durbin_watson(residuals),
        "shapiro_statistic": shapiro.statistic,
        "shapiro_p_value": shapiro.pvalue,
        "breusch_pagan_statistic": bp_stat,
        "breusch_pagan_p_value": bp_p,
    }


def regression_coefficients(
    name: str,
    model,
) -> pd.DataFrame:
    """Extract coefficient estimates and robust confidence intervals."""

    confidence = model.conf_int(alpha=ALPHA)

    return pd.DataFrame(
        {
            "model": name,
            "coefficient": model.params.index,
            "estimate": model.params.to_numpy(),
            "standard_error": model.bse.to_numpy(),
            "t_statistic": model.tvalues.to_numpy(),
            "p_value": model.pvalues.to_numpy(),
            "lower_95": confidence.iloc[:, 0].to_numpy(),
            "upper_95": confidence.iloc[:, 1].to_numpy(),
        }
    )


def execute_regression() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Execute monthly OLS regression and create diagnostic charts."""

    frame = load_data()
    data = prepare_monthly_regression(frame)

    # HAC robust covariance allows for potential monthly
    # heteroskedasticity and serial dependence.
    trend_model = ols(
        "revenue ~ month_index",
        data=data,
    ).fit(
        cov_type="HAC",
        cov_kwds={"maxlags": 6},
        use_t=True,
    )

    discount_model = ols(
        "revenue ~ discount",
        data=data,
    ).fit(
        cov_type="HAC",
        cov_kwds={"maxlags": 6},
        use_t=True,
    )

    models = {
        "Monthly revenue trend": trend_model,
        "Revenue versus discount": discount_model,
    }

    metrics = pd.DataFrame(
        [regression_metrics(name, model) for name, model in models.items()]
    )

    coefficients = pd.concat(
        [regression_coefficients(name, model) for name, model in models.items()],
        ignore_index=True,
    )

    data["trend_fitted_revenue"] = trend_model.fittedvalues
    data["discount_fitted_revenue"] = discount_model.fittedvalues

    data["trend_residual"] = trend_model.resid
    data["discount_residual"] = discount_model.resid

    data.to_csv(
        EXPORTS / "05_regression_monthly_data.csv",
        index=False,
    )

    metrics.to_csv(
        EXPORTS / "05_regression_metrics.csv",
        index=False,
    )

    coefficients.to_csv(
        EXPORTS / "05_regression_coefficients.csv",
        index=False,
    )

    fig, axes = plt.subplots(1, 2, figsize=(15, 6))

    axes[0].scatter(
        data["month_index"],
        data["revenue"],
        color="#2563EB",
        alpha=0.75,
        label="Observed revenue",
    )

    axes[0].plot(
        data["month_index"],
        trend_model.fittedvalues,
        color="#EA580C",
        linewidth=2,
        label="OLS trend",
    )

    axes[0].set(
        title="Monthly Revenue Trend",
        xlabel="Month index",
        ylabel="Revenue (USD)",
    )

    ordered = data.sort_values("discount")

    axes[1].scatter(
        data["discount"] * 100,
        data["revenue"],
        color="#0D9488",
        alpha=0.75,
        label="Observed revenue",
    )

    axes[1].plot(
        ordered["discount"] * 100,
        discount_model.predict(ordered),
        color="#EA580C",
        linewidth=2,
        label="OLS fitted line",
    )

    axes[1].set(
        title="Monthly Revenue versus Average Discount",
        xlabel="Average order discount (%)",
        ylabel="Revenue (USD)",
    )

    for ax in axes:
        ax.legend()
        ax.grid(alpha=0.2)

    fig.tight_layout()

    fig.savefig(
        FIGURES / "05_regression_comparison.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(13, 10))

    for row, (name, model) in enumerate(models.items()):
        axes[row, 0].scatter(
            model.fittedvalues,
            model.resid,
            color="#2563EB",
            alpha=0.75,
        )

        axes[row, 0].axhline(
            0,
            linestyle="--",
            color="#EA580C",
        )

        axes[row, 0].set(
            title=f"{name}: Residuals versus Fitted",
            xlabel="Fitted revenue (USD)",
            ylabel="Residual (USD)",
        )

        stats.probplot(
            model.resid,
            dist="norm",
            plot=axes[row, 1],
        )

        axes[row, 1].set_title(f"{name}: Residual Q-Q Plot")

    fig.tight_layout()

    fig.savefig(
        FIGURES / "05_regression_residual_diagnostics.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    return coefficients, metrics


def welch_test(
    name: str,
    first: np.ndarray,
    second: np.ndarray,
    group_a: str,
    group_b: str,
) -> dict:
    """Perform a two-sided Welch t-test with an effect size."""

    first = np.asarray(first, dtype=float)
    second = np.asarray(second, dtype=float)

    if min(len(first), len(second)) < 2:
        raise ValueError("Insufficient group observations.")

    result = stats.ttest_ind(
        first,
        second,
        equal_var=False,
    )

    confidence = result.confidence_interval(confidence_level=0.95)

    pooled_variance = (
        (len(first) - 1) * first.var(ddof=1) + (len(second) - 1) * second.var(ddof=1)
    ) / (len(first) + len(second) - 2)

    effect = (first.mean() - second.mean()) / np.sqrt(pooled_variance)

    levene = stats.levene(
        first,
        second,
        center="median",
    )

    return {
        "test": name,
        "group_a": group_a,
        "group_b": group_b,
        "n_a": len(first),
        "n_b": len(second),
        "mean_a": first.mean(),
        "mean_b": second.mean(),
        "mean_difference": first.mean() - second.mean(),
        "statistic": result.statistic,
        "df": result.df,
        "p_value": result.pvalue,
        "effect_size": effect,
        "effect_measure": "Cohen d",
        "lower_95": confidence.low,
        "upper_95": confidence.high,
        "levene_p_value": levene.pvalue,
    }


def discount_hypothesis(
    frame: pd.DataFrame,
    orders: pd.DataFrame,
) -> list[dict]:
    """Test product-level discount associations and order sensitivity."""

    products = frame.groupby("product_id").agg(
        revenue=("revenue", "sum"),
        discount=("discount", "mean"),
    )

    high = products.loc[
        products["discount"] >= HIGH_DISCOUNT,
        "revenue",
    ]

    low = products.loc[
        products["discount"] < HIGH_DISCOUNT,
        "revenue",
    ]

    primary = welch_test(
        "Product discount and revenue",
        high.to_numpy(),
        low.to_numpy(),
        "Average discount >= 20%",
        "Average discount < 20%",
    )

    primary["analysis_role"] = "Primary"

    high_orders = orders.loc[
        orders["discount"] >= HIGH_DISCOUNT,
        "revenue",
    ]

    low_orders = orders.loc[
        orders["discount"] < HIGH_DISCOUNT,
        "revenue",
    ]

    sensitivity = welch_test(
        "Order discount sensitivity",
        high_orders.to_numpy(),
        low_orders.to_numpy(),
        "Average order discount >= 20%",
        "Average order discount < 20%",
    )

    sensitivity["analysis_role"] = "Sensitivity"

    return [primary, sensitivity]


def regional_hypothesis(
    orders: pd.DataFrame,
) -> tuple[list[dict], pd.DataFrame]:
    """Compare order revenue across regions using ANOVA."""

    regional = (
        orders.groupby("region")["revenue"]
        .agg(
            observations="count",
            mean_revenue="mean",
            median_revenue="median",
            standard_deviation="std",
            total_revenue="sum",
        )
        .reset_index()
    )

    groups = [group["revenue"].to_numpy() for _, group in orders.groupby("region")]

    if len(groups) != 4:
        raise ValueError("Expected exactly four regions.")

    classic = stats.f_oneway(*groups)

    welch = anova_oneway(
        groups,
        use_var="unequal",
    )

    levene = stats.levene(
        *groups,
        center="median",
    )

    all_values = orders["revenue"].to_numpy()
    grand_mean = all_values.mean()

    between = sum(len(group) * (group.mean() - grand_mean) ** 2 for group in groups)

    total = np.sum((all_values - grand_mean) ** 2)

    eta_squared = between / total

    classic_record = {
        "test": "Regional classical ANOVA",
        "statistic": classic.statistic,
        "df_num": len(groups) - 1,
        "df_den": len(all_values) - len(groups),
        "p_value": classic.pvalue,
        "effect_size": eta_squared,
        "effect_measure": "Eta squared",
        "levene_p_value": levene.pvalue,
        "analysis_role": "Sensitivity",
    }

    welch_record = {
        "test": "Regional Welch ANOVA",
        "statistic": welch.statistic,
        "df_num": welch.df[0],
        "df_den": welch.df[1],
        "p_value": welch.pvalue,
        "effect_size": eta_squared,
        "effect_measure": "Descriptive eta squared",
        "levene_p_value": levene.pvalue,
        "analysis_role": "Primary",
    }

    # Additional sensitivity analysis accounts for recurrent
    # customers contributing multiple orders.
    clustered = ols(
        "revenue ~ C(region)",
        data=orders,
    ).fit(
        cov_type="cluster",
        cov_kwds={
            "groups": orders["customer_id"],
        },
        use_t=True,
    )

    restrictions = np.eye(len(clustered.params))[1:]

    cluster_test = clustered.f_test(restrictions)

    cluster_record = {
        "test": "Regional customer-cluster sensitivity",
        "statistic": float(np.asarray(cluster_test.fvalue).squeeze()),
        "df_num": cluster_test.df_num,
        "df_den": cluster_test.df_denom,
        "p_value": float(np.asarray(cluster_test.pvalue).squeeze()),
        "analysis_role": "Sensitivity",
    }

    return [
        classic_record,
        welch_record,
        cluster_record,
    ], regional


def peak_hypothesis(
    monthly: pd.Series,
) -> list[dict]:
    """Compare November-December with other calendar months."""

    peak_mask = monthly.index.month.isin(PEAK_MONTHS)

    peak = monthly[peak_mask]
    off_peak = monthly[~peak_mask]

    primary = welch_test(
        "Peak versus off-peak revenue",
        peak.to_numpy(),
        off_peak.to_numpy(),
        "November-December",
        "January-October",
    )

    primary["analysis_role"] = "Primary"

    data = pd.DataFrame(
        {
            "revenue": monthly.to_numpy(),
            "year": monthly.index.year,
            "peak": peak_mask,
        }
    )

    paired = data.groupby(["year", "peak"])["revenue"].mean().unstack()

    differences = (paired[True] - paired[False]).to_numpy()

    result = stats.ttest_1samp(
        differences,
        popmean=0,
    )

    confidence = result.confidence_interval()

    sensitivity = {
        "test": "Within-year peak sensitivity",
        "group_a": "November-December",
        "group_b": "January-October",
        "n_a": len(differences),
        "n_b": len(differences),
        "mean_difference": differences.mean(),
        "statistic": result.statistic,
        "df": result.df,
        "p_value": result.pvalue,
        "effect_size": (differences.mean() / differences.std(ddof=1)),
        "effect_measure": "Paired Cohen dz",
        "lower_95": confidence.low,
        "upper_95": confidence.high,
        "analysis_role": "Sensitivity",
    }

    return [primary, sensitivity]


def category_region_hypothesis(
    frame: pd.DataFrame,
    orders: pd.DataFrame,
) -> tuple[dict, pd.DataFrame]:
    """Test dominant order category against business region."""

    category_revenue = frame.groupby(
        ["order_id", "category"],
        as_index=False,
    )["revenue"].sum()

    # Assign one dominant category per order.
    # Alphabetical category order breaks exact revenue ties.
    dominant = category_revenue.sort_values(
        ["revenue", "category"],
        ascending=[False, True],
    ).drop_duplicates("order_id")

    joined = orders[["order_id", "region"]].merge(
        dominant[["order_id", "category"]],
        on="order_id",
        validate="one_to_one",
    )

    contingency = pd.crosstab(
        joined["category"],
        joined["region"],
    )

    if contingency.to_numpy().sum() != len(orders):
        raise ValueError("Contingency reconciliation failed.")

    chi2, p_value, dof, expected = stats.chi2_contingency(contingency)

    count = contingency.to_numpy().sum()

    cramers_v = np.sqrt(
        chi2
        / (
            count
            * min(
                contingency.shape[0] - 1,
                contingency.shape[1] - 1,
            )
        )
    )

    result = {
        "test": "Category-region purchase association",
        "statistic": chi2,
        "df": dof,
        "p_value": p_value,
        "effect_size": cramers_v,
        "effect_measure": "Cramer V",
        "minimum_expected_count": expected.min(),
        "cells_expected_below_5": int((expected < 5).sum()),
        "analysis_role": "Primary",
    }

    return result, contingency


def apply_multiple_testing(
    results: pd.DataFrame,
) -> pd.DataFrame:
    """Adjust the four primary hypothesis tests using Holm correction."""

    results = results.copy()

    primary = results["analysis_role"] == "Primary"

    if primary.sum() != 4:
        raise ValueError("Expected four primary hypothesis tests.")

    adjusted = multipletests(
        results.loc[primary, "p_value"],
        alpha=ALPHA,
        method="holm",
    )[1]

    results["holm_adjusted_p"] = np.nan

    results.loc[
        primary,
        "holm_adjusted_p",
    ] = adjusted

    decision_p = results["holm_adjusted_p"].fillna(results["p_value"])

    results["decision"] = np.where(
        decision_p < ALPHA,
        "Reject null hypothesis",
        "Fail to reject null hypothesis",
    )

    return results


def build_dashboard_insights(
    results: pd.DataFrame,
) -> pd.DataFrame:
    """Create data-driven hypothesis insight cards for Power BI."""

    primary = results[results["analysis_role"] == "Primary"]

    hypotheses = {
        "Product discount and revenue": (
            "Mean historical product revenue is equal between the two discount groups."
        ),
        "Regional Welch ANOVA": (
            "Mean historical order revenue is equal across all four regions."
        ),
        "Peak versus off-peak revenue": (
            "Mean monthly revenue is equal between peak and off-peak periods."
        ),
        "Category-region purchase association": (
            "Dominant order category is independent of order region."
        ),
    }

    cards = []

    for _, row in primary.iterrows():
        name = row["test"]
        p_value = row["holm_adjusted_p"]

        if p_value < ALPHA:
            conclusion = "Evidence against the null hypothesis after Holm adjustment."
        else:
            conclusion = (
                "Insufficient evidence to reject the null "
                "after Holm adjustment; equality is not established."
            )

        direction = ""

        if name in {
            "Product discount and revenue",
            "Peak versus off-peak revenue",
        }:
            difference = row["mean_difference"]

            direction = f" Observed group A minus group B: ${difference:,.2f}."

        cards.append(
            {
                "insight": name,
                "null_hypothesis": hypotheses[name],
                "raw_p_value": row["p_value"],
                "adjusted_p_value": p_value,
                "effect_size": row["effect_size"],
                "effect_measure": row["effect_measure"],
                "conclusion": conclusion + direction,
                "limitation": ("Observational analysis; does not establish causation."),
            }
        )

    return pd.DataFrame(cards)


def execute_hypotheses() -> pd.DataFrame:
    """Execute and export all business hypothesis tests."""

    frame = load_data()

    orders = prepare_orders(frame)
    monthly = monthly_revenue(frame)

    records = []

    records.extend(discount_hypothesis(frame, orders))

    regional_records, regional_summary = regional_hypothesis(orders)

    records.extend(regional_records)

    records.extend(peak_hypothesis(monthly))

    chi_square, contingency = category_region_hypothesis(frame, orders)

    records.append(chi_square)

    results = apply_multiple_testing(pd.DataFrame(records))

    results.to_csv(
        EXPORTS / "06_hypothesis_tests.csv",
        index=False,
    )

    regional_summary.to_csv(
        EXPORTS / "06_regional_order_statistics.csv",
        index=False,
    )

    contingency.to_csv(EXPORTS / "07_category_region_contingency.csv")

    insights = build_dashboard_insights(results)

    insights.to_csv(
        EXPORTS / "07_dashboard_hypothesis_insights.csv",
        index=False,
    )

    return results


TEST_SOURCE = '''
"""Tests for regression and hypothesis testing."""

import numpy as np
import pandas as pd

from scripts.data_preparation import load_data
from scripts.regression_hypothesis_batch import (
    apply_multiple_testing,
    category_region_hypothesis,
    prepare_monthly_regression,
    prepare_orders,
    welch_test,
)


def test_order_count():
    orders = prepare_orders(load_data())
    assert len(orders) == 5009


def test_order_revenue():
    frame = load_data()
    orders = prepare_orders(frame)

    assert np.isclose(
        orders["revenue"].sum(),
        frame["revenue"].sum(),
    )


def test_monthly_regression_dimensions():
    result = prepare_monthly_regression(load_data())
    assert len(result) == 48
    assert result["discount"].between(0, 1).all()


def test_welch_difference():
    result = welch_test(
        "Synthetic test",
        np.array([10, 12, 14, 16]),
        np.array([2, 3, 4, 5]),
        "A",
        "B",
    )

    assert result["mean_difference"] > 0
    assert 0 <= result["p_value"] <= 1
    assert result["lower_95"] <= result["upper_95"]


def test_holm_correction():
    frame = pd.DataFrame(
        {
            "p_value": [0.001, 0.02, 0.04, 0.08],
            "analysis_role": ["Primary"] * 4,
        }
    )

    result = apply_multiple_testing(frame)

    assert (
        result["holm_adjusted_p"] >= result["p_value"]
    ).all()


def test_category_region_reconciliation():
    frame = load_data()
    orders = prepare_orders(frame)

    result, contingency = category_region_hypothesis(
        frame,
        orders,
    )

    assert contingency.to_numpy().sum() == 5009
    assert 0 <= result["effect_size"] <= 1
    assert result["p_value"] >= 0
'''


def run_quality_checks() -> None:
    """Generate tests and run Ruff and the complete test suite."""

    test_path = WEEK / "tests" / "test_regression_hypothesis.py"

    test_path.write_text(
        TEST_SOURCE.strip() + "\n",
        encoding="utf-8",
    )

    commands = [
        [
            "ruff",
            "check",
            "--select",
            "I",
            "--fix",
            str(test_path),
        ],
        [
            "ruff",
            "format",
            str(test_path),
        ],
        [
            "ruff",
            "format",
            "--check",
            "scripts",
            "tests",
        ],
        [
            "ruff",
            "check",
            "scripts",
            "tests",
        ],
        [
            "pytest",
            "-q",
            "tests",
        ],
    ]

    for command in commands:
        subprocess.run(
            [sys.executable, "-m", *command],
            cwd=WEEK,
            check=True,
        )


def validate_outputs() -> None:
    """Verify the final analytical batch and update the tracker."""

    required = [
        "notebooks/05_regression_analysis.ipynb",
        "notebooks/06_business_hypothesis_testing.ipynb",
        "notebooks/07_dashboard_insight_validation.ipynb",
        "outputs/figures/05_regression_comparison.png",
        "outputs/figures/05_regression_residual_diagnostics.png",
        "outputs/exports/05_regression_monthly_data.csv",
        "outputs/exports/05_regression_metrics.csv",
        "outputs/exports/05_regression_coefficients.csv",
        "outputs/exports/06_hypothesis_tests.csv",
        "outputs/exports/06_regional_order_statistics.csv",
        "outputs/exports/07_category_region_contingency.csv",
        "outputs/exports/07_dashboard_hypothesis_insights.csv",
    ]

    for relative in required:
        path = WEEK / relative

        if not path.exists() or path.stat().st_size == 0:
            raise RuntimeError(f"Missing artifact: {relative}")

        if path.suffix == ".png":
            if plt.imread(path).size == 0:
                raise ValueError(f"Invalid image: {relative}")

        print(f"[PASS] {relative}")

    metrics = pd.read_csv(EXPORTS / "05_regression_metrics.csv")

    hypotheses = pd.read_csv(EXPORTS / "06_hypothesis_tests.csv")

    insights = pd.read_csv(EXPORTS / "07_dashboard_hypothesis_insights.csv")

    if len(metrics) != 2:
        raise ValueError("Expected two regression models.")

    if not metrics["r_squared"].between(0, 1).all():
        raise ValueError("Invalid regression R-squared.")

    if not hypotheses["p_value"].between(0, 1).all():
        raise ValueError("Invalid hypothesis p-values.")

    if len(hypotheses) != 8:
        raise ValueError("Expected eight hypothesis analyses.")

    if len(insights) != 4:
        raise ValueError("Expected four Power BI insight cards.")

    tracker = WEEK / "docs" / "task_completion_tracker.md"

    statuses = {
        "W4D3T1": "Validated automatically; visual review pending",
        "W4D4T1": "Python validated; Power BI and visual review pending",
        "W4D4T2": "Python validated; Power BI and visual review pending",
    }

    lines = []

    for line in tracker.read_text(encoding="utf-8").splitlines():
        for task, status in statuses.items():
            if line.startswith(f"| {task} |"):
                parts = line.split("|")
                parts[3] = f" {status} "
                line = "|".join(parts)
                break

        lines.append(line)

    tracker.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    validation = {
        "tasks": [
            "W4D3T1",
            "W4D4T1",
            "W4D4T2",
        ],
        "artifact_validation": "PASS",
        "validated_artifacts": len(required),
        "regression_models": 2,
        "hypothesis_analyses": len(hypotheses),
        "primary_hypothesis_tests": 4,
        "dashboard_insights": len(insights),
        "ruff": "PASS",
        "pytest": "PASS",
        "notebook_execution": "PASS",
        "powerbi_integration": "PENDING",
        "visual_review": "PENDING",
    }

    (REPORTS / "regression_hypothesis_validation.json").write_text(
        json.dumps(validation, indent=4),
        encoding="utf-8",
    )


def main() -> None:
    """Execute the complete regression and hypothesis analysis batch."""

    section("W4D3T1 - REGRESSION ANALYSIS")

    create_notebook(
        filename="05_regression_analysis.ipynb",
        title="Business Revenue Regression Analysis",
        introduction=(
            "Fit two monthly OLS regression models: "
            "revenue versus month index and revenue versus discount. "
            "Discount is calculated first as the mean transaction-line "
            "discount within each order, and then averaged across "
            "orders in each month."
        ),
        function_code=(
            "from scripts.regression_hypothesis_batch import "
            "execute_regression\n"
            "coefficients, metrics = execute_regression()\n"
            "display(coefficients.round(4))\n"
            "display(metrics.round(4))"
        ),
        chart_names=[
            "05_regression_comparison.png",
            "05_regression_residual_diagnostics.png",
        ],
        limitations=(
            "- Models use consistent monthly observations.\n"
            "- HAC standard errors address potential heteroskedasticity "
            "and serial dependence, but are approximate with 48 months.\n"
            "- Discount coefficients describe associations, not "
            "causal effects.\n"
            "- Discount is expressed as a fraction; divide its "
            "coefficient by 100 for a one-percentage-point change.\n"
            "- MAE and RMSE measure in-sample fit, not out-of-sample "
            "forecasting performance.\n"
            "- Shapiro-Wilk and Breusch-Pagan p-values are exploratory "
            "because monthly observations may be dependent.\n"
            "- The regression models do not explicitly control for "
            "seasonality, product mix or historical sales exposure."
        ),
    )

    section("W4D4T1 - BUSINESS HYPOTHESIS TESTING")

    create_notebook(
        filename="06_business_hypothesis_testing.ipynb",
        title="Statistical Validation of Business Assumptions",
        introduction=(
            "Test discount-revenue associations and regional revenue "
            "differences using two-sided Welch t-tests and ANOVA. "
            "The discount threshold is fixed at 20 percent before "
            "testing. Significance level is 0.05."
        ),
        function_code=(
            "from scripts.regression_hypothesis_batch import "
            "execute_hypotheses\n"
            "results = execute_hypotheses()\n"
            "display(results.iloc[:5].round(4))"
        ),
        chart_names=[],
        limitations=(
            "- Discount testing uses products as the primary sampling "
            "unit and orders as sensitivity analysis.\n"
            "- H0: mean product revenue is equal across discount groups; "
            "H1: the means differ.\n"
            "- Regional H0: all four mean order revenues are equal; "
            "H1: at least one differs.\n"
            "- Welch tests accommodate unequal variances.\n"
            "- Product revenue totals reflect different sales exposure; "
            "discount associations do not identify causal effects.\n"
            "- Repeated customers may introduce dependence between "
            "orders; a customer-cluster sensitivity test is included.\n"
            "- Primary tests are adjusted using Holm's method."
        ),
    )

    section("W4D4T2 - DASHBOARD INSIGHT VALIDATION")

    create_notebook(
        filename="07_dashboard_insight_validation.ipynb",
        title="Statistical Validation of Dashboard Insights",
        introduction=(
            "Compare peak and off-peak monthly revenue, regional "
            "order revenue and dominant order category versus region. "
            "November and December are defined as peak months "
            "before testing."
        ),
        function_code=(
            "import pandas as pd\n"
            "from scripts.regression_hypothesis_batch import "
            "execute_hypotheses\n"
            "results = execute_hypotheses()\n"
            "display(results.iloc[2:].round(4))\n"
            "display(pd.read_csv("
            "'outputs/exports/07_category_region_contingency.csv'))\n"
            "display(pd.read_csv("
            "'outputs/exports/07_dashboard_hypothesis_insights.csv'))"
        ),
        chart_names=[],
        limitations=(
            "- Peak H0: mean monthly revenue is equal between peak "
            "and off-peak periods; H1: means differ.\n"
            "- Monthly observations may be serially dependent. "
            "Within-year paired sensitivity analysis uses only "
            "four yearly observations.\n"
            "- Chi-square H0: dominant order category and region "
            "are independent; H1: they are associated.\n"
            "- Each order receives one dominant category based "
            "on the category with the largest order revenue.\n"
            "- Repeat customers may still violate independence "
            "assumptions for order-level contingency tests.\n"
            "- Four primary tests receive Holm correction.\n"
            "- A non-significant result is not proof of equality.\n"
            "- Statistical significance does not guarantee "
            "practical business significance."
        ),
    )

    section("CODE QUALITY AND AUTOMATED TESTS")

    run_quality_checks()

    section("FINAL ANALYTICAL VALIDATION")

    validate_outputs()

    for filename in [
        "05_regression_metrics.csv",
        "05_regression_coefficients.csv",
        "06_hypothesis_tests.csv",
        "07_dashboard_hypothesis_insights.csv",
    ]:
        section(filename)

        print(pd.read_csv(EXPORTS / filename).round(4).to_string(index=False))

    section("REGRESSION AND HYPOTHESIS BATCH - PASS")

    print("Three notebooks: EXECUTED")
    print("Two regression models: IMPLEMENTED")
    print("Eight hypothesis analyses: EXECUTED")
    print("Four dashboard insight cards: GENERATED")
    print("Automated tests: PASS")
    print("Power BI integration: PENDING")
    print("Visual review: PENDING")


if __name__ == "__main__":
    main()
