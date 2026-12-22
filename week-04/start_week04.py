"""Week 4 environment verification and Day 1 Task 1 automation."""

from __future__ import annotations

import importlib.metadata
import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
WEEK = ROOT / "week-04"

DATA = (
    ROOT
    / "week-02-python-data-analysis"
    / "outputs"
    / "exports"
    / "clean_data.csv"
)

POWERBI = (
    ROOT
    / "week-03-data-visualization-dashboards"
    / "powerbi"
)

PACKAGES = [
    "pandas",
    "numpy",
    "scipy",
    "statsmodels",
    "scikit-learn",
    "matplotlib",
    "seaborn",
    "nbformat",
    "nbclient",
    "ipykernel",
    "pytest",
    "ruff",
]

BASELINE_COMMIT = "f8b1c49f75a31c918f1d7ffd5e9e0c329bcc1b8d"


def section(title: str) -> None:
    """Print a formatted execution heading."""
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def run(command: list[str], cwd: Path = ROOT) -> None:
    """Execute a command and stop if it fails."""
    subprocess.run(command, cwd=cwd, check=True)


def verify_environment() -> dict[str, str]:
    """Check the existing environment without reinstalling packages."""
    section("ENVIRONMENT VERIFICATION")

    print(f"Repository: {ROOT}")
    print(f"Python: {sys.version}")
    print(f"Executable: {sys.executable}")

    if not (ROOT / ".git").exists():
        raise RuntimeError("Git repository not found.")

    if Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        raise RuntimeError("Activate the repository .venv first.")

    versions = {}
    missing = []

    for package in PACKAGES:
        try:
            version = importlib.metadata.version(package)
            versions[package] = version
            print(f"[PASS] {package}: {version}")

        except importlib.metadata.PackageNotFoundError:
            missing.append(package)
            print(f"[MISSING] {package}")

    if missing:
        raise RuntimeError(
            f"Missing packages: {', '.join(missing)}"
        )

    return versions


def verify_repository() -> None:
    """Check Git repository information."""
    section("GIT REPOSITORY VERIFICATION")

    run(["git", "status", "--short"])
    run(["git", "branch", "--show-current"])
    run(["git", "log", "-1", "--oneline"])
    run(["git", "rev-parse", "HEAD"])

    run(
        [
            "git",
            "merge-base",
            "--is-ancestor",
            BASELINE_COMMIT,
            "HEAD",
        ]
    )

    print("[PASS] Previous verified commit is an ancestor of HEAD.")


def verify_powerbi() -> None:
    """Inspect existing Week 3 Power BI project files."""
    section("POWER BI PROJECT VERIFICATION")

    required = [
        POWERBI / "Superstore.pbip",
        POWERBI / "Superstore_Business_Intelligence_Dashboard.pbix",
        POWERBI / "Superstore.Report",
        POWERBI / "Superstore.SemanticModel",
    ]

    for path in required:
        status = "FOUND" if path.exists() else "MISSING"
        print(f"[{status}] {path.name}")

    report_reference = (
        POWERBI
        / "Superstore.Report"
        / "definition.pbir"
    )

    if report_reference.exists():
        print("\nSemantic model reference:")
        print(
            report_reference.read_text(
                encoding="utf-8-sig"
            )
        )

    print(
        "\nPower BI Desktop validation will be performed "
        "during dashboard integration."
    )


def create_structure() -> None:
    """Create the Week 4 repository structure."""
    section("CREATING WEEK 4 STRUCTURE")

    directories = [
        "scripts",
        "notebooks",
        "tests",
        "outputs/figures",
        "outputs/exports",
        "powerbi",
        "reports",
        "screenshots",
        "docs",
    ]

    for directory in directories:
        path = WEEK / directory
        path.mkdir(parents=True, exist_ok=True)
        print(f"[PASS] {directory}")


def write_source(path: Path, content: str) -> None:
    """Write formatted source without overwriting different code."""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--stdin-filename",
            str(path),
            "-",
        ],
        input=content.strip() + "\n",
        capture_output=True,
        text=True,
        check=True,
    )

    formatted = result.stdout

    if path.exists():
        existing = path.read_text(encoding="utf-8")

        if existing != formatted:
            raise RuntimeError(
                f"Existing source differs: {path}. "
                "Review before overwriting."
            )

    path.write_text(formatted, encoding="utf-8")
    print(f"[PASS] {path.relative_to(WEEK)}")


DATA_PREPARATION = '''
"""Validated data preparation for Week 4."""

from pathlib import Path
import re

import numpy as np
import pandas as pd


SOURCE = (
    Path(__file__).resolve().parents[2]
    / "week-02-python-data-analysis"
    / "outputs"
    / "exports"
    / "clean_data.csv"
)


def load_data(path: Path = SOURCE) -> pd.DataFrame:
    """Load data and reconcile the historical business baseline."""

    if not path.exists():
        raise FileNotFoundError(path)

    frame = pd.read_csv(path)

    print("Original columns:", frame.columns.tolist())
    print("Dataset dimensions:", frame.shape)

    if frame.shape != (9994, 21):
        raise ValueError(f"Unexpected dataset shape: {frame.shape}")

    frame.columns = [
        re.sub(
            r"[^a-z0-9]+",
            "_",
            str(column).strip().lower(),
        ).strip("_")
        for column in frame.columns
    ]

    if frame.columns.duplicated().any():
        raise ValueError("Duplicate normalized column names.")

    if "sales" in frame.columns and "revenue" not in frame.columns:
        frame = frame.rename(columns={"sales": "revenue"})

    required = {
        "revenue",
        "profit",
        "quantity",
        "discount",
        "region",
        "order_id",
        "customer_id",
        "product_id",
        "order_date",
    }

    missing = required.difference(frame.columns)

    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    if frame.isna().any().any():
        raise ValueError("Missing values detected.")

    if frame.duplicated().any():
        raise ValueError("Duplicate rows detected.")

    for column in ["revenue", "profit", "quantity", "discount"]:
        frame[column] = pd.to_numeric(
            frame[column],
            errors="raise",
        )

        if not np.isfinite(frame[column]).all():
            raise ValueError(f"Non-finite values in {column}")

    if not frame["discount"].between(0, 1).all():
        raise ValueError("Discount must be expressed as a fraction.")

    if (frame["revenue"] <= 0).any():
        raise ValueError("Nonpositive revenue detected.")

    if (frame["quantity"] <= 0).any():
        raise ValueError("Nonpositive quantity detected.")

    frame["order_date"] = pd.to_datetime(
        frame["order_date"],
        errors="raise",
    )

    months = frame["order_date"].dt.to_period("M")

    calculated = {
        "Revenue": frame["revenue"].sum(),
        "Profit": frame["profit"].sum(),
        "Orders": frame["order_id"].nunique(),
        "Customers": frame["customer_id"].nunique(),
        "Products": frame["product_id"].nunique(),
        "Quantity": frame["quantity"].sum(),
        "Monthly periods": months.nunique(),
        "Regions": frame["region"].nunique(),
    }

    expected = {
        "Revenue": 2297200.86,
        "Profit": 286397.02,
        "Orders": 5009,
        "Customers": 793,
        "Products": 1862,
        "Quantity": 37873,
        "Monthly periods": 48,
        "Regions": 4,
    }

    for metric, benchmark in expected.items():
        tolerance = 0.01 if metric in {"Revenue", "Profit"} else 0

        if not np.isclose(
            calculated[metric],
            benchmark,
            atol=tolerance,
            rtol=0,
        ):
            raise ValueError(
                f"Reconciliation failed for {metric}: "
                f"{calculated[metric]} != {benchmark}"
            )

        print(f"[PASS] {metric}: {calculated[metric]:,.2f}")

    if months.min() != pd.Period("2014-01"):
        raise ValueError("Unexpected start month.")

    if months.max() != pd.Period("2017-12"):
        raise ValueError("Unexpected end month.")

    print("[PASS] Historical dataset reconciliation")

    return frame
'''


DESCRIPTIVE_STATISTICS = '''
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

    result = frame[METRICS].describe(
        percentiles=PERCENTILES
    ).T

    result["median"] = frame[METRICS].median()
    result["skewness"] = frame[METRICS].skew()

    return result


def regional_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Compare descriptive statistics across regions."""

    return pd.concat(
        {
            str(region): summarize(group)
            for region, group in frame.groupby("region")
        },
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

    high_revenue_count = int(
        (revenue > upper_fence).sum()
    )

    zero_discount_count = int(
        (discount == 0).sum()
    )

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

    plot_frame = frame.assign(
        log_revenue=np.log10(frame["revenue"])
    )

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

        filename = (
            directory
            / f"01_revenue_{kind}_by_region.png"
        )

        fig.savefig(
            filename,
            dpi=200,
            bbox_inches="tight",
        )

        plt.close(fig)

        print(f"[PASS] Chart generated: {filename.name}")
'''


UNIT_TESTS = '''
"""Tests for Week 4 descriptive statistics."""

import numpy as np
import pandas as pd

from scripts.data_preparation import load_data
from scripts.descriptive_statistics import (
    anomaly_summary,
    regional_summary,
    summarize,
)


def sample_data() -> pd.DataFrame:
    """Create a deterministic test dataset."""

    return pd.DataFrame(
        {
            "revenue": [10, 20, 30],
            "quantity": [1, 2, 3],
            "discount": [0, 0.1, 0.2],
            "region": ["East", "East", "West"],
        }
    )


def test_mean():
    result = summarize(sample_data())
    assert result.loc["revenue", "mean"] == 20


def test_median():
    result = summarize(sample_data())
    assert result.loc["revenue", "median"] == 20


def test_standard_deviation():
    result = summarize(sample_data())
    assert result.loc["revenue", "std"] == 10


def test_skewness():
    result = summarize(sample_data())
    assert np.isclose(result.loc["revenue", "skewness"], 0)


def test_regional_summary():
    result = regional_summary(sample_data())
    assert len(result) == 6


def test_anomaly_summary():
    result = anomaly_summary(sample_data())
    assert len(result) == 3


def test_actual_dataset():
    frame = load_data()
    assert len(frame) == 9994


def test_actual_revenue_reconciliation():
    frame = load_data()

    assert np.isclose(
        frame["revenue"].sum(),
        2297200.86,
        atol=0.01,
        rtol=0,
    )


def test_actual_regional_statistics():
    frame = load_data()
    result = regional_summary(frame)
    assert len(result) == 12
'''


def generate_modules() -> None:
    """Generate reusable Python modules and automated tests."""
    section("GENERATING PYTHON MODULES")

    init_file = WEEK / "scripts" / "__init__.py"

    if not init_file.exists():
        init_file.touch()

    write_source(
        WEEK / "scripts" / "data_preparation.py",
        DATA_PREPARATION,
    )

    write_source(
        WEEK / "scripts" / "descriptive_statistics.py",
        DESCRIPTIVE_STATISTICS,
    )

    write_source(
        WEEK / "tests" / "test_descriptive_statistics.py",
        UNIT_TESTS,
    )


def create_tracker() -> None:
    """Create the ten-task requirement tracker."""

    tracker = WEEK / "docs" / "task_completion_tracker.md"

    if tracker.exists():
        print("[INFO] Existing task tracker preserved.")
        return

    tracker.write_text(
        """# Week 4 - Task Completion Tracker

| Task | Required deliverable | Status |
|---|---|---|
| W4D1T1 | Descriptive statistics notebook and charts | Pending |
| W4D1T2 | Confidence intervals notebook and Power BI | Pending |
| W4D2T1 | Probability distribution notebook | Pending |
| W4D2T2 | Forecasting notebook and dashboard page | Pending |
| W4D3T1 | OLS regression notebook and charts | Pending |
| W4D3T2 | Power BI native analytics features | Pending |
| W4D4T1 | Business hypothesis testing notebook | Pending |
| W4D4T2 | Dashboard insight validation notebook | Pending |
| W4D5T1 | Final statistical Power BI dashboard | Pending |
| W4D5T2 | README, Loom and GitHub submission | Pending |

## Quality Gates

- Clean coding and Ruff checks
- Professional repository structure
- Statistical and technical validation
- Presentation and documentation

Tasks are marked complete only after evidence verification.
""",
        encoding="utf-8",
    )

    print("[PASS] Task tracker generated.")


def create_requirements(
    versions: dict[str, str],
) -> None:
    """Record currently installed dependency versions."""

    requirements = WEEK / "requirements.txt"

    if not requirements.exists():
        requirements.write_text(
            "\n".join(
                f"{name}=={version}"
                for name, version in sorted(versions.items())
            )
            + "\n",
            encoding="utf-8",
        )

    print("[PASS] Requirements file available.")


def run_quality_checks() -> None:
    """Run formatting, lint checks and automated tests."""
    section("CODE QUALITY AND AUTOMATED TESTING")

    files = [
        "scripts/data_preparation.py",
        "scripts/descriptive_statistics.py",
        "tests/test_descriptive_statistics.py",
    ]

    run(
        [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--check",
            *files,
        ],
        cwd=WEEK,
    )

    run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            *files,
        ],
        cwd=WEEK,
    )

    run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-v",
            "tests/test_descriptive_statistics.py",
        ],
        cwd=WEEK,
    )


def create_and_execute_notebook() -> None:
    """Generate and execute the Day 1 statistical notebook."""

    import nbformat
    from jupyter_client import KernelManager
    from jupyter_client.kernelspec import KernelSpecManager
    from nbclient import NotebookClient

    section("GENERATING AND EXECUTING JUPYTER NOTEBOOK")

    notebook_path = (
        WEEK
        / "notebooks"
        / "01_descriptive_statistics.ipynb"
    )

    if notebook_path.exists():
        raise RuntimeError(
            f"Notebook already exists: {notebook_path}. "
            "Review it before replacing."
        )

    markdown = nbformat.v4.new_markdown_cell
    code = nbformat.v4.new_code_cell

    notebook = nbformat.v4.new_notebook(
        cells=[
            markdown(
                "# Week 4 - Descriptive Statistical Analysis\n\n"
                "## Project: Superstore Business Intelligence\n\n"
                "**Internship:** Cynaris Solutions\n\n"
                "### Objectives\n"
                "- Compute descriptive statistics for business KPIs.\n"
                "- Compare regional revenue distributions.\n"
                "- Identify statistical anomalies.\n\n"
                "The observation unit is a transaction line, "
                "not an independent customer or order."
            ),
            markdown("## 1. Load and validate the dataset"),
            code(
                "from pathlib import Path\n"
                "from IPython.display import display, Image\n"
                "from scripts.data_preparation import load_data\n"
                "from scripts.descriptive_statistics import (\n"
                "    summarize,\n"
                "    regional_summary,\n"
                "    anomaly_summary,\n"
                "    create_charts,\n"
                ")\n\n"
                "data = load_data()\n"
                "display(data.head())"
            ),
            markdown(
                "## 2. Descriptive statistics\n\n"
                "Revenue is measured in USD, quantity in units, "
                "and discount as a fraction."
            ),
            code(
                "overall = summarize(data)\n"
                "display(overall.round(4))\n"
                "overall.to_csv("
                "'outputs/exports/01_descriptive_statistics.csv')"
            ),
            markdown("## 3. Regional statistical comparison"),
            code(
                "regional = regional_summary(data)\n"
                "display(regional.round(4))\n"
                "regional.to_csv("
                "'outputs/exports/01_regional_statistics.csv')"
            ),
            markdown(
                "## 4. Revenue distribution visualizations\n\n"
                "The charts use log10 revenue because the business "
                "data may contain substantially different transaction "
                "values. Boxplot fences are calculated in log space."
            ),
            code(
                "create_charts(data, Path('outputs/figures'))\n\n"
                "for path in sorted(Path('outputs/figures').glob("
                "'01_revenue_*.png')):\n"
                "    display(Image(filename=str(path)))"
            ),
            markdown(
                "## 5. Statistical anomalies and business interpretation\n\n"
                "IQR flags below use untransformed USD revenue. "
                "A statistical anomaly is not necessarily a data error."
            ),
            code(
                "findings = anomaly_summary(data)\n"
                "display(findings)\n"
                "findings.to_csv("
                "'outputs/exports/01_statistical_findings.csv',"
                " index=False)"
            ),
            markdown(
                "## 6. Limitations\n\n"
                "- Results describe historical transaction lines.\n"
                "- Multiple lines may belong to a single order.\n"
                "- These summaries do not establish causality.\n"
                "- Large transactions should be investigated rather "
                "than automatically removed.\n"
                "- Confidence intervals and hypothesis testing "
                "are addressed in subsequent tasks."
            ),
        ],
        metadata={
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            }
        },
    )

    with tempfile.TemporaryDirectory() as directory:
        kernel_directory = Path(directory) / "week04"
        kernel_directory.mkdir()

        kernel_spec = {
            "argv": [
                sys.executable,
                "-m",
                "ipykernel_launcher",
                "-f",
                "{connection_file}",
            ],
            "display_name": "Week 4 Virtual Environment",
            "language": "python",
        }

        (kernel_directory / "kernel.json").write_text(
            json.dumps(kernel_spec),
            encoding="utf-8",
        )

        manager = KernelManager(
            kernel_name="week04",
            kernel_spec_manager=KernelSpecManager(
                kernel_dirs=[directory]
            ),
        )

        client = NotebookClient(
            notebook,
            km=manager,
            timeout=180,
            resources={
                "metadata": {
                    "path": str(WEEK),
                }
            },
        )

        client.execute()

    nbformat.write(notebook, notebook_path)

    print("[PASS] Notebook executed successfully.")
    print(f"[PASS] Notebook saved: {notebook_path.name}")


def validate_outputs() -> None:
    """Check generated notebook, CSV files and PNG files."""

    from matplotlib.image import imread

    section("DELIVERABLE VALIDATION")

    required = [
        WEEK / "notebooks/01_descriptive_statistics.ipynb",
        WEEK / "outputs/figures/01_revenue_box_by_region.png",
        WEEK / "outputs/figures/01_revenue_violin_by_region.png",
        WEEK / "outputs/exports/01_descriptive_statistics.csv",
        WEEK / "outputs/exports/01_regional_statistics.csv",
        WEEK / "outputs/exports/01_statistical_findings.csv",
    ]

    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)

        if path.stat().st_size == 0:
            raise ValueError(f"Empty artifact: {path}")

        if path.suffix == ".png":
            if imread(path).size == 0:
                raise ValueError(f"Invalid image: {path}")

        print(
            f"[PASS] {path.relative_to(WEEK)} "
            f"({path.stat().st_size:,} bytes)"
        )

    tracker = WEEK / "docs" / "task_completion_tracker.md"

    content = tracker.read_text(encoding="utf-8")

    content = content.replace(
        "| W4D1T1 | Descriptive statistics notebook and charts | Pending |",
        "| W4D1T1 | Descriptive statistics notebook and charts | "
        "Validated automatically; visual review pending |",
    )

    tracker.write_text(content, encoding="utf-8")

    report = {
        "task": "W4D1T1",
        "automated_validation": "PASS",
        "required_artifacts": len(required),
        "verified_artifacts": len(required),
        "ruff": "PASS",
        "pytest": "PASS",
        "notebook_execution": "PASS",
        "visual_review": "PENDING",
    }

    report_path = (
        WEEK / "reports" / "w4d1t1_validation.json"
    )

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\nStatistical findings:")
    print(
        (
            WEEK
            / "outputs"
            / "exports"
            / "01_statistical_findings.csv"
        ).read_text(encoding="utf-8")
    )


def main() -> None:
    """Execute the Week 4 Day 1 automation workflow."""

    section("CYNARIS SOLUTIONS - WEEK 4")
    print("Day 1 Task 1: Descriptive Statistical Analysis")

    versions = verify_environment()
    verify_repository()
    verify_powerbi()

    if not DATA.is_file():
        raise FileNotFoundError(DATA)

    print(f"\n[PASS] Dataset found: {DATA}")

    create_structure()
    generate_modules()
    create_tracker()
    create_requirements(versions)
    run_quality_checks()
    create_and_execute_notebook()
    validate_outputs()

    section("DAY 1 TASK 1 AUTOMATED VALIDATION PASS")

    print("Dataset reconciliation: PASS")
    print("Ruff formatting: PASS")
    print("Ruff linting: PASS")
    print("Automated tests: PASS")
    print("Notebook execution: PASS")
    print("Output file validation: PASS")
    print("Visual review: PENDING")
    print("Git commit and push: NOT PERFORMED")


if __name__ == "__main__":
    main()