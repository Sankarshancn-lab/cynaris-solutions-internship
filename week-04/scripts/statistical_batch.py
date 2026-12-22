"""Week 4 statistical inference, distributions and forecasting."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.tsa.arima.model import ARIMA

from scripts.data_preparation import load_data

WEEK = Path(__file__).resolve().parents[1]
EXPORTS = WEEK / "outputs" / "exports"
FIGURES = WEEK / "outputs" / "figures"
NOTEBOOKS = WEEK / "notebooks"
REPORTS = WEEK / "reports"

SEED = 42
BOOTSTRAPS = 5000
CONFIDENCE = 0.95
ALPHA = 1 - CONFIDENCE


def section(title: str) -> None:
    """Print an execution heading."""

    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def monthly_revenue(frame: pd.DataFrame) -> pd.Series:
    """Aggregate validated sales into consecutive monthly totals."""

    monthly = (
        frame.set_index("order_date")["revenue"].resample("MS").sum().astype(float)
    )

    if len(monthly) != 48 or (monthly <= 0).any():
        raise ValueError("Invalid monthly revenue series.")

    if not np.isclose(
        monthly.sum(),
        frame["revenue"].sum(),
        atol=0.01,
        rtol=0,
    ):
        raise ValueError("Monthly revenue reconciliation failed.")

    return monthly


def percentile_interval(
    samples: np.ndarray,
) -> tuple[float, float]:
    """Calculate a central 95 percent percentile interval."""

    lower, upper = np.quantile(
        samples,
        [ALPHA / 2, 1 - ALPHA / 2],
    )

    return float(lower), float(upper)


def block_bootstrap_means(
    values: np.ndarray,
    block_size: int = 12,
    repetitions: int = BOOTSTRAPS,
    seed: int = SEED,
) -> np.ndarray:
    """Circular moving-block bootstrap for a time-series mean."""

    values = np.asarray(values, dtype=float)

    if values.ndim != 1:
        raise ValueError("Expected a one-dimensional series.")

    if not np.isfinite(values).all():
        raise ValueError("Non-finite bootstrap input.")

    if not 1 <= block_size <= len(values):
        raise ValueError("Invalid bootstrap block size.")

    if repetitions < 1:
        raise ValueError("Invalid number of bootstrap repetitions.")

    rng = np.random.default_rng(seed)

    blocks_needed = int(np.ceil(len(values) / block_size))

    starts = rng.integers(
        0,
        len(values),
        size=(repetitions, blocks_needed),
    )

    offsets = np.arange(block_size)

    indices = (starts[:, :, None] + offsets) % len(values)

    indices = indices.reshape(repetitions, -1)
    indices = indices[:, : len(values)]

    return values[indices].mean(axis=1)


def interval_record(
    metric: str,
    estimate: float,
    samples: np.ndarray,
    unit: str,
    method: str,
) -> dict:
    """Create a standardized confidence interval record."""

    lower, upper = percentile_interval(samples)

    return {
        "metric": metric,
        "estimate": estimate,
        "lower_95": lower,
        "upper_95": upper,
        "unit": unit,
        "method": method,
    }


def calculate_confidence_intervals(
    frame: pd.DataFrame,
) -> pd.DataFrame:
    """Estimate order-level and monthly business KPI uncertainty."""

    orders = frame.groupby("order_id").agg(
        revenue=("revenue", "sum"),
        profit=("profit", "sum"),
        quantity=("quantity", "sum"),
    )

    values = orders.to_numpy(dtype=float)

    rng = np.random.default_rng(SEED)

    order_value_samples = []
    margin_samples = []
    quantity_samples = []

    for _ in range(BOOTSTRAPS):
        indices = rng.integers(
            0,
            len(values),
            size=len(values),
        )

        sample = values[indices]

        revenue = sample[:, 0]
        profit = sample[:, 1]
        quantity = sample[:, 2]

        order_value_samples.append(revenue.mean())

        margin_samples.append(profit.sum() / revenue.sum() * 100)

        quantity_samples.append(quantity.mean())

    monthly = monthly_revenue(frame)

    monthly_samples = block_bootstrap_means(
        monthly.to_numpy(),
        block_size=12,
    )

    # Same-month year-over-year log growth.
    # The estimand is historical geometric mean monthly YoY growth.
    log_growth = np.log(monthly / monthly.shift(12)).dropna()

    growth_samples = (
        np.expm1(
            block_bootstrap_means(
                log_growth.to_numpy(),
                block_size=12,
            )
        )
        * 100
    )

    records = [
        interval_record(
            "Average order value",
            orders["revenue"].mean(),
            np.asarray(order_value_samples),
            "USD",
            "Order-level bootstrap",
        ),
        interval_record(
            "Profit margin",
            orders["profit"].sum() / orders["revenue"].sum() * 100,
            np.asarray(margin_samples),
            "%",
            "Order-level ratio bootstrap",
        ),
        interval_record(
            "Average quantity per order",
            orders["quantity"].mean(),
            np.asarray(quantity_samples),
            "units",
            "Order-level bootstrap",
        ),
        interval_record(
            "Average monthly revenue",
            monthly.mean(),
            monthly_samples,
            "USD",
            "12-month circular block bootstrap",
        ),
        interval_record(
            "Geometric mean monthly YoY growth",
            np.expm1(log_growth.mean()) * 100,
            growth_samples,
            "%",
            "12-month circular block bootstrap",
        ),
    ]

    return pd.DataFrame(records)


def build_confidence_band(
    monthly: pd.Series,
) -> pd.DataFrame:
    """Estimate a seasonal linear trend with HAC confidence bands."""

    data = pd.DataFrame(
        {
            "date": monthly.index,
            "revenue": monthly.to_numpy(),
            "month_index": np.arange(len(monthly)),
            "month": monthly.index.month,
        }
    )

    model = ols(
        "revenue ~ month_index + C(month)",
        data=data,
    ).fit(
        cov_type="HAC",
        cov_kwds={"maxlags": 6},
        use_t=True,
    )

    prediction = model.get_prediction(data).summary_frame(alpha=ALPHA)

    return pd.DataFrame(
        {
            "date": data["date"],
            "actual_revenue": data["revenue"],
            "estimated_revenue": prediction["mean"],
            "lower_95": prediction["mean_ci_lower"],
            "upper_95": prediction["mean_ci_upper"],
        }
    )


def execute_confidence_intervals() -> pd.DataFrame:
    """Generate confidence interval tables and trend visualization."""

    frame = load_data()
    monthly = monthly_revenue(frame)

    intervals = calculate_confidence_intervals(frame)
    band = build_confidence_band(monthly)

    intervals.to_csv(
        EXPORTS / "02_kpi_confidence_intervals.csv",
        index=False,
    )

    band.to_csv(
        EXPORTS / "02_monthly_revenue_ci_band.csv",
        index=False,
    )

    fig, ax = plt.subplots(figsize=(13, 6))

    ax.plot(
        band["date"],
        band["actual_revenue"],
        color="#64748B",
        linewidth=1.5,
        label="Actual monthly revenue",
    )

    ax.plot(
        band["date"],
        band["estimated_revenue"],
        color="#2563EB",
        linewidth=2,
        label="Estimated seasonal mean",
    )

    ax.fill_between(
        band["date"],
        band["lower_95"],
        band["upper_95"],
        color="#60A5FA",
        alpha=0.25,
        label="95% confidence interval for mean",
    )

    ax.set(
        title="Monthly Revenue Trend with 95% Confidence Bands",
        xlabel="Month",
        ylabel="Revenue (USD)",
    )

    ax.legend()
    ax.grid(alpha=0.2)

    fig.tight_layout()

    fig.savefig(
        FIGURES / "02_revenue_confidence_band.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    return intervals


def fit_distributions(
    monthly: pd.Series,
) -> pd.DataFrame:
    """Fit normal and lognormal distributions to monthly revenue."""

    values = monthly.to_numpy(dtype=float)

    if (values <= 0).any():
        raise ValueError("Lognormal requires positive values.")

    normal_mean, normal_std = stats.norm.fit(values)

    log_shape, log_location, log_scale = stats.lognorm.fit(values, floc=0)

    normal = stats.norm(
        loc=normal_mean,
        scale=normal_std,
    )

    lognormal = stats.lognorm(
        s=log_shape,
        loc=log_location,
        scale=log_scale,
    )

    records = []

    for name, distribution in [
        ("Normal", normal),
        ("Lognormal", lognormal),
    ]:
        lower, upper = distribution.ppf([ALPHA / 2, 1 - ALPHA / 2])

        log_likelihood = distribution.logpdf(values).sum()

        # Each fitted distribution has two free parameters.
        aic = 4 - 2 * log_likelihood

        records.append(
            {
                "distribution": name,
                "fitted_mean": distribution.mean(),
                "fitted_std": distribution.std(),
                "lower_95": lower,
                "upper_95": upper,
                "aic": aic,
            }
        )

    return pd.DataFrame(records)


def execute_probability_analysis() -> pd.DataFrame:
    """Generate distribution fits, normality tests, PDF and CDF."""

    frame = load_data()
    monthly = monthly_revenue(frame)

    values = monthly.to_numpy(dtype=float)

    normality_results = []

    for label, observations in [
        ("Monthly revenue", values),
        ("Log monthly revenue", np.log(values)),
    ]:
        statistic, p_value = stats.shapiro(observations)

        normality_results.append(
            {
                "series": label,
                "observations": len(observations),
                "shapiro_statistic": statistic,
                "p_value": p_value,
                "alpha": 0.05,
                "decision": (
                    "Reject normality" if p_value < 0.05 else "Fail to reject normality"
                ),
            }
        )

    normality = pd.DataFrame(normality_results)

    fitted = fit_distributions(monthly)

    normality.to_csv(
        EXPORTS / "03_normality_tests.csv",
        index=False,
    )

    fitted.to_csv(
        EXPORTS / "03_distribution_fits.csv",
        index=False,
    )

    mean, std = stats.norm.fit(values)
    shape, location, scale = stats.lognorm.fit(values, floc=0)

    normal = stats.norm(loc=mean, scale=std)

    lognormal = stats.lognorm(
        shape,
        loc=location,
        scale=scale,
    )

    x = np.linspace(
        0,
        max(values.max() * 1.5, lognormal.ppf(0.99)),
        500,
    )

    fig, ax = plt.subplots(figsize=(11, 6))

    ax.hist(
        values,
        bins=12,
        density=True,
        color="#94A3B8",
        alpha=0.5,
        label="Observed monthly revenue",
    )

    ax.plot(
        x,
        normal.pdf(x),
        color="#2563EB",
        label="Normal PDF",
    )

    ax.plot(
        x,
        lognormal.pdf(x),
        color="#0D9488",
        label="Lognormal PDF",
    )

    ax.set(
        title="Monthly Revenue Probability Density",
        xlabel="Monthly revenue (USD)",
        ylabel="Probability density",
    )

    ax.legend()
    fig.tight_layout()

    fig.savefig(
        FIGURES / "03_revenue_probability_density.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 6))

    sorted_values = np.sort(values)

    empirical = np.arange(1, len(values) + 1) / len(values)

    ax.step(
        sorted_values,
        empirical,
        where="post",
        color="#64748B",
        label="Empirical CDF",
    )

    ax.plot(
        x,
        normal.cdf(x),
        color="#2563EB",
        label="Normal CDF",
    )

    ax.plot(
        x,
        lognormal.cdf(x),
        color="#0D9488",
        label="Lognormal CDF",
    )

    ax.set(
        title="Monthly Revenue Cumulative Distribution",
        xlabel="Monthly revenue (USD)",
        ylabel="Cumulative probability",
    )

    ax.legend()
    ax.grid(alpha=0.2)

    fig.tight_layout()

    fig.savefig(
        FIGURES / "03_revenue_cumulative_distribution.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    print("\nSHAPIRO-WILK RESULTS")
    print(normality.to_string(index=False))

    return fitted


def seasonal_features(
    dates: pd.DatetimeIndex,
) -> pd.DataFrame:
    """Generate annual Fourier features using calendar months."""

    angle = 2 * np.pi * (dates.month.to_numpy() - 1) / 12

    return pd.DataFrame(
        {
            "annual_sin": np.sin(angle),
            "annual_cos": np.cos(angle),
        },
        index=dates,
    )


def arima_forecast(
    series: pd.Series,
    horizon: int = 3,
) -> tuple[pd.DataFrame, bool, list[str]]:
    """Fit ARIMA(1,1,1) with drift and annual Fourier features."""

    if horizon < 1:
        raise ValueError("Forecast horizon must be positive.")

    series = series.asfreq("MS")

    if series.isna().any():
        raise ValueError("Monthly time series contains missing periods.")

    future_dates = pd.date_range(
        series.index[-1] + pd.offsets.MonthBegin(1),
        periods=horizon,
        freq="MS",
    )

    # Scale to thousands of USD for numerical stability.
    scaled = series / 1000

    model = ARIMA(
        scaled,
        order=(1, 1, 1),
        trend="t",
        exog=seasonal_features(series.index),
    )

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")

        fitted = model.fit(method_kwargs={"maxiter": 500})

    messages = [str(warning.message) for warning in caught]

    converged = bool(fitted.mle_retvals.get("converged", False))

    prediction = fitted.get_forecast(
        steps=horizon,
        exog=seasonal_features(future_dates),
    ).summary_frame(alpha=ALPHA)

    result = pd.DataFrame(
        {
            "date": future_dates,
            "forecast_revenue": prediction["mean"].to_numpy() * 1000,
            "lower_95": prediction["mean_ci_lower"].to_numpy() * 1000,
            "upper_95": prediction["mean_ci_upper"].to_numpy() * 1000,
        }
    )

    return result, converged, messages


def forecast_backtest(
    monthly: pd.Series,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Evaluate ARIMA against two baselines on the final 12 months."""

    records = []

    # Four expanding-window evaluations of three months each.
    for origin in range(36, 48, 3):
        training = monthly.iloc[:origin]
        testing = monthly.iloc[origin : origin + 3]

        forecasts, converged, messages = arima_forecast(
            training,
            horizon=len(testing),
        )

        print(f"Backtest origin: {training.index[-1].date()} | converged: {converged}")

        models = {
            "ARIMA": forecasts["forecast_revenue"].to_numpy(),
            "Naive": np.repeat(
                training.iloc[-1],
                len(testing),
            ),
            "Seasonal naive": monthly.iloc[
                origin - 12 : origin - 12 + len(testing)
            ].to_numpy(),
        }

        for name, predictions in models.items():
            for horizon, (date, actual, predicted) in enumerate(
                zip(
                    testing.index,
                    testing.to_numpy(),
                    predictions,
                ),
                start=1,
            ):
                records.append(
                    {
                        "training_end": training.index[-1],
                        "date": date,
                        "horizon": horizon,
                        "model": name,
                        "actual": actual,
                        "prediction": predicted,
                        "arima_converged": (converged if name == "ARIMA" else None),
                        "warnings": (" | ".join(messages) if name == "ARIMA" else ""),
                    }
                )

    predictions = pd.DataFrame(records)

    metrics = []

    for name, group in predictions.groupby("model"):
        errors = group["actual"] - group["prediction"]

        metrics.append(
            {
                "model": name,
                "observations": len(group),
                "mae": np.abs(errors).mean(),
                "rmse": np.sqrt(np.mean(errors**2)),
                "mape_percent": (np.abs(errors / group["actual"]).mean() * 100),
            }
        )

    return (
        predictions,
        pd.DataFrame(metrics).sort_values("mae"),
    )


def execute_forecasting() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate forecasts, backtest metrics and forecast visualization."""

    frame = load_data()
    monthly = monthly_revenue(frame)

    predictions, metrics = forecast_backtest(monthly)

    forecast, converged, messages = arima_forecast(
        monthly,
        horizon=3,
    )

    history = pd.DataFrame(
        {
            "date": monthly.index,
            "actual_revenue": monthly.to_numpy(),
            "forecast_revenue": np.nan,
            "lower_95": np.nan,
            "upper_95": np.nan,
            "series_type": "Historical",
        }
    )

    powerbi_forecast = forecast.assign(
        actual_revenue=np.nan,
        series_type="Forecast",
    )

    combined = pd.concat(
        [history, powerbi_forecast],
        ignore_index=True,
    )

    forecast.to_csv(
        EXPORTS / "04_three_month_forecast.csv",
        index=False,
    )

    combined.to_csv(
        EXPORTS / "04_powerbi_forecast.csv",
        index=False,
    )

    predictions.to_csv(
        EXPORTS / "04_forecast_backtest.csv",
        index=False,
    )

    metrics.to_csv(
        EXPORTS / "04_forecast_metrics.csv",
        index=False,
    )

    arima_rows = predictions[predictions["model"] == "ARIMA"]

    all_backtests_converged = bool(arima_rows["arima_converged"].all())

    diagnostics = {
        "model": "ARIMA(1,1,1) with drift and annual Fourier terms",
        "training_observations": len(monthly),
        "forecast_horizon": 3,
        "final_model_converged": converged,
        "all_backtests_converged": all_backtests_converged,
        "final_model_warnings": messages,
        "evaluation_observations_per_model": 12,
        "best_model_by_mae": str(metrics.iloc[0]["model"]),
    }

    (REPORTS / "w4d2t2_forecast_diagnostics.json").write_text(
        json.dumps(diagnostics, indent=4),
        encoding="utf-8",
    )

    fig, ax = plt.subplots(figsize=(13, 6))

    ax.plot(
        monthly.index,
        monthly.values,
        color="#2563EB",
        linewidth=2,
        label="Historical revenue",
    )

    ax.plot(
        forecast["date"],
        forecast["forecast_revenue"],
        color="#EA580C",
        marker="o",
        linestyle="--",
        label="ARIMA forecast",
    )

    ax.fill_between(
        forecast["date"],
        forecast["lower_95"],
        forecast["upper_95"],
        color="#FDBA74",
        alpha=0.4,
        label="95% prediction interval",
    )

    ax.axvline(
        monthly.index[-1],
        color="#64748B",
        linestyle=":",
    )

    ax.set(
        title="Three-Month Revenue Forecast",
        xlabel="Month",
        ylabel="Revenue (USD)",
    )

    ax.legend()
    ax.grid(alpha=0.2)
    fig.tight_layout()

    fig.savefig(
        FIGURES / "04_three_month_revenue_forecast.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

    print("\nFORECAST DIAGNOSTICS")
    print(json.dumps(diagnostics, indent=4))

    return forecast, metrics


def create_notebook(
    filename: str,
    title: str,
    introduction: str,
    function_code: str,
    chart_names: list[str],
    limitations: str,
) -> None:
    """Generate and execute an analytical notebook."""

    import nbformat
    from jupyter_client import KernelManager
    from jupyter_client.kernelspec import KernelSpecManager
    from nbclient import NotebookClient

    markdown = nbformat.v4.new_markdown_cell
    code = nbformat.v4.new_code_cell

    cells = [
        markdown(f"# {title}\n\n{introduction}"),
        code(
            "from pathlib import Path\n"
            "from IPython.display import display, Image\n" + function_code
        ),
    ]

    for chart in chart_names:
        cells.append(code(f"display(Image(filename='outputs/figures/{chart}'))"))

    cells.append(
        markdown("## Statistical assumptions and limitations\n\n" + limitations)
    )

    notebook = nbformat.v4.new_notebook(
        cells=cells,
        metadata={
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
    )

    with tempfile.TemporaryDirectory() as directory:
        kernel_path = Path(directory) / "week04"
        kernel_path.mkdir()

        (kernel_path / "kernel.json").write_text(
            json.dumps(
                {
                    "argv": [
                        sys.executable,
                        "-m",
                        "ipykernel_launcher",
                        "-f",
                        "{connection_file}",
                    ],
                    "display_name": "Week 4 Environment",
                    "language": "python",
                }
            ),
            encoding="utf-8",
        )

        manager = KernelManager(
            kernel_name="week04",
            kernel_spec_manager=KernelSpecManager(kernel_dirs=[directory]),
        )

        NotebookClient(
            notebook,
            km=manager,
            timeout=300,
            resources={
                "metadata": {
                    "path": str(WEEK),
                }
            },
        ).execute()

    nbformat.write(
        notebook,
        NOTEBOOKS / filename,
    )

    print(f"[PASS] Notebook executed: {filename}")


TEST_SOURCE = '''
"""Automated tests for the Week 4 statistical batch."""

import numpy as np
import pandas as pd

from scripts.data_preparation import load_data
from scripts.statistical_batch import (
    block_bootstrap_means,
    build_confidence_band,
    fit_distributions,
    monthly_revenue,
    percentile_interval,
    seasonal_features,
)


def test_percentile_interval():
    lower, upper = percentile_interval(np.arange(100))
    assert lower < upper


def test_bootstrap_reproducibility():
    values = np.arange(1, 49)
    first = block_bootstrap_means(values, repetitions=100)
    second = block_bootstrap_means(values, repetitions=100)
    assert np.array_equal(first, second)


def test_bootstrap_constant_series():
    values = np.repeat(100.0, 48)
    results = block_bootstrap_means(values, repetitions=100)
    assert np.allclose(results, 100.0)


def test_monthly_reconciliation():
    frame = load_data()
    monthly = monthly_revenue(frame)

    assert len(monthly) == 48
    assert np.isclose(
        monthly.sum(),
        frame["revenue"].sum(),
    )


def test_confidence_band():
    monthly = monthly_revenue(load_data())
    result = build_confidence_band(monthly)

    assert len(result) == 48
    assert (result["lower_95"] <= result["upper_95"]).all()


def test_distribution_fits():
    monthly = monthly_revenue(load_data())
    result = fit_distributions(monthly)

    assert len(result) == 2
    assert (result["lower_95"] < result["upper_95"]).all()
    assert np.isfinite(result["aic"]).all()


def test_seasonal_features():
    dates = pd.date_range(
        "2014-01-01",
        periods=24,
        freq="MS",
    )

    result = seasonal_features(dates)

    assert result.shape == (24, 2)
    assert np.allclose(
        result.iloc[:12].to_numpy(),
        result.iloc[12:].to_numpy(),
    )
'''


def run_tests() -> None:
    """Create tests and run all existing Week 4 tests."""

    test_path = WEEK / "tests" / "test_statistical_batch.py"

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


def validate_batch() -> None:
    """Validate generated analytical files and update the tracker."""

    expected = [
        "notebooks/02_confidence_intervals.ipynb",
        "notebooks/03_probability_distributions.ipynb",
        "notebooks/04_revenue_forecasting.ipynb",
        "outputs/figures/02_revenue_confidence_band.png",
        "outputs/figures/03_revenue_probability_density.png",
        "outputs/figures/03_revenue_cumulative_distribution.png",
        "outputs/figures/04_three_month_revenue_forecast.png",
        "outputs/exports/02_kpi_confidence_intervals.csv",
        "outputs/exports/02_monthly_revenue_ci_band.csv",
        "outputs/exports/03_normality_tests.csv",
        "outputs/exports/03_distribution_fits.csv",
        "outputs/exports/04_three_month_forecast.csv",
        "outputs/exports/04_powerbi_forecast.csv",
        "outputs/exports/04_forecast_backtest.csv",
        "outputs/exports/04_forecast_metrics.csv",
        "reports/w4d2t2_forecast_diagnostics.json",
    ]

    for relative in expected:
        path = WEEK / relative

        if not path.exists() or path.stat().st_size == 0:
            raise RuntimeError(f"Missing artifact: {relative}")

        if path.suffix == ".png":
            if plt.imread(path).size == 0:
                raise RuntimeError(f"Invalid image: {relative}")

        print(f"[PASS] {relative}")

    forecast = pd.read_csv(EXPORTS / "04_three_month_forecast.csv")

    backtest = pd.read_csv(EXPORTS / "04_forecast_backtest.csv")

    intervals = pd.read_csv(EXPORTS / "02_kpi_confidence_intervals.csv")

    if len(forecast) != 3:
        raise RuntimeError("Forecast horizon validation failed.")

    forecast_values = forecast[["forecast_revenue", "lower_95", "upper_95"]].to_numpy()

    if not np.isfinite(forecast_values).all():
        raise RuntimeError("Non-finite forecast values.")

    if not (
        (forecast["lower_95"] <= forecast["forecast_revenue"])
        & (forecast["forecast_revenue"] <= forecast["upper_95"])
    ).all():
        raise RuntimeError("Invalid forecast intervals.")

    if len(backtest) != 36:
        raise RuntimeError("Incomplete forecast backtest.")

    if not (
        pd.to_datetime(backtest["training_end"]) < pd.to_datetime(backtest["date"])
    ).all():
        raise RuntimeError("Chronological validation failed.")

    if len(intervals) != 5:
        raise RuntimeError("Missing KPI confidence intervals.")

    diagnostics = json.loads(
        (REPORTS / "w4d2t2_forecast_diagnostics.json").read_text(encoding="utf-8")
    )

    forecast_status = (
        "Python validated; Power BI and visual review pending"
        if diagnostics["final_model_converged"]
        and diagnostics["all_backtests_converged"]
        else "Implemented; convergence review and Power BI pending"
    )

    tracker = WEEK / "docs" / "task_completion_tracker.md"

    text = tracker.read_text(encoding="utf-8")

    replacements = {
        "W4D1T2": "Python validated; Power BI and visual review pending",
        "W4D2T1": "Validated automatically; visual review pending",
        "W4D2T2": forecast_status,
    }

    lines = []

    for line in text.splitlines():
        for task, status in replacements.items():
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

    summary = {
        "tasks": ["W4D1T2", "W4D2T1", "W4D2T2"],
        "artifact_validation": "PASS",
        "validated_artifacts": len(expected),
        "automated_tests": "PASS",
        "notebook_execution": "PASS",
        "forecast_convergence": forecast_status,
        "powerbi_integration": "PENDING",
        "visual_review": "PENDING",
    }

    (REPORTS / "statistical_batch_validation.json").write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8",
    )


def main() -> None:
    """Execute the complete three-task statistical batch."""

    section("WEEK 4 - STATISTICAL ANALYSIS BATCH")

    for directory in [
        EXPORTS,
        FIGURES,
        NOTEBOOKS,
        REPORTS,
    ]:
        directory.mkdir(parents=True, exist_ok=True)

    section("W4D1T2 - CONFIDENCE INTERVALS")

    create_notebook(
        filename="02_confidence_intervals.ipynb",
        title="Confidence Intervals for Business KPIs",
        introduction=(
            "Estimate uncertainty for average order value, profit "
            "margin, order quantity, average monthly revenue and "
            "historical geometric mean monthly YoY growth."
        ),
        function_code=(
            "from scripts.statistical_batch import "
            "execute_confidence_intervals\n"
            "results = execute_confidence_intervals()\n"
            "display(results.round(4))"
        ),
        chart_names=[
            "02_revenue_confidence_band.png",
        ],
        limitations=(
            "- Historical dataset totals are exact observed totals.\n"
            "- Order bootstrap assumes approximately independent "
            "orders; recurring customers may introduce dependence.\n"
            "- Monthly block bootstrap uses 12-month blocks, "
            "with only 48 historical observations.\n"
            "- Monthly revenue growth estimation uses 36 overlapping "
            "year-over-year comparisons and is exploratory.\n"
            "- Circular bootstrap assumes approximate stationarity; "
            "trend may reduce interval reliability.\n"
            "- HAC confidence bands describe estimated mean revenue, "
            "not individual future revenue observations."
        ),
    )

    section("W4D2T1 - PROBABILITY DISTRIBUTIONS")

    create_notebook(
        filename="03_probability_distributions.ipynb",
        title="Probability Distributions for Revenue",
        introduction=(
            "Fit normal and lognormal revenue distributions, "
            "perform Shapiro-Wilk tests and compare PDF and CDF plots."
        ),
        function_code=(
            "import pandas as pd\n"
            "from scripts.statistical_batch import "
            "execute_probability_analysis\n"
            "results = execute_probability_analysis()\n"
            "display(results.round(4))\n"
            "display(pd.read_csv("
            "'outputs/exports/03_normality_tests.csv'))"
        ),
        chart_names=[
            "03_revenue_probability_density.png",
            "03_revenue_cumulative_distribution.png",
        ],
        limitations=(
            "- Shapiro-Wilk assumes independent observations; "
            "monthly serial dependence limits interpretation.\n"
            "- Failure to reject normality does not prove normality.\n"
            "- Fitted 95% distribution intervals are approximate "
            "marginal next-month ranges under exchangeability.\n"
            "- They ignore trend, seasonality and parameter uncertainty.\n"
            "- The separate ARIMA forecasting task provides a "
            "time-series-based conditional forecast."
        ),
    )

    section("W4D2T2 - ARIMA REVENUE FORECASTING")

    create_notebook(
        filename="04_revenue_forecasting.ipynb",
        title="Three-Month Revenue Forecasting",
        introduction=(
            "Fit ARIMA(1,1,1) with deterministic drift and annual "
            "Fourier features. Compare against naive and seasonal "
            "naive baselines using chronological backtesting."
        ),
        function_code=(
            "from scripts.statistical_batch import "
            "execute_forecasting\n"
            "forecast, metrics = execute_forecasting()\n"
            "display(forecast.round(2))\n"
            "display(metrics.round(4))"
        ),
        chart_names=[
            "04_three_month_revenue_forecast.png",
        ],
        limitations=(
            "- Only 48 months of historical data are available.\n"
            "- Backtesting uses four expanding training windows "
            "and three-month forecast horizons.\n"
            "- Model parameters are estimated without future observations.\n"
            "- Forecast intervals are conditional on the fitted model.\n"
            "- Forecasts refer to January-March 2018, immediately "
            "after the historical dataset, not current calendar months.\n"
            "- Model superiority must be supported by actual metrics.\n"
            "- Any convergence warnings require review."
        ),
    )

    section("AUTOMATED TESTING")

    run_tests()

    section("FINAL ARTIFACT VALIDATION")

    validate_batch()

    for filename in [
        "02_kpi_confidence_intervals.csv",
        "03_normality_tests.csv",
        "03_distribution_fits.csv",
        "04_three_month_forecast.csv",
        "04_forecast_metrics.csv",
    ]:
        section(filename)
        print(pd.read_csv(EXPORTS / filename).round(4).to_string(index=False))

    section("STATISTICAL BATCH AUTOMATED VALIDATION PASS")

    print("Three notebooks: EXECUTED")
    print("Four charts: GENERATED")
    print("Eight analytical CSV files: GENERATED")
    print("Automated testing: PASS")
    print("Power BI integration: PENDING")
    print("Visual review: PENDING")


if __name__ == "__main__":
    main()
