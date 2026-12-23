"""Week 5 - Data quality, DuckDB and Polars analytics."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import platform
import random
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

WEEK = Path(__file__).resolve().parents[1]
ROOT = WEEK.parent

SOURCE = (
    ROOT / "week-02-python-data-analysis" / "outputs" / "exports" / "clean_data.csv"
)

REPORTS = WEEK / "reports"
EXPORTS = WEEK / "outputs" / "exports"
BENCHMARKS = WEEK / "outputs" / "benchmarks"
FIGURES = WEEK / "outputs" / "figures"
SCREENSHOTS = WEEK / "screenshots"
DOCS = WEEK / "docs"
EDA = WEEK / "outputs" / "eda_reports" / "day02"

FIELDS = [
    "region",
    "segment",
    "category",
    "sub_category",
    "sales",
    "profit",
    "quantity",
    "discount",
]

DIMENSION = pd.DataFrame(
    {
        "zone": [1, 2, 3, 4],
        "region": ["Central", "East", "South", "West"],
    }
)

RESULT_COLUMNS = [
    "region",
    "period",
    "units",
    "revenue",
    "running_revenue",
]


def create_directories() -> None:
    for directory in (
        REPORTS,
        EXPORTS,
        BENCHMARKS,
        FIGURES,
        SCREENSHOTS,
        DOCS,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def fingerprint() -> str:
    return hashlib.sha256(SOURCE.read_bytes()).hexdigest()


def save_json(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(data, indent=4, allow_nan=False),
        encoding="utf-8",
    )


def load_data() -> pd.DataFrame:
    require(SOURCE.exists(), "Source dataset missing.")

    df = pd.read_csv(
        SOURCE,
        dtype={"postal_code": str},
    )

    require(df.shape == (9994, 21), "Invalid dataset shape.")
    require(df.row_id.is_unique, "Duplicate row IDs.")
    require(not df.isna().any().any(), "Missing values found.")
    require(not df.duplicated().any(), "Full duplicates found.")

    require(
        math.isclose(
            df.sales.sum(),
            2297200.86,
            abs_tol=0.01,
            rel_tol=0,
        ),
        "Revenue mismatch.",
    )

    require(
        math.isclose(
            df.profit.sum(),
            286397.02,
            abs_tol=0.01,
            rel_tol=0,
        ),
        "Profit mismatch.",
    )

    require(
        df.quantity.gt(0).all(),
        "Invalid product quantity.",
    )

    require(
        df.discount.between(0, 1).all(),
        "Invalid discount.",
    )

    require(
        df.postal_code.str.fullmatch(r"\d{5}").all(),
        "Invalid postal code.",
    )

    for column in ("order_date", "ship_date"):
        df[column] = pd.to_datetime(
            df[column],
            errors="raise",
        )

    require(
        df.ship_date.ge(df.order_date).all(),
        "Shipping date precedes order date.",
    )

    print("[PASS] Source dataset validated")
    print("[PASS] Revenue and profit reconciled")
    print("[PASS] Dates and numerical ranges validated")

    return df


def duplicate_audit(df: pd.DataFrame) -> None:
    print("\n" + "=" * 65)
    print("DAY 2 - DUPLICATE RECORD INVESTIGATION")
    print("=" * 65)

    complete_duplicates = int(df.duplicated().sum())

    business_columns = [column for column in df.columns if column != "row_id"]

    business_duplicates = int(df.duplicated(subset=business_columns).sum())

    duplicate_mask = df.duplicated(
        subset=business_columns,
        keep=False,
    )

    candidates = df.loc[duplicate_mask].copy()

    grouped = df.groupby(
        FIELDS,
        dropna=False,
        observed=True,
    ).size()

    repeated = grouped[grouped > 1]

    projected_duplicates = int((repeated - 1).sum())

    require(
        projected_duplicates == 575,
        "Unexpected eight-column duplicate count.",
    )

    require(
        business_duplicates == 1,
        "Unexpected business duplicate count.",
    )

    require(
        len(candidates) == 2,
        "Expected exactly one matching pair.",
    )

    print("Total rows:", len(df))
    print("Complete duplicates:", complete_duplicates)
    print("Duplicates excluding row_id:", business_duplicates)
    print("Eight-column duplicates:", projected_duplicates)
    print("Distinct combinations:", len(grouped))
    print("Repeated groups:", len(repeated))
    print("Rows in repeated groups:", int(repeated.sum()))

    print("\nMATCHING BUSINESS RECORDS")

    selected = [
        "row_id",
        "order_id",
        "order_date",
        "product_id",
        "quantity",
        "sales",
        "profit",
        "discount",
    ]

    print(candidates[selected].to_string(index=False))

    candidates[selected].to_csv(
        EXPORTS / "w5d2_duplicate_candidates.csv",
        index=False,
    )

    candidate = candidates.iloc[0]

    audit = {
        "source_rows": len(df),
        "source_columns": len(df.columns),
        "full_duplicates": complete_duplicates,
        "business_duplicates": business_duplicates,
        "eight_column_duplicates": projected_duplicates,
        "distinct_combinations": len(grouped),
        "repeated_groups": len(repeated),
        "rows_in_repeated_groups": int(repeated.sum()),
        "candidate_row_ids": candidates.row_id.tolist(),
        "hypothetical_revenue_change": -float(candidate.sales),
        "hypothetical_profit_change": -float(candidate.profit),
        "records_removed": 0,
        "decision": ("Retain both records pending source confirmation."),
        "source_sha256": fingerprint(),
    }

    save_json(
        REPORTS / "w5d2_duplicate_audit.json",
        audit,
    )

    report = (
        "# Duplicate Record Investigation\n\n"
        f"Source records: {len(df):,}\n\n"
        f"Complete duplicates: {complete_duplicates}\n\n"
        f"Eight-column repeated occurrences: "
        f"{projected_duplicates}\n\n"
        f"Distinct eight-column combinations: "
        f"{len(grouped):,}\n\n"
        f"Business-field duplicate occurrences: "
        f"{business_duplicates}\n\n"
        f"Candidate row IDs: {candidates.row_id.tolist()}\n\n"
        "Out of 575 repeated occurrences, 574 are resolved "
        "by restoring other business attributes. One pair "
        "matches across all fields except row_id.\n\n"
        "Both records were retained because there is "
        "insufficient evidence to establish an erroneous "
        "duplicate transaction. No source records were removed.\n"
    )

    (DOCS / "w5d2_duplicate_review.md").write_text(
        report,
        encoding="utf-8",
    )

    print("[PASS] Duplicate investigation completed")
    print("[PASS] All original records retained")


def validate_eda(df: pd.DataFrame) -> None:
    from PIL import Image, ImageOps, ImageStat

    print("\n" + "=" * 65)
    print("DAY 2 - AUTOMATED EDA VALIDATION")
    print("=" * 65)

    metadata = json.loads((EDA / "source.json").read_text(encoding="utf-8"))

    require(
        metadata["sha256"] == fingerprint(),
        "EDA source fingerprint mismatch.",
    )

    profile = pd.read_csv(
        EDA / "profile.csv",
        index_col=0,
    )

    for column in ("sales", "profit", "quantity", "discount"):
        calculated = math.fsum(df[column]) / len(df)
        reported = float(profile.loc[column, "mean"])

        require(
            math.isclose(
                calculated,
                reported,
                abs_tol=1e-8,
                rel_tol=0,
            ),
            f"Mean mismatch for {column}.",
        )

        print(f"[PASS] {column} mean: {calculated:.6f}")

    images = sorted((EDA / "autoviz").rglob("*.png"))

    require(
        len(images) == 6,
        f"Expected 6 AutoViz charts, found {len(images)}.",
    )

    sheet = Image.new(
        "RGB",
        (2400, 2460),
        "white",
    )

    for index, path in enumerate(images):
        with Image.open(path) as image:
            image.load()

            require(
                ImageStat.Stat(image.convert("L")).stddev[0] > 1,
                f"Blank chart: {path.name}",
            )

            tile = ImageOps.contain(
                image.convert("RGB"),
                (1180, 800),
            )

            sheet.paste(
                tile,
                (
                    1200 * (index % 2),
                    820 * (index // 2),
                ),
            )

            print(f"[PASS] {path.name}")

    sheet.save(
        SCREENSHOTS / "W5D2_02_autoviz.jpg",
        quality=95,
    )

    sweetviz = EDA / "sweetviz.html"

    require(
        sweetviz.is_file() and sweetviz.stat().st_size > 10000,
        "SweetViz report missing or incomplete.",
    )

    previous = json.loads(
        (REPORTS / "w5d2_validation.json").read_text(encoding="utf-8")
    )

    require(
        previous["browser_render"] == "PASS",
        "SweetViz browser validation unavailable.",
    )

    require(
        previous["notebook"] == "PASS",
        "Notebook execution validation unavailable.",
    )

    require(
        previous["source_sha256"] == fingerprint(),
        "Previous validation belongs to different data.",
    )

    print("[PASS] Six AutoViz charts verified")
    print("[PASS] Previous browser rendering verified")
    print("[PASS] Previous notebook execution verified")
    print("[PASS] AutoViz contact sheet generated")

    save_json(
        REPORTS / "w5d2_final_checks.json",
        {
            "automated_validation": "PASS",
            "charts": len(images),
            "profile_validation": "PASS",
            "browser_render": "PASS",
            "notebook": "PASS",
            "duplicate_audit": "PASS",
            "visual_review": "PENDING",
        },
    )


def sql_path(path: Path) -> str:
    return "'" + path.as_posix().replace("'", "''") + "'"


REAL_QUERY = """
WITH monthly AS (
    SELECT
        strftime(
            CAST(order_date AS DATE),
            '%Y-%m'
        ) AS period,
        region,
        COUNT(*) AS transaction_count,
        SUM(sales) AS revenue,
        SUM(profit) AS profit
    FROM {source}
    WHERE sales >= 0
    GROUP BY 1, 2
),
monthly_totals AS (
    SELECT
        period,
        SUM(revenue) AS monthly_revenue
    FROM monthly
    GROUP BY period
)
SELECT
    m.period,
    m.region,
    m.transaction_count,
    m.revenue,
    m.profit,
    100.0 * m.revenue /
        NULLIF(t.monthly_revenue, 0) AS revenue_share,
    SUM(m.revenue) OVER (
        PARTITION BY m.region
        ORDER BY m.period
    ) AS cumulative_revenue
FROM monthly m
JOIN monthly_totals t
    ON m.period = t.period
ORDER BY m.region, m.period
"""


def duckdb_analysis(df: pd.DataFrame) -> None:
    import duckdb

    print("\n" + "=" * 65)
    print("DAY 3 - DUCKDB FILE ANALYTICS")
    print("=" * 65)

    print("DuckDB version:", duckdb.__version__)

    data = df.loc[df.sales >= 0].copy()
    data["period"] = data.order_date.dt.strftime("%Y-%m")

    reference = data.groupby(
        ["region", "period"],
        as_index=False,
    ).agg(
        transaction_count=("sales", "size"),
        revenue=("sales", "sum"),
        profit=("profit", "sum"),
    )

    reference["revenue_share"] = (
        100 * reference.revenue / reference.groupby("period").revenue.transform("sum")
    )

    reference["cumulative_revenue"] = reference.groupby("region").revenue.cumsum()

    require(
        len(reference) == 192,
        "Expected 192 monthly regional groups.",
    )

    require(
        reference.transaction_count.sum() == 9994,
        "Transaction reconciliation failed.",
    )

    with (
        tempfile.TemporaryDirectory() as temporary,
        duckdb.connect(":memory:") as connection,
    ):
        csv_source = f"read_csv_auto({sql_path(SOURCE)}, sample_size=-1)"

        parquet = Path(temporary) / "superstore.parquet"

        connection.execute(
            f"""
            COPY (
                SELECT *
                FROM {csv_source}
            )
            TO {sql_path(parquet)}
            (FORMAT PARQUET)
            """
        )

        parquet_source = f"read_parquet({sql_path(parquet)})"

        sources = {
            "CSV": csv_source,
            "Parquet": parquet_source,
        }

        for name, source in sources.items():
            result = connection.execute(REAL_QUERY.format(source=source)).df()

            pd.testing.assert_frame_equal(
                result[reference.columns],
                reference,
                check_dtype=False,
                check_exact=False,
                rtol=0,
                atol=1e-6,
            )

            print(f"[PASS] DuckDB {name} vs Pandas: {len(result)} groups")

        result.to_csv(
            EXPORTS / "w5d3_monthly_region.csv",
            index=False,
        )

        report = {
            "duckdb_version": duckdb.__version__,
            "monthly_periods": int(result.period.nunique()),
            "regions": int(result.region.nunique()),
            "groups": len(result),
            "transactions": int(result.transaction_count.sum()),
            "revenue": round(float(result.revenue.sum()), 2),
            "profit": round(float(result.profit.sum()), 2),
            "csv_bytes": SOURCE.stat().st_size,
            "parquet_bytes": parquet.stat().st_size,
            "csv_reconciliation": "PASS",
            "parquet_reconciliation": "PASS",
            "source_sha256": fingerprint(),
        }

        save_json(
            REPORTS / "w5d3_duckdb_validation.json",
            report,
        )

    print("[PASS] Aggregations")
    print("[PASS] Filtering")
    print("[PASS] Common table expressions")
    print("[PASS] SQL joins")
    print("[PASS] Window functions")
    print("[PASS] Time-series analytics")
    print("[PASS] Cross-engine reconciliation")


def generate_synthetic_data(size: int) -> pd.DataFrame:
    """Generate reproducible synthetic benchmark transactions."""

    rng = np.random.default_rng(42)

    return pd.DataFrame(
        {
            "zone": rng.integers(1, 5, size=size),
            "period": rng.integers(1, 49, size=size),
            "units": rng.integers(1, 11, size=size),
            "cents": rng.integers(1, 50001, size=size),
        }
    )


def pandas_query(df: pd.DataFrame) -> pd.DataFrame:
    data = df.loc[df.units >= 2].copy()

    data["revenue"] = data.units * data.cents

    joined = data.merge(
        DIMENSION,
        on="zone",
        how="inner",
    )

    result = joined.groupby(
        ["region", "period"],
        as_index=False,
        sort=True,
    )[["units", "revenue"]].sum()

    result["running_revenue"] = result.groupby("region").revenue.cumsum()

    return result[RESULT_COLUMNS]


def polars_query(frame, dimension):
    import polars as pl

    return (
        frame.filter(pl.col("units") >= 2)
        .with_columns((pl.col("units") * pl.col("cents")).alias("revenue"))
        .join(dimension, on="zone", how="inner")
        .group_by(["region", "period"])
        .agg(
            pl.col("units").sum(),
            pl.col("revenue").sum(),
        )
        .sort(["region", "period"])
        .with_columns(
            pl.col("revenue").cum_sum().over("region").alias("running_revenue")
        )
        .select(RESULT_COLUMNS)
    )


BENCHMARK_SQL = """
WITH monthly AS (
    SELECT
        region,
        period,
        SUM(units) AS units,
        SUM(units * cents) AS revenue
    FROM {source} AS fact
    JOIN dimension_table USING (zone)
    WHERE units >= 2
    GROUP BY region, period
)
SELECT
    region,
    period,
    units,
    revenue,
    SUM(revenue) OVER (
        PARTITION BY region
        ORDER BY period
    ) AS running_revenue
FROM monthly
ORDER BY region, period
"""


def benchmark_size(
    size: int,
    folder: Path,
    records: list[dict],
) -> None:
    import duckdb
    import polars as pl

    print(f"\nSynthetic benchmark: {size:,} rows")

    data = generate_synthetic_data(size)

    reference = pandas_query(data)

    csv = folder / "synthetic.csv"
    parquet = folder / "synthetic.parquet"

    data.to_csv(csv, index=False)
    data.to_parquet(
        parquet,
        engine="pyarrow",
        compression="snappy",
        index=False,
    )

    eager = pl.from_pandas(data)
    dimension = pl.from_pandas(DIMENSION)

    with duckdb.connect(":memory:") as connection:
        connection.register("memory_table", data)
        connection.register("dimension_table", DIMENSION)

        def build_jobs(mode: str):
            def pandas_read():
                if mode == "compute":
                    return data
                if mode == "csv":
                    return pd.read_csv(csv)
                return pd.read_parquet(parquet)

            def polars_read(lazy: bool):
                if mode == "compute":
                    return eager.lazy() if lazy else eager

                if mode == "csv":
                    if lazy:
                        return pl.scan_csv(csv)
                    return pl.read_csv(csv)

                if lazy:
                    return pl.scan_parquet(parquet)

                return pl.read_parquet(parquet)

            sources = {
                "compute": "memory_table",
                "csv": f"read_csv_auto({sql_path(csv)})",
                "parquet": f"read_parquet({sql_path(parquet)})",
            }

            source = sources[mode]

            return {
                "Pandas": lambda: pandas_query(pandas_read()),
                "DuckDB": lambda: connection.execute(
                    BENCHMARK_SQL.format(source=source)
                ).df(),
                "Polars eager": lambda: polars_query(
                    polars_read(False),
                    dimension,
                ).to_pandas(),
                "Polars lazy": lambda: (
                    polars_query(
                        polars_read(True),
                        dimension.lazy(),
                    )
                    .collect()
                    .to_pandas()
                ),
            }

        for mode in ("compute", "csv", "parquet"):
            jobs = build_jobs(mode)

            names = list(jobs)

            for trial in range(6):
                random.Random(42 + trial).shuffle(names)

                for name in names:
                    gc.collect()

                    start = time.perf_counter()

                    actual = jobs[name]()

                    elapsed = (time.perf_counter() - start) * 1000

                    pd.testing.assert_frame_equal(
                        actual,
                        reference,
                        check_dtype=False,
                        check_exact=True,
                    )

                    if trial > 0:
                        records.append(
                            {
                                "rows": size,
                                "mode": mode,
                                "engine": name,
                                "trial": trial,
                                "milliseconds": elapsed,
                                "csv_bytes": csv.stat().st_size,
                                "parquet_bytes": (parquet.stat().st_size),
                            }
                        )

            print(f"[PASS] {size:,} rows | {mode} | All engines reconciled")


def run_benchmarks() -> None:
    import duckdb
    import matplotlib
    import polars as pl
    import pyarrow

    matplotlib.use("Agg")

    import matplotlib.pyplot as plt

    print("\n" + "=" * 65)
    print("DAY 3 AND DAY 4 - PERFORMANCE BENCHMARKS")
    print("=" * 65)

    sizes = [100000, 500000, 1000000]

    records = []

    metadata = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "duckdb": duckdb.__version__,
        "polars": pl.__version__,
        "pyarrow": pyarrow.__version__,
        "dataset_type": "Synthetic benchmark data",
        "seed": 42,
        "sizes": sizes,
        "warmups": 1,
        "measured_trials": 5,
        "cache_policy": "Operating system cache not cleared",
        "timing_policy": (
            "Compute uses resident data. CSV and Parquet "
            "include file loading and computation. Results "
            "are materialized as Pandas DataFrames. "
            "Validation occurs outside measured time."
        ),
    }

    save_json(
        BENCHMARKS / "methodology.json",
        metadata,
    )

    for size in sizes:
        with tempfile.TemporaryDirectory() as temporary:
            benchmark_size(
                size,
                Path(temporary),
                records,
            )

        pd.DataFrame(records).to_csv(
            BENCHMARKS / "benchmark_trials.csv",
            index=False,
        )

    measurements = pd.DataFrame(records)

    require(
        len(measurements) == 180,
        "Expected 180 benchmark measurements.",
    )

    summary = (
        measurements.groupby(["rows", "mode", "engine"])
        .milliseconds.agg(
            median_ms="median",
            std_ms="std",
            minimum_ms="min",
            maximum_ms="max",
            trials="count",
        )
        .reset_index()
    )

    require(
        summary.trials.eq(5).all(),
        "Incomplete benchmark trials.",
    )

    summary.to_csv(
        BENCHMARKS / "benchmark_summary.csv",
        index=False,
    )

    print("\nBENCHMARK RESULTS")
    print(summary.round(3).to_string(index=False))

    fig, axes = plt.subplots(
        1,
        3,
        figsize=(18, 6),
        layout="constrained",
    )

    modes = ["compute", "csv", "parquet"]

    for axis, mode in zip(axes, modes, strict=True):
        table = summary.loc[summary["mode"] == mode].pivot(
            index="rows",
            columns="engine",
            values="median_ms",
        )

        table.plot.bar(
            ax=axis,
            rot=0,
            color=[
                "#2563EB",
                "#059669",
                "#F59E0B",
                "#7C3AED",
            ],
        )

        axis.set_title(mode.upper())
        axis.set_xlabel("Synthetic records")
        axis.set_ylabel("Median execution time (ms)")
        axis.grid(axis="y", alpha=0.25)

    fig.suptitle(
        "Business Analytics Performance Comparison",
        fontsize=16,
        fontweight="bold",
    )

    fig.savefig(
        FIGURES / "w5d3_w5d4_performance.png",
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)

    save_json(
        REPORTS / "w5d3_w5d4_benchmark_validation.json",
        {
            "total_measurements": len(measurements),
            "configurations": len(summary),
            "engines": 4,
            "dataset_sizes": sizes,
            "result_reconciliation": "PASS",
            "benchmark_validation": "PASS",
        },
    )

    print("\n[PASS] 180 measured trials completed")
    print("[PASS] All numerical results reconciled")
    print("[PASS] Performance chart generated")
    print("[PASS] Benchmark summary exported")


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--benchmark",
        action="store_true",
    )

    args = parser.parse_args()

    create_directories()

    if args.benchmark:
        run_benchmarks()
        return

    original_hash = fingerprint()

    df = load_data()

    duplicate_audit(df)

    validate_eda(df)

    duckdb_analysis(df)

    require(
        original_hash == fingerprint(),
        "Source dataset was modified.",
    )

    print("\n" + "=" * 65)
    print("FINAL VALIDATION")
    print("=" * 65)
    print("Duplicate investigation : PASS")
    print("EDA automated checks    : PASS")
    print("DuckDB CSV analytics    : PASS")
    print("DuckDB Parquet analytics: PASS")
    print("Source preservation     : PASS")
    print("Visual review           : PENDING")
    print("=" * 65)


if __name__ == "__main__":
    main()
