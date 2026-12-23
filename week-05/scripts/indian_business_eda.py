"""Week 5 Day 5 - AI-powered Indian business exploratory analysis."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

WEEK = Path(__file__).resolve().parents[1]
ROOT = WEEK.parent
SCRIPT = Path(__file__).resolve()

SOURCE = ROOT / "data" / "raw" / "nse500" / "ind_nifty500list.csv"

EXPORTS = WEEK / "outputs" / "exports" / "day05"
FIGURES = WEEK / "outputs" / "figures" / "day05"
EDA = WEEK / "outputs" / "eda_reports" / "day05"
REPORTS = WEEK / "reports" / "day05"
DOCS = WEEK / "docs"
NOTEBOOKS = WEEK / "notebooks"
SHOTS = WEEK / "screenshots"
TESTS = WEEK / "tests"

ENVIRONMENTS = Path.home() / ".venvs"

AI_PYTHON = ENVIRONMENTS / "cynaris-week05-ai" / "Scripts" / "python.exe"

EDA_PYTHON = ENVIRONMENTS / "cynaris-week05-eda" / "Scripts" / "python.exe"

BENCH_PYTHON = ENVIRONMENTS / "cynaris-week05-bench" / "Scripts" / "python.exe"

EXPECTED_HASH = "f010a10a22caf7cf7fbf7c61fa75a50976b568e0f5cea1bb485744aa1d818c23"

os.environ["MPLBACKEND"] = "Agg"
os.environ["SCARF_NO_ANALYTICS"] = "true"
os.environ["PYTHONUTF8"] = "1"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def create_directories() -> None:
    for directory in (
        EXPORTS,
        FIGURES,
        EDA,
        REPORTS,
        DOCS,
        NOTEBOOKS,
        SHOTS,
        TESTS,
    ):
        directory.mkdir(
            parents=True,
            exist_ok=True,
        )


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path: Path, payload: dict) -> None:
    path.write_text(
        json.dumps(
            payload,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf-8",
    )


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def heading(title: str) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def load_dataset() -> pd.DataFrame:
    require(SOURCE.is_file(), "NSE dataset missing.")

    require(
        fingerprint(SOURCE) == EXPECTED_HASH,
        "Source fingerprint mismatch. Review source before continuing.",
    )

    df = pd.read_csv(SOURCE, dtype=str)

    df.columns = df.columns.str.strip()

    df = df.rename(
        columns={
            "Company Name": "company_name",
            "Industry": "industry",
            "Symbol": "symbol",
            "Series": "series",
            "ISIN Code": "isin",
        }
    )

    required = {
        "company_name",
        "industry",
        "symbol",
        "series",
        "isin",
    }

    require(
        set(df.columns) == required,
        "Unexpected NSE schema.",
    )

    for column in df.columns:
        df[column] = df[column].str.strip()

    require(df.shape == (500, 5), "Unexpected dataset shape.")
    require(not df.isna().any().any(), "Missing values.")
    require(not df.eq("").any().any(), "Blank values.")
    require(not df.duplicated().any(), "Duplicate rows.")
    require(df.symbol.is_unique, "Duplicate symbols.")
    require(df["isin"].is_unique, "Duplicate ISIN codes.")
    require(df.company_name.is_unique, "Duplicate company names.")
    require(df.industry.nunique() == 20, "Industry count mismatch.")

    return df


def industry_summary(df: pd.DataFrame) -> pd.DataFrame:
    result = (
        df.groupby("industry")
        .size()
        .reset_index(name="company_count")
        .sort_values(
            ["company_count", "industry"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )

    result["share_percent"] = result.company_count / len(df) * 100

    result["cumulative_share"] = result.share_percent.cumsum()

    result["industry_rank"] = result.company_count.rank(
        method="dense",
        ascending=False,
    ).astype(int)

    return result


def profile_dataset(df: pd.DataFrame) -> None:
    heading("PHASE 1 - DATA VALIDATION AND PROFILING")

    profile = {
        "records": len(df),
        "columns": len(df.columns),
        "unique_companies": int(df.company_name.nunique()),
        "unique_industries": int(df.industry.nunique()),
        "unique_symbols": int(df.symbol.nunique()),
        "unique_isin": int(df["isin"].nunique()),
        "missing_values": int(df.isna().sum().sum()),
        "blank_values": int(df.eq("").sum().sum()),
        "duplicate_records": int(df.duplicated().sum()),
        "series_distribution": {
            key: int(value) for key, value in df.series.value_counts().items()
        },
        "source_sha256": fingerprint(SOURCE),
    }

    save_json(
        REPORTS / "01_dataset_profile.json",
        profile,
    )

    quality = pd.DataFrame(
        {
            "column": df.columns,
            "missing": df.isna().sum().values,
            "unique_values": df.nunique().values,
            "data_type": df.dtypes.astype(str).values,
        }
    )

    quality.to_csv(
        EXPORTS / "01_data_quality.csv",
        index=False,
    )

    print(json.dumps(profile, indent=4))

    print("[PASS] Dataset validation completed")


def business_metrics(df: pd.DataFrame) -> dict:
    heading("PHASE 2 - BUSINESS METRICS")

    industries = industry_summary(df)

    industries.to_csv(
        EXPORTS / "02_industry_distribution.csv",
        index=False,
    )

    series = (
        df.groupby("series")
        .size()
        .reset_index(name="company_count")
        .sort_values("company_count", ascending=False)
    )

    series["share_percent"] = series.company_count / len(df) * 100

    series.to_csv(
        EXPORTS / "03_series_distribution.csv",
        index=False,
    )

    cross = pd.crosstab(
        df.industry,
        df.series,
    )

    cross.to_csv(EXPORTS / "04_industry_series_matrix.csv")

    shares = industries.company_count / len(df)

    hhi = float((shares**2).sum())

    entropy = float(-(shares * np.log2(shares)).sum())

    metrics = {
        "total_companies": len(df),
        "industry_count": len(industries),
        "largest_industry": industries.iloc[0].industry,
        "largest_industry_count": int(industries.iloc[0].company_count),
        "largest_industry_share": round(
            float(industries.iloc[0].share_percent),
            4,
        ),
        "top_2_share": round(
            float(industries.head(2).share_percent.sum()),
            4,
        ),
        "top_5_share": round(
            float(industries.head(5).share_percent.sum()),
            4,
        ),
        "top_10_share": round(
            float(industries.head(10).share_percent.sum()),
            4,
        ),
        "mean_companies_per_industry": float(industries.company_count.mean()),
        "median_companies_per_industry": float(industries.company_count.median()),
        "company_count_hhi": round(hhi, 8),
        "hhi_10000_scale": round(hhi * 10000, 4),
        "effective_industry_count": round(1 / hhi, 4),
        "shannon_entropy_bits": round(entropy, 6),
    }

    require(
        industries.company_count.sum() == 500,
        "Industry totals failed.",
    )

    require(
        math.isclose(
            industries.share_percent.sum(),
            100,
            abs_tol=1e-8,
        ),
        "Industry share validation failed.",
    )

    require(
        1 / len(industries) - 1e-12 <= hhi <= 1,
        "Invalid HHI.",
    )

    require(
        math.isclose(metrics["top_5_share"], 55.8),
        "Top-five share mismatch.",
    )

    save_json(
        REPORTS / "02_business_metrics.json",
        metrics,
    )

    print(json.dumps(metrics, indent=4))

    print("\nTOP TEN INDUSTRIES")
    print(industries.head(10).to_string(index=False))

    print("[PASS] Business metrics reconciled")

    return metrics


def cross_engine_analysis(df: pd.DataFrame) -> None:
    import duckdb
    import polars as pl

    heading("PHASE 3 - DUCKDB AND POLARS ANALYTICS")

    reference = industry_summary(df)

    sql = """
    WITH industry_counts AS (
        SELECT
            industry,
            COUNT(*) AS company_count
        FROM companies
        GROUP BY industry
    ),
    industry_shares AS (
        SELECT
            industry,
            company_count,
            100.0 * company_count /
            SUM(company_count) OVER () AS share_percent
        FROM industry_counts
    )
    SELECT
        industry,
        company_count,
        share_percent,
        SUM(share_percent) OVER (
            ORDER BY company_count DESC, industry ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_share,
        DENSE_RANK() OVER (
            ORDER BY company_count DESC
        ) AS industry_rank
    FROM industry_shares
    ORDER BY company_count DESC, industry ASC
    """

    with duckdb.connect(":memory:") as connection:
        connection.register("companies", df)

        duck_result = connection.execute(sql).df()

    (REPORTS / "03_industry_analysis.sql").write_text(
        sql.strip(),
        encoding="utf-8",
    )

    def transform(frame):
        return (
            frame.group_by("industry")
            .agg(pl.len().alias("company_count"))
            .sort(
                ["company_count", "industry"],
                descending=[True, False],
            )
            .with_columns(
                (pl.col("company_count") / pl.col("company_count").sum() * 100).alias(
                    "share_percent"
                ),
                pl.col("company_count")
                .rank(method="dense", descending=True)
                .alias("industry_rank"),
            )
            .with_columns(pl.col("share_percent").cum_sum().alias("cumulative_share"))
        )

    polars_data = pl.from_pandas(df)

    eager = transform(polars_data).to_pandas()

    lazy_plan = transform(polars_data.lazy())

    lazy = lazy_plan.collect().to_pandas()

    (REPORTS / "04_polars_lazy_plan.txt").write_text(
        lazy_plan.explain(),
        encoding="utf-8",
    )

    outputs = {
        "duckdb": duck_result,
        "polars_eager": eager,
        "polars_lazy": lazy,
    }

    for name, result in outputs.items():
        pd.testing.assert_frame_equal(
            reference,
            result[reference.columns],
            check_dtype=False,
            check_exact=False,
            atol=1e-8,
            rtol=0,
        )

        result[reference.columns].to_csv(
            EXPORTS / f"05_{name}_industry.csv",
            index=False,
        )

        print(f"[PASS] {name} vs Pandas")

    save_json(
        REPORTS / "03_cross_engine_validation.json",
        {
            "pandas": pd.__version__,
            "duckdb": duckdb.__version__,
            "polars": pl.__version__,
            "industry_groups": len(reference),
            "companies": len(df),
            "duckdb_vs_pandas": "PASS",
            "polars_eager_vs_pandas": "PASS",
            "polars_lazy_vs_pandas": "PASS",
            "source_sha256": fingerprint(SOURCE),
        },
    )


def generate_charts(df: pd.DataFrame) -> None:
    import matplotlib.pyplot as plt

    heading("PHASE 4 - BUSINESS VISUALIZATIONS")

    industries = industry_summary(df)

    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "bold",
        }
    )

    def save_chart(fig, filename):
        destination = FIGURES / filename

        fig.savefig(
            destination,
            dpi=180,
            bbox_inches="tight",
            facecolor="white",
        )

        plt.close(fig)

        print(f"[PASS] {filename}")

    top = industries.head(10).iloc[::-1]

    fig, ax = plt.subplots(figsize=(12, 7))

    bars = ax.barh(
        top.industry,
        top.company_count,
        color="#176B87",
    )

    ax.bar_label(bars, padding=4)

    ax.set_xlim(
        0,
        top.company_count.max() * 1.15,
    )

    ax.set_title(
        "Ten Most Represented Industries",
        fontsize=16,
        pad=16,
    )

    ax.set_xlabel("Number of constituent companies")
    ax.grid(axis="x", alpha=0.2)

    save_chart(fig, "01_top_industries.png")

    fig, ax = plt.subplots(figsize=(12, 7))

    positions = np.arange(1, len(industries) + 1)

    ax.plot(
        positions,
        industries.cumulative_share,
        color="#1565C0",
        marker="o",
        linewidth=2.5,
    )

    ax.axhline(
        80,
        color="#D97706",
        linestyle="--",
        label="80% reference",
    )

    ax.set_xticks(positions)
    ax.set_ylim(0, 105)

    ax.set_xlabel("Industries ordered by company count")
    ax.set_ylabel("Cumulative share of companies (%)")
    ax.set_title(
        "Cumulative Industry Representation",
        fontsize=16,
    )

    ax.grid(alpha=0.2)
    ax.legend()

    save_chart(fig, "02_cumulative_representation.png")

    series = df.series.value_counts()

    fig, ax = plt.subplots(figsize=(9, 5))

    bars = ax.bar(
        series.index,
        series.values,
        color="#00897B",
        width=0.55,
    )

    ax.bar_label(bars, padding=5)

    ax.set_ylim(0, series.max() * 1.15)

    ax.set_ylabel("Company count")
    ax.set_xlabel("Recorded series")
    ax.set_title("Company Distribution by Series")

    save_chart(fig, "03_series_distribution.png")

    fig, ax = plt.subplots(figsize=(10, 6))

    positions = np.arange(len(industries))

    ax.bar(
        positions,
        industries.company_count,
        color="#475569",
    )

    ax.axhline(
        industries.company_count.mean(),
        color="#DC2626",
        linestyle="--",
        label="Mean company count",
    )

    ax.axhline(
        industries.company_count.median(),
        color="#059669",
        linestyle=":",
        linewidth=2,
        label="Median company count",
    )

    ax.set_xticks(positions)
    ax.set_xticklabels(positions + 1)

    ax.set_xlabel("Industry position by descending count")
    ax.set_ylabel("Company count")
    ax.set_title("Industry Representation and Central Tendency")
    ax.legend()

    save_chart(fig, "04_industry_concentration.png")


def automated_eda(df: pd.DataFrame) -> None:
    import sweetviz as sv
    from autoviz.AutoViz_Class import AutoViz_Class

    heading("PHASE 5 - AUTOMATED EDA")

    data = df[["industry", "series"]].copy()

    data["industry_size"] = (
        data.groupby("industry")["industry"].transform("size").astype(int)
    )

    data["symbol_length"] = df.symbol.str.len().astype(int)

    report = sv.analyze(
        [data.copy(), "NSE 500"],
        pairwise_analysis="on",
    )

    report.show_html(
        filepath=str(EDA / "sweetviz_nse500.html"),
        open_browser=False,
    )

    print("[PASS] SweetViz report generation")

    chart_folder = EDA / "autoviz"
    chart_folder.mkdir(exist_ok=True)

    AutoViz_Class().AutoViz(
        filename="",
        dfte=data.copy(),
        verbose=2,
        chart_format="png",
        max_rows_analyzed=1000,
        max_cols_analyzed=20,
        save_plot_dir=str(chart_folder),
    )

    images = list(chart_folder.rglob("*.png"))

    require(
        len(images) > 0,
        "AutoViz did not generate PNG charts.",
    )

    save_json(
        REPORTS / "04_automated_eda.json",
        {
            "source_rows": len(data),
            "analysis_columns": data.columns.tolist(),
            "autoviz_png_count": len(images),
            "derived_features": {
                "industry_size": ("Number of companies in each industry"),
                "symbol_length": ("Character length of the recorded symbol"),
            },
            "source_sha256": fingerprint(SOURCE),
        },
    )

    print("[PASS] AutoViz PNG count:", len(images))


def validate_visuals() -> None:
    from PIL import Image, ImageStat
    from playwright.sync_api import sync_playwright

    heading("PHASE 6 - REPORT AND IMAGE VALIDATION")

    business_images = list(FIGURES.glob("*.png"))
    automated_images = list((EDA / "autoviz").rglob("*.png"))

    require(
        len(business_images) == 4,
        "Four business charts required.",
    )

    require(
        len(automated_images) > 0,
        "AutoViz images missing.",
    )

    for path in business_images + automated_images:
        with Image.open(path) as image:
            image.load()

            require(
                min(image.size) >= 100,
                f"Invalid image dimensions: {path.name}",
            )

            deviation = ImageStat.Stat(image.convert("L")).stddev[0]

            require(
                deviation > 1,
                f"Blank image: {path.name}",
            )

    report_path = EDA / "sweetviz_nse500.html"

    require(report_path.is_file(), "SweetViz HTML missing.")

    with sync_playwright() as playwright:
        browser = None

        for channel in ("msedge", "chrome", None):
            try:
                browser = playwright.chromium.launch(
                    channel=channel,
                    headless=True,
                )
                break
            except Exception:
                continue

        require(
            browser is not None,
            "No compatible browser available.",
        )

        try:
            page = browser.new_page(
                viewport={
                    "width": 1550,
                    "height": 1000,
                }
            )

            errors = []

            page.on(
                "pageerror",
                lambda error: errors.append(str(error)),
            )

            page.route(
                "**/*",
                lambda route: (
                    route.continue_()
                    if route.request.url.startswith(("file:", "data:", "blob:"))
                    else route.abort()
                ),
            )

            page.goto(
                report_path.as_uri(),
                wait_until="load",
            )

            page.evaluate("document.fonts.ready")

            text = page.locator("body").inner_text().lower()

            normalized = "".join(character for character in text if character.isalnum())

            require(
                "500" in normalized,
                "Report record count unavailable.",
            )

            require(
                all(
                    field in normalized
                    for field in (
                        "industry",
                        "series",
                        "industrysize",
                        "symbollength",
                    )
                ),
                "SweetViz feature labels missing.",
            )

            require(
                not errors,
                f"Browser rendering errors: {errors[:2]}",
            )

            page.screenshot(path=str(SHOTS / "W5D5_01_sweetviz.png"))

        finally:
            browser.close()

    save_json(
        REPORTS / "05_visual_validation.json",
        {
            "business_charts": len(business_images),
            "automated_charts": len(automated_images),
            "sweetviz_browser_render": "PASS",
            "image_readability": "PASS",
            "manual_visual_review": "PENDING",
        },
    )

    print("[PASS] Business charts validated")
    print("[PASS] AutoViz images validated")
    print("[PASS] SweetViz browser rendering validated")
    print("[PASS] Screenshot captured")


def ai_analysis(df: pd.DataFrame) -> None:
    import pandasai_analysis as ai

    heading("PHASE 7 - PANDASAI NATURAL LANGUAGE ANALYSIS")

    ai.verify_ollama()

    require(
        ai.run_command(
            "docker",
            "info",
            "--format",
            "{{.OSType}}",
        )
        == "linux",
        "Docker Linux engine unavailable.",
    )

    data = df[["company_name", "industry", "series"]].copy()

    data["company_id"] = np.arange(
        1,
        len(data) + 1,
    )

    cases = [
        ai.QueryCase(
            "NSE01",
            "How many companies are in this table? Count all rows.",
            len(data),
            0,
        ),
        ai.QueryCase(
            "NSE02",
            "How many distinct industry values are there?",
            int(data.industry.nunique()),
            0,
        ),
        ai.QueryCase(
            "NSE03",
            "Which industry contains the most companies? "
            "Return only the industry name.",
            str(data.industry.value_counts().idxmax()),
        ),
        ai.QueryCase(
            "NSE04",
            "How many companies have industry equal to 'Financial Services'?",
            int(data.industry.eq("Financial Services").sum()),
            0,
        ),
        ai.QueryCase(
            "NSE05",
            "How many companies have industry equal to 'Capital Goods'?",
            int(data.industry.eq("Capital Goods").sum()),
            0,
        ),
        ai.QueryCase(
            "NSE06",
            "How many companies have industry equal to 'Healthcare'?",
            int(data.industry.eq("Healthcare").sum()),
            0,
        ),
        ai.QueryCase(
            "NSE07",
            "How many companies have industry equal to 'Information Technology'?",
            int(data.industry.eq("Information Technology").sum()),
            0,
        ),
        ai.QueryCase(
            "NSE08",
            "How many companies have series equal to 'EQ'?",
            int(data.series.eq("EQ").sum()),
            0,
        ),
        ai.QueryCase(
            "NSE09",
            "How many companies have series equal to 'RR'?",
            int(data.series.eq("RR").sum()),
            0,
        ),
        ai.QueryCase(
            "NSE10",
            "How many distinct series values are there?",
            int(data.series.nunique()),
            0,
        ),
    ]

    attempt = REPORTS / "ai_attempts" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    attempt.mkdir(parents=True)

    ai.RESULT_FILE = attempt / "query_results.csv"
    ai.AUDIT_FILE = attempt / "query_audit.json"

    results = []
    audit = []

    sandbox = ai.execute_ai_queries(
        data,
        cases,
        results,
        audit,
    )

    require(
        len(results) == len(cases),
        "Incomplete AI query execution.",
    )

    require(
        sandbox.get("network") == "none",
        "Docker network isolation not verified.",
    )

    passed = sum(row["status"] == "PASS" for row in results)

    evaluation = {
        "model": ai.MODEL,
        "total_queries": len(cases),
        "attempted_queries": len(results),
        "correct_answers": passed,
        "accuracy_percent": round(
            100 * passed / len(cases),
            2,
        ),
        "median_seconds": float(
            np.median([row["execution_seconds"] for row in results])
        ),
        "failed_queries": [
            row["query_id"] for row in results if row["status"] != "PASS"
        ],
        "sandbox_network": sandbox["network"],
        "source_sha256": fingerprint(SOURCE),
        "attempt_directory": str(attempt.relative_to(WEEK)),
        "status": ("PASS" if passed == len(cases) else "REVIEW_REQUIRED"),
    }

    save_json(
        attempt / "evaluation.json",
        evaluation,
    )

    save_json(
        REPORTS / "06_ai_validation.json",
        evaluation,
    )

    pd.DataFrame(results).to_csv(
        EXPORTS / "06_ai_query_results.csv",
        index=False,
    )

    print("\nAI EVALUATION SUMMARY")
    print(json.dumps(evaluation, indent=4))


def generate_documentation(metrics: dict) -> None:
    heading("PHASE 8 - BUSINESS DOCUMENTATION")

    ai_path = REPORTS / "06_ai_validation.json"

    accuracy = "Pending execution"

    if ai_path.exists():
        evaluation = read_json(ai_path)

        accuracy = (
            f"{evaluation['correct_answers']}/"
            f"{evaluation['total_queries']} "
            f"({evaluation['accuracy_percent']}%)"
        )

    report = f"""# AI-Powered EDA of Indian Listed Companies

## Business objective

Analyze company representation across industries in the supplied
NSE 500 constituent dataset and evaluate natural-language analytics
against independently calculated business metrics.

## Dataset

- Companies: {metrics["total_companies"]}
- Industries: {metrics["industry_count"]}
- Source: Existing NSE 500 constituent CSV
- Analysis scope: Company counts and industry representation

## Key findings

- Largest industry: {metrics["largest_industry"]}
- Companies in the largest industry: {metrics["largest_industry_count"]}
- Largest industry share: {metrics["largest_industry_share"]}%
- Top two industries: {metrics["top_2_share"]}%
- Top five industries: {metrics["top_5_share"]}%
- Top ten industries: {metrics["top_10_share"]}%
- Mean industry size: {metrics["mean_companies_per_industry"]}
- Median industry size: {metrics["median_companies_per_industry"]}
- Company-count HHI: {metrics["company_count_hhi"]}
- Effective industry count: {metrics["effective_industry_count"]}
- Shannon entropy: {metrics["shannon_entropy_bits"]} bits

## Analytical methodology

Pandas provides independent reference calculations.
DuckDB performs grouped SQL aggregation and analytical windows.
Polars implements equivalent eager and lazy operations.
PandasAI uses a local Ollama model with Docker isolation.
AutoViz and SweetViz provide automated exploratory reports.

## AI evaluation

Correct answers: {accuracy}

## Business recommendations

1. Use industry-stratified sampling when selecting companies
   for comparative business research.
2. Report both absolute company counts and percentage shares.
3. Give smaller industries explicit coverage when designing
   research samples so large groups do not dominate the analysis.
4. Revalidate constituent membership before using this snapshot
   for current-period corporate research.
5. Independently verify natural-language analytical results.

## Limitations

Company counts do not measure revenue, profit, market capitalization,
index weighting, market power or investment performance.

The HHI measures concentration of company counts across industry
categories. It is not a market-share concentration measure.

Industry size is derived from industry membership. Associations
between those variables are structural and should not be interpreted
as independent discoveries.

The dataset is a supplied snapshot. Its current membership, effective
date and redistribution permissions require separate source review.
"""

    (DOCS / "w5d5_capstone_report.md").write_text(
        report,
        encoding="utf-8",
    )

    print("[PASS] Business report generated")


def generate_notebook() -> None:
    import nbformat as nb
    from nbclient import NotebookClient

    heading("PHASE 9 - NOTEBOOK GENERATION")

    book = nb.v4.new_notebook()

    book.cells = [
        nb.v4.new_markdown_cell(
            "# AI-Powered Exploratory Data Analysis\n\n"
            "Indian listed companies, industry representation "
            "and independently validated AI analytics."
        ),
        nb.v4.new_code_cell(
            "from pathlib import Path\n"
            "import json\n"
            "import pandas as pd\n"
            "from IPython.display import Image, display\n"
            "root = Path.cwd()\n"
            "if root.name == 'notebooks': root = root.parent\n"
            "exports = root / 'outputs/exports/day05'\n"
            "figures = root / 'outputs/figures/day05'\n"
            "reports = root / 'reports/day05'\n"
            "source = root.parent / "
            "'data/raw/nse500/ind_nifty500list.csv'\n"
            "df = pd.read_csv(source)\n"
            "assert df.shape == (500, 5)\n"
            "assert df.isna().sum().sum() == 0\n"
            "print('Dataset dimensions:', df.shape)\n"
            "print(df.head().to_string(index=False))"
        ),
        nb.v4.new_markdown_cell("## Industry representation"),
        nb.v4.new_code_cell(
            "industry = pd.read_csv("
            "exports / '02_industry_distribution.csv')\n"
            "assert industry.company_count.sum() == 500\n"
            "assert len(industry) == 20\n"
            "assert abs(industry.share_percent.sum()-100)<1e-8\n"
            "print(industry.to_string(index=False))"
        ),
        nb.v4.new_code_cell(
            "for path in sorted(figures.glob('*.png')):\n"
            "    display(Image(filename=str(path),width=900))"
        ),
        nb.v4.new_markdown_cell("## Cross-engine validation"),
        nb.v4.new_code_cell(
            "for engine in ['duckdb','polars_eager','polars_lazy']:\n"
            "    result = pd.read_csv("
            "exports / f'05_{engine}_industry.csv')\n"
            "    pd.testing.assert_frame_equal("
            "industry,result,check_dtype=False,"
            "check_exact=False,atol=1e-8,rtol=0)\n"
            "    print(engine, 'PASS')"
        ),
        nb.v4.new_markdown_cell(
            "## Local AI evaluation\n\n"
            "The following results were recorded during the "
            "sandboxed PandasAI execution."
        ),
        nb.v4.new_code_cell(
            "results = pd.read_csv("
            "exports / '06_ai_query_results.csv')\n"
            "assert len(results) == 10\n"
            "print(results[['query_id','expected','actual',"
            "'status']].to_string(index=False))\n"
            "print('Correct answers:',"
            "results.status.eq('PASS').sum(),'/10')"
        ),
        nb.v4.new_markdown_cell(
            "## Scope and limitations\n\n"
            "The reported percentages measure company counts "
            "in the supplied dataset. Financial performance "
            "and index weights are outside the dataset scope."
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
        resources={
            "metadata": {
                "path": str(WEEK),
            }
        },
    ).execute()

    destination = NOTEBOOKS / "05_indian_business_capstone.ipynb"

    nb.write(book, destination)

    saved = nb.read(
        destination,
        as_version=4,
    )

    nb.validate(saved)

    for cell in saved.cells:
        if cell.cell_type == "code":
            require(
                cell.execution_count is not None,
                "Unexecuted notebook cell.",
            )

            require(
                not any(output["output_type"] == "error" for output in cell.outputs),
                "Notebook contains errors.",
            )

    print("[PASS] Capstone notebook executed")
    print("[PASS] Notebook contents validated")


def generate_tests() -> None:
    content = '''"""Week 5 Day 5 capstone acceptance tests."""

import json
from pathlib import Path

import pandas as pd
import pytest

WEEK = Path(__file__).resolve().parents[1]
EXPORTS = WEEK / "outputs" / "exports" / "day05"
REPORTS = WEEK / "reports" / "day05"


def read_report(filename):
    return json.loads(
        (REPORTS / filename).read_text(encoding="utf-8")
    )


def test_dataset_dimensions():
    result = read_report("01_dataset_profile.json")
    assert result["records"] == 500
    assert result["columns"] == 5


def test_company_uniqueness():
    result = read_report("01_dataset_profile.json")
    assert result["unique_companies"] == 500
    assert result["unique_symbols"] == 500
    assert result["unique_isin"] == 500


def test_data_quality():
    result = read_report("01_dataset_profile.json")
    assert result["missing_values"] == 0
    assert result["blank_values"] == 0
    assert result["duplicate_records"] == 0


def test_industry_counts():
    data = pd.read_csv(
        EXPORTS / "02_industry_distribution.csv"
    )
    assert len(data) == 20
    assert data.company_count.sum() == 500


def test_industry_percentage():
    data = pd.read_csv(
        EXPORTS / "02_industry_distribution.csv"
    )
    assert data.share_percent.sum() == pytest.approx(100)


def test_top_industry():
    result = read_report("02_business_metrics.json")
    assert result["largest_industry"] == "Financial Services"
    assert result["largest_industry_count"] == 98
    assert result["largest_industry_share"] == pytest.approx(19.6)


def test_concentration_metrics():
    result = read_report("02_business_metrics.json")
    assert result["top_2_share"] == pytest.approx(33.4)
    assert result["top_5_share"] == pytest.approx(55.8)
    assert result["top_10_share"] == pytest.approx(78.4)


def test_hhi_recalculation():
    data = pd.read_csv(
        EXPORTS / "02_industry_distribution.csv"
    )
    expected = ((data.company_count / 500) ** 2).sum()
    result = read_report("02_business_metrics.json")
    assert result["company_count_hhi"] == pytest.approx(
        expected, abs=1e-8
    )


def test_series_distribution():
    data = pd.read_csv(
        EXPORTS / "03_series_distribution.csv"
    )
    values = dict(
        zip(data.series, data.company_count, strict=True)
    )
    assert values == {"EQ": 496, "RR": 3, "BE": 1}


def test_engine_equivalence():
    expected = pd.read_csv(
        EXPORTS / "02_industry_distribution.csv"
    )
    for name in ("duckdb", "polars_eager", "polars_lazy"):
        actual = pd.read_csv(
            EXPORTS / f"05_{name}_industry.csv"
        )
        pd.testing.assert_frame_equal(
            expected,
            actual,
            check_dtype=False,
            check_exact=False,
            atol=1e-8,
            rtol=0,
        )


def test_ai_query_coverage():
    data = pd.read_csv(
        EXPORTS / "06_ai_query_results.csv"
    )
    assert len(data) == 10
    assert data.query_id.is_unique
    assert data.execution_seconds.gt(0).all()


def test_ai_answer_validation():
    data = pd.read_csv(
        EXPORTS / "06_ai_query_results.csv"
    )
    assert data.status.eq("PASS").all()


def test_docker_isolation():
    result = read_report("06_ai_validation.json")
    assert result["sandbox_network"] == "none"


def test_visual_validation():
    result = read_report("05_visual_validation.json")
    assert result["business_charts"] == 4
    assert result["automated_charts"] > 0
    assert result["sweetviz_browser_render"] == "PASS"


def test_capstone_notebook():
    path = (
        WEEK / "notebooks" / "05_indian_business_capstone.ipynb"
    )
    notebook = json.loads(path.read_text(encoding="utf-8"))
    cells = [
        cell for cell in notebook["cells"]
        if cell["cell_type"] == "code"
    ]
    assert cells
    for cell in cells:
        assert cell["execution_count"] is not None
        assert not any(
            output["output_type"] == "error"
            for output in cell["outputs"]
        )
'''

    destination = TESTS / "test_indian_business_eda.py"

    destination.write_text(
        content,
        encoding="utf-8",
    )

    print("[PASS] Capstone acceptance tests generated")


def run_worker(python: Path, worker: str) -> None:
    require(
        python.is_file(),
        f"Environment missing: {python}",
    )

    subprocess.run(
        [
            str(python),
            "-u",
            str(SCRIPT),
            "--worker",
            worker,
        ],
        cwd=WEEK,
        check=True,
        timeout=2400,
    )


def run_pipeline(resume: bool) -> None:
    heading("WEEK 5 DAY 5 - INDIAN BUSINESS AI CAPSTONE")

    create_directories()

    original_hash = fingerprint(SOURCE)

    df = load_dataset()

    profile_dataset(df)

    metrics = business_metrics(df)

    cross_report = REPORTS / "03_cross_engine_validation.json"

    if (
        resume
        and cross_report.exists()
        and read_json(cross_report).get("source_sha256") == original_hash
        and all(
            (EXPORTS / f"05_{name}_industry.csv").exists()
            for name in ("duckdb", "polars_eager", "polars_lazy")
        )
    ):
        print("[RESUME] Existing cross-engine results")
    else:
        run_worker(BENCH_PYTHON, "analytics")

    generate_charts(df)

    eda_report = REPORTS / "04_automated_eda.json"

    if (
        resume
        and eda_report.exists()
        and read_json(eda_report).get("source_sha256") == original_hash
        and (EDA / "sweetviz_nse500.html").exists()
        and list((EDA / "autoviz").rglob("*.png"))
    ):
        print("[RESUME] Existing automated EDA reports")
    else:
        run_worker(EDA_PYTHON, "eda")

    validate_visuals()

    ai_report = REPORTS / "06_ai_validation.json"

    if (
        resume
        and ai_report.exists()
        and read_json(ai_report).get("source_sha256") == original_hash
        and (EXPORTS / "06_ai_query_results.csv").exists()
    ):
        print("[RESUME] Existing AI execution results")
    else:
        run_worker(AI_PYTHON, "ai")

    generate_documentation(metrics)

    generate_notebook()

    generate_tests()

    require(
        original_hash == fingerprint(SOURCE),
        "Source dataset changed.",
    )

    evaluation = read_json(ai_report)

    final = {
        "task": "W5D5",
        "dataset": "NSE 500 constituent dataset",
        "records": len(df),
        "industries": int(df.industry.nunique()),
        "source_preserved": True,
        "source_sha256": original_hash,
        "cross_engine_validation": "PASS",
        "automated_eda": "PASS",
        "visual_automated_checks": "PASS",
        "ai_correct_answers": evaluation["correct_answers"],
        "ai_total_questions": evaluation["total_queries"],
        "ai_accuracy_percent": evaluation["accuracy_percent"],
        "ai_status": evaluation["status"],
        "notebook_execution": "PASS",
        "acceptance_tests": "PENDING",
        "manual_visual_review": "PENDING",
        "final_submission": "PENDING",
    }

    save_json(
        REPORTS / "07_capstone_validation.json",
        final,
    )

    heading("CAPSTONE EXECUTION SUMMARY")

    print(json.dumps(final, indent=4))

    if evaluation["status"] != "PASS":
        print("[REVIEW] Some AI responses require investigation.")
        raise SystemExit(1)

    print("[PASS] Capstone analytical execution completed")
    print("[NEXT] Run Ruff and pytest acceptance checks")


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--worker",
        choices=["analytics", "eda", "ai"],
    )

    parser.add_argument(
        "--resume",
        action="store_true",
    )

    args = parser.parse_args()

    create_directories()

    if args.worker:
        data = load_dataset()

        if args.worker == "analytics":
            cross_engine_analysis(data)
        elif args.worker == "eda":
            automated_eda(data)
        elif args.worker == "ai":
            ai_analysis(data)

        return

    run_pipeline(args.resume)


if __name__ == "__main__":
    main()
