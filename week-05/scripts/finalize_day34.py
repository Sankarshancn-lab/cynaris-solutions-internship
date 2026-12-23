"""Week 5 Days 3 and 4 validation and Day 5 dataset preparation."""

from __future__ import annotations

import hashlib
import itertools
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

WEEK = Path(__file__).resolve().parents[1]
ROOT = WEEK.parent

BENCH = WEEK / "outputs" / "benchmarks"
EXPORTS = WEEK / "outputs" / "exports"
REPORTS = WEEK / "reports"
DOCS = WEEK / "docs"
NOTEBOOKS = WEEK / "notebooks"

SOURCE = (
    ROOT / "week-02-python-data-analysis" / "outputs" / "exports" / "clean_data.csv"
)

NSE = ROOT / "data" / "raw" / "nse500" / "ind_nifty500list.csv"

SIZES = [100000, 500000, 1000000]

MODES = ["compute", "csv", "parquet"]

ENGINES = [
    "Pandas",
    "DuckDB",
    "Polars eager",
    "Polars lazy",
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path: Path, payload: dict) -> None:
    path.write_text(
        json.dumps(payload, indent=4, allow_nan=False),
        encoding="utf-8",
    )


def validate_benchmarks() -> pd.DataFrame:
    print("=" * 65)
    print("INDEPENDENT BENCHMARK VALIDATION")
    print("=" * 65)

    trials = pd.read_csv(BENCH / "benchmark_trials.csv")

    summary = pd.read_csv(BENCH / "benchmark_summary.csv")

    keys = ["rows", "mode", "engine"]

    require(len(trials) == 180, "Incorrect trial count.")
    require(len(summary) == 36, "Incorrect summary count.")

    require(
        not trials.isna().any().any(),
        "Missing benchmark values.",
    )

    require(
        not trials.duplicated(keys + ["trial"]).any(),
        "Duplicate trial keys detected.",
    )

    require(
        np.isfinite(trials.milliseconds).all(),
        "Invalid execution times.",
    )

    require(
        trials.milliseconds.gt(0).all(),
        "Non-positive execution times.",
    )

    expected = set(
        itertools.product(
            SIZES,
            MODES,
            ENGINES,
            range(1, 6),
        )
    )

    observed = set(
        trials[keys + ["trial"]].itertuples(
            index=False,
            name=None,
        )
    )

    require(
        expected == observed,
        "Missing or unexpected benchmark configurations.",
    )

    recalculated = (
        trials.groupby(keys)
        .milliseconds.agg(
            median_ms="median",
            std_ms="std",
            minimum_ms="min",
            maximum_ms="max",
            trials="count",
        )
        .reset_index()
        .sort_values(keys)
        .reset_index(drop=True)
    )

    existing = summary.sort_values(keys).reset_index(drop=True)

    pd.testing.assert_frame_equal(
        existing,
        recalculated,
        check_dtype=False,
        check_exact=False,
        rtol=1e-9,
        atol=1e-9,
    )

    require(
        trials.groupby("rows").csv_bytes.nunique().eq(1).all(),
        "Inconsistent CSV file sizes.",
    )

    require(
        trials.groupby("rows").parquet_bytes.nunique().eq(1).all(),
        "Inconsistent Parquet file sizes.",
    )

    print("[PASS] 180 unique measured trials")
    print("[PASS] 36 configurations")
    print("[PASS] Five trials per configuration")
    print("[PASS] All median values recalculated")
    print("[PASS] Standard deviations recalculated")
    print("[PASS] Minimum and maximum values verified")
    print("[PASS] File size consistency verified")

    return recalculated


def validate_polars() -> None:
    import polars as pl

    print("\n" + "=" * 65)
    print("REAL SUPERSTORE POLARS VALIDATION")
    print("=" * 65)

    data = pd.read_csv(SOURCE)

    data["period"] = pd.to_datetime(
        data.order_date,
        errors="raise",
    ).dt.strftime("%Y-%m")

    reference = (
        data.groupby(
            ["region", "period"],
            as_index=False,
        )
        .agg(
            transaction_count=("sales", "size"),
            revenue=("sales", "sum"),
            profit=("profit", "sum"),
        )
        .sort_values(["region", "period"])
        .reset_index(drop=True)
    )

    reference["cumulative_revenue"] = reference.groupby("region").revenue.cumsum()

    def transform(frame):
        return (
            frame.filter(pl.col("sales") >= 0)
            .with_columns(
                pl.col("order_date")
                .str.to_date(strict=True)
                .dt.strftime("%Y-%m")
                .alias("period")
            )
            .group_by(["region", "period"])
            .agg(
                pl.len().alias("transaction_count"),
                pl.col("sales").sum().alias("revenue"),
                pl.col("profit").sum().alias("profit"),
            )
            .sort(["region", "period"])
            .with_columns(
                pl.col("revenue").cum_sum().over("region").alias("cumulative_revenue")
            )
        )

    eager = transform(pl.read_csv(SOURCE)).to_pandas()

    lazy_plan = transform(pl.scan_csv(SOURCE))

    lazy = lazy_plan.collect().to_pandas()

    for name, result in (
        ("Polars eager", eager),
        ("Polars lazy", lazy),
    ):
        pd.testing.assert_frame_equal(
            result[reference.columns],
            reference,
            check_dtype=False,
            check_exact=False,
            atol=1e-6,
            rtol=0,
        )

        print(f"[PASS] {name} vs Pandas")

    duck = pd.read_csv(EXPORTS / "w5d3_monthly_region.csv")

    duck = duck.sort_values(["region", "period"]).reset_index(drop=True)

    pd.testing.assert_frame_equal(
        lazy[reference.columns],
        duck[reference.columns],
        check_dtype=False,
        check_exact=False,
        atol=1e-6,
        rtol=0,
    )

    lazy.to_csv(
        EXPORTS / "w5d4_polars_monthly_region.csv",
        index=False,
    )

    (REPORTS / "w5d4_lazy_execution_plan.txt").write_text(
        lazy_plan.explain(),
        encoding="utf-8",
    )

    print("[PASS] Polars vs DuckDB")
    print("[PASS] Monthly regional groups:", len(lazy))
    print("[PASS] Transactions:", lazy.transaction_count.sum())
    print("[PASS] Revenue:", round(lazy.revenue.sum(), 2))
    print("[PASS] Profit:", round(lazy.profit.sum(), 2))
    print("[PASS] Lazy execution plan exported")


def performance_report(summary: pd.DataFrame) -> None:
    findings = []

    for (rows, mode), group in summary.groupby(["rows", "mode"]):
        fastest = group.loc[group.median_ms.idxmin()]

        pandas_time = float(
            group.loc[
                group.engine == "Pandas",
                "median_ms",
            ].iloc[0]
        )

        findings.append(
            {
                "rows": int(rows),
                "workload": mode,
                "fastest_engine": fastest.engine,
                "median_ms": round(
                    float(fastest.median_ms),
                    4,
                ),
                "speedup_vs_pandas": round(
                    pandas_time / fastest.median_ms,
                    3,
                ),
            }
        )

    winners = pd.DataFrame(findings)

    winners.to_csv(
        BENCH / "performance_winners.csv",
        index=False,
    )

    lines = [
        "# DuckDB, Pandas and Polars Performance Analysis",
        "",
        "## Objective",
        "",
        "Compare equivalent analytical workloads across "
        "three dataset sizes and four execution modes.",
        "",
        "## Methodology",
        "",
        "- Synthetic data generated using seed 42.",
        "- 100,000, 500,000 and 1,000,000 records.",
        "- One warm-up and five measured trials.",
        "- Computation and file-based workloads measured separately.",
        "- Query output converted to Pandas for reconciliation.",
        "- Validation excluded from the recorded execution time.",
        "- Operating system caches were not cleared.",
        "- File workloads include reading and computation.",
        "- Integer cents were used for synthetic financial values.",
        "",
        "## Measured Results",
        "",
        "| Rows | Workload | Fastest engine | Median ms | Speedup |",
        "|---:|---|---|---:|---:|",
    ]

    for item in findings:
        lines.append(
            f"| {item['rows']:,} "
            f"| {item['workload']} "
            f"| {item['fastest_engine']} "
            f"| {item['median_ms']} "
            f"| {item['speedup_vs_pandas']}x |"
        )

    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "DuckDB recorded the lowest median time for the "
            "larger in-memory aggregation workloads. Polars "
            "performed particularly well for CSV analytics.",
            "",
            "## Limitations",
            "",
            "The benchmark uses synthetic data without missing "
            "values. Results apply to the measured hardware, "
            "software versions and analytical workload.",
            "",
            "Five measurements per configuration are insufficient "
            "to establish universal performance superiority. "
            "The larger Parquet workloads showed considerable "
            "variation. Native thread settings and operating "
            "system caching may influence execution times.",
            "",
            "## Data types and null handling",
            "",
            "Synthetic numerical fields use integer values. "
            "The real Superstore dataset contains no missing "
            "values. Nullable-data performance was not tested. "
            "Cross-engine comparisons require equivalent null "
            "and aggregation semantics.",
        ]
    )

    (DOCS / "w5d3_w5d4_performance_analysis.md").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )

    print("\n[PASS] Performance documentation generated")
    print(winners.to_string(index=False))


def profile_indian_dataset() -> None:
    print("\n" + "=" * 65)
    print("DAY 5 - INDIAN BUSINESS DATASET PROFILING")
    print("=" * 65)

    require(NSE.exists(), "NSE dataset is missing.")

    data = pd.read_csv(NSE, dtype=str)

    data.columns = data.columns.str.strip()

    required = {
        "Company Name",
        "Industry",
        "Symbol",
        "Series",
        "ISIN Code",
    }

    require(
        required.issubset(data.columns),
        "Unexpected NSE schema.",
    )

    for column in required:
        data[column] = data[column].str.strip()

    require(
        len(data) == 500,
        "Unexpected NSE record count.",
    )

    missing = int(data.isna().sum().sum())
    blanks = int(data.eq("").sum().sum())

    industries = (
        data.groupby("Industry")
        .size()
        .reset_index(name="company_count")
        .sort_values(
            "company_count",
            ascending=False,
        )
    )

    industries["share_percent"] = industries.company_count / len(data) * 100

    industries.to_csv(
        EXPORTS / "w5d5_industry_distribution.csv",
        index=False,
    )

    profile = {
        "rows": len(data),
        "columns": len(data.columns),
        "missing_values": missing,
        "blank_values": blanks,
        "duplicate_rows": int(data.duplicated().sum()),
        "duplicate_symbols": int(data.Symbol.duplicated().sum()),
        "duplicate_isin": int(data["ISIN Code"].duplicated().sum()),
        "unique_companies": int(data["Company Name"].nunique()),
        "unique_industries": int(data.Industry.nunique()),
        "series_distribution": {
            str(key): int(value) for key, value in data.Series.value_counts().items()
        },
        "sha256": fingerprint(NSE),
        "dataset_scope": ("Company universe and industry classification"),
    }

    save_json(
        REPORTS / "w5d5_dataset_profile.json",
        profile,
    )

    print(json.dumps(profile, indent=4))

    print("\nTOP 10 INDUSTRIES BY COMPANY COUNT")
    print(industries.head(10).to_string(index=False))

    require(
        missing == 0 and blanks == 0,
        "Missing or blank NSE values require investigation.",
    )

    require(
        data.Symbol.is_unique and data["ISIN Code"].is_unique,
        "NSE identifier duplication requires investigation.",
    )

    print("[PASS] NSE dataset profiling completed")


def build_notebooks() -> None:
    original_python = ROOT / ".venv" / "Scripts" / "python.exe"

    builder = r"""
import sys
from pathlib import Path

import nbformat as nb
from nbclient import NotebookClient

week = Path(sys.argv[1])

specifications = [
    (
        "03_duckdb_analytics.ipynb",
        "DuckDB - In-Process SQL Analytics",
        "w5d3_monthly_region.csv",
    ),
    (
        "04_polars_analytics.ipynb",
        "Polars - High-Performance DataFrame Analytics",
        "w5d4_polars_monthly_region.csv",
    ),
]

for filename, title, source in specifications:
    book = nb.v4.new_notebook()

    book.cells = [
        nb.v4.new_markdown_cell(
            "# " + title + "\n\n"
            "Review of validated Superstore analytical results "
            "and synthetic performance measurements. "
            "The underlying calculations are implemented in "
            "week05_files.py and finalize_day34.py."
        ),
        nb.v4.new_code_cell(
            "from pathlib import Path\n"
            "import pandas as pd\n"
            "root = Path.cwd()\n"
            "if root.name == 'notebooks': root = root.parent\n"
            "data = pd.read_csv(root / 'outputs/exports' / "
            + repr(source) + ")\n"
            "assert len(data) == 192\n"
            "assert data.transaction_count.sum() == 9994\n"
            "assert abs(data.revenue.sum()-2297200.86)<0.01\n"
            "assert abs(data.profit.sum()-286397.02)<0.01\n"
            "print(data.head(10).to_string(index=False))"
        ),
        nb.v4.new_markdown_cell(
            "## Regional business performance"
        ),
        nb.v4.new_code_cell(
            "regional = data.groupby('region')["
            "['revenue','profit']].sum().round(2)\n"
            "print(regional.to_string())"
        ),
        nb.v4.new_markdown_cell(
            "## Performance benchmark"
        ),
        nb.v4.new_code_cell(
            "bench = pd.read_csv(root / "
            "'outputs/benchmarks/benchmark_summary.csv')\n"
            "assert len(bench) == 36\n"
            "assert bench.trials.sum() == 180\n"
            "print(bench[bench.rows == 1000000]"
            ".round(3).to_string(index=False))"
        ),
        nb.v4.new_code_cell(
            "from IPython.display import Image, display\n"
            "display(Image(filename=str(root / "
            "'outputs/figures/w5d3_w5d4_performance.png'), "
            "width=1100))"
        ),
        nb.v4.new_markdown_cell(
            "## Limitations\n\n"
            "Benchmark transactions are synthetic. "
            "Execution times depend on hardware, file format, "
            "thread configuration and caching. "
            "The results should not be generalized to "
            "unmeasured workloads."
        ),
    ]

    book.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }

    NotebookClient(
        book,
        timeout=180,
        kernel_name="python3",
        resources={"metadata": {"path": str(week)}},
    ).execute()

    destination = week / "notebooks" / filename

    nb.write(book, destination)

    saved = nb.read(destination, as_version=4)

    nb.validate(saved)

    for cell in saved.cells:
        if cell.cell_type == "code":
            assert cell.execution_count is not None
            assert not any(
                output.output_type == "error"
                for output in cell.outputs
            )

    print("[PASS] Executed and validated:", filename)
"""

    subprocess.run(
        [
            str(original_python),
            "-c",
            builder,
            str(WEEK),
        ],
        check=True,
        timeout=600,
    )


def main() -> None:
    for folder in (
        REPORTS,
        EXPORTS,
        DOCS,
        NOTEBOOKS,
    ):
        folder.mkdir(parents=True, exist_ok=True)

    source_before = fingerprint(SOURCE)

    summary = validate_benchmarks()

    validate_polars()

    performance_report(summary)

    build_notebooks()

    require(
        fingerprint(SOURCE) == source_before,
        "Original Superstore source changed.",
    )

    save_json(
        REPORTS / "w5d3_w5d4_final_validation.json",
        {
            "benchmark_trials": 180,
            "configurations": 36,
            "benchmark_statistics": "PASS",
            "polars_eager": "PASS",
            "polars_lazy": "PASS",
            "duckdb_polars_reconciliation": "PASS",
            "executed_evidence_notebooks": 2,
            "source_preservation": "PASS",
            "visual_review": "PENDING",
        },
    )

    print("\n" + "=" * 65)
    print("DAY 3 AND DAY 4 ANALYTICAL VALIDATION PASSED")
    print("=" * 65)

    profile_indian_dataset()


if __name__ == "__main__":
    main()
