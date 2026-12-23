"""Reconcile Day 2 evidence and run Day 3 file analytics in the project venv."""

import hashlib
import json
import math
import tempfile
from pathlib import Path

import pandas as pd
from PIL import Image, ImageOps

WEEK = Path(__file__).resolve().parents[1]
SOURCE = WEEK.parent / "week-02-python-data-analysis/outputs/exports/clean_data.csv"
EDA = WEEK / "outputs/eda_reports/day02"
REPORTS = WEEK / "reports"
KEYS = "region segment category sub_category sales profit quantity discount".split()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def fingerprint() -> str:
    return hashlib.sha256(SOURCE.read_bytes()).hexdigest()


def counts(df: pd.DataFrame) -> dict:
    """Separate extra occurrences from the number of groups and involved lines."""
    groups = df.groupby(KEYS, dropna=False, observed=True).size()
    repeated = groups[groups > 1]
    other = df.drop(columns="row_id")
    pair = df[other.duplicated(keep=False)]
    return {
        "rows": len(df),
        "full_duplicates": int(df.duplicated().sum()),
        "distinct_eight_field_combinations": len(groups),
        "repeated_groups": len(repeated),
        "rows_in_repeated_groups": int(repeated.sum()),
        "extra_eight_field_occurrences": int((repeated - 1).sum()),
        "extra_twenty_field_occurrences": int(other.duplicated().sum()),
        "candidate_row_ids": pair.row_id.tolist(),
    }


def contact_sheet() -> None:
    files = sorted((EDA / "autoviz").rglob("*.png"))
    require(len(files) == 6, "Expected six AutoViz charts")
    sheet = Image.new("RGB", (2400, 2460), "white")
    for i, file in enumerate(files):
        with Image.open(file) as image:
            tile = ImageOps.contain(image.convert("RGB"), (1180, 800))
            sheet.paste(tile, (1200 * (i % 2), 820 * (i // 2)))
    sheet.save(WEEK / "screenshots/W5D2_02_autoviz.jpg", quality=93)


def audit(df: pd.DataFrame, sha: str) -> None:
    info = json.loads((EDA / "source.json").read_text(encoding="utf-8"))
    require(info["sha256"] == sha, "EDA source fingerprint mismatch")
    require(
        df.shape == (9994, 21) and df.row_id.is_unique, "Check source dimensions or IDs"
    )
    stats = counts(df)
    print(json.dumps(stats, indent=2))
    require(stats["extra_eight_field_occurrences"] == 575, "Eight-field count changed")
    require(stats["extra_twenty_field_occurrences"] == 1, "Candidate count changed")
    pair = df[df.row_id.isin(stats["candidate_row_ids"])]
    print(
        pair[
            ["row_id", "order_id", "product_id", "quantity", "sales", "profit"]
        ].to_string(index=False)
    )
    profile = pd.read_csv(EDA / "profile.csv", index_col=0)
    means = {}
    for col in ("sales", "profit"):
        means[col] = math.fsum(df[col]) / len(df)
        require(
            math.isclose(float(profile.loc[col, "mean"]), means[col], abs_tol=1e-8),
            f"Profile mismatch: {col}",
        )
        print(f"{col} mean: {means[col]:.6f} | profile.csv PASS")
    stats.update(
        means=means,
        source_sha256=sha,
        decision="Retain both pending source confirmation",
    )
    (REPORTS / "w5d2_duplicate_audit.json").write_text(
        json.dumps(stats, indent=2), encoding="utf-8"
    )
    note = (
        "## Duplicate review\n\n"
        "All 9,994 row IDs are distinct. Eight report fields produced 9,419 unique "
        f"combinations with 575 extra occurrences across {stats['repeated_groups']} groups. "
        "Restoring the other twelve non-ID fields distinguishes 574 of those occurrences. "
        f"Rows {stats['candidate_row_ids']} agree on all 20 fields except row_id. "
        "Both are retained pending source confirmation. Removing one would change "
        f"sales by {-float(pair.sales.iloc[0]):+.4f} and profit by {-float(pair.profit.iloc[0]):+.4f}. "
        "No deduplication was applied. The count is for the source input, not individual plot samples.\n"
    )
    (WEEK / "docs/w5d2_duplicate_review.md").write_text(note, encoding="utf-8")
    contact_sheet()
    print("DAY 2 | Duplicate and profile checks passed. Visual review pending.")


def sql_path(path: Path) -> str:
    return "'" + path.as_posix().replace("'", "''") + "'"


QUERY = """
WITH monthly AS (
    SELECT strftime(CAST(order_date AS DATE), '%Y-%m') AS period,
           region, count(*) AS lines, sum(sales) AS revenue, sum(profit) AS profit
    FROM {source}
    WHERE sales >= 0
    GROUP BY 1, 2
), totals AS (
    SELECT period, sum(revenue) AS month_sales FROM monthly GROUP BY period
)
SELECT m.period, region, lines, revenue, profit,
       100.0 * revenue / nullif(month_sales, 0) AS share_pct,
       sum(revenue) OVER (PARTITION BY region ORDER BY m.period) AS running_sales
FROM monthly m JOIN totals t USING (period)
ORDER BY region, m.period
"""


def analytics(df: pd.DataFrame) -> None:
    import duckdb

    out = WEEK / "outputs/exports"
    out.mkdir(parents=True, exist_ok=True)
    data = df.loc[df.sales >= 0].copy()
    data["period"] = pd.to_datetime(data.order_date, errors="raise").dt.strftime(
        "%Y-%m"
    )
    ref = data.groupby(["region", "period"], as_index=False).agg(
        lines=("sales", "size"), revenue=("sales", "sum"), profit=("profit", "sum")
    )
    ref["share_pct"] = (
        100 * ref.revenue / ref.groupby("period").revenue.transform("sum")
    )
    ref["running_sales"] = ref.groupby("region").revenue.cumsum()
    require(
        ref.period.nunique() == 48 and ref.lines.sum() == 9994,
        "Period or row count mismatch",
    )
    with tempfile.TemporaryDirectory() as tmp, duckdb.connect(":memory:") as con:
        csv = f"read_csv_auto({sql_path(SOURCE)}, sample_size=-1)"
        path = sql_path(Path(tmp) / "lines.parquet")
        con.execute(
            f"COPY (SELECT order_date,region,sales,profit FROM {csv}) TO {path} (FORMAT PARQUET)"
        )
        for label, source in [("CSV", csv), ("Parquet", f"read_parquet({path})")]:
            result = con.execute(QUERY.format(source=source)).df()
            pd.testing.assert_frame_equal(
                result[ref.columns],
                ref,
                check_dtype=False,
                check_exact=False,
                rtol=0,
                atol=1e-6,
            )
            print(
                f"DuckDB {duckdb.__version__} | {label} vs Pandas PASS | {len(result)} groups"
            )
        result.to_csv(out / "w5d3_monthly_region.csv", index=False)
    print("DAY 3 | Real-data comparison passed. Large-file benchmarks still pending.")


def main() -> None:
    sha = fingerprint()
    df = pd.read_csv(SOURCE, dtype={"postal_code": str})
    audit(df, sha)
    analytics(df)
    require(sha == fingerprint(), "Source changed during the run")
    print("Source unchanged: PASS")


if __name__ == "__main__":
    main()
