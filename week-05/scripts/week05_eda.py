"""Run from week-05/scripts using the original project Python 3.11 environment."""

from __future__ import annotations

import hashlib
import html
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

WEEK = Path(__file__).resolve().parents[1]
REPORTS = WEEK / "reports"
DOCS = WEEK / "docs"
SHOTS = WEEK / "screenshots"
DATA = WEEK.parent / "week-02-python-data-analysis/outputs/exports/clean_data.csv"
OUT = WEEK / "outputs/eda_reports/day02"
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
NUM = FIELDS[-4:]


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf-8")


def verify_book(path: Path) -> None:
    cells = [c for c in read(path)["cells"] if c["cell_type"] == "code"]
    check(
        bool(cells) and all(c["execution_count"] is not None for c in cells),
        f"Unexecuted: {path}",
    )
    check(
        not any(o["output_type"] == "error" for c in cells for o in c["outputs"]),
        f"Notebook error: {path}",
    )


def matching_retry(path: Path, audit_path: Path, summary: dict, audit: list) -> bool:
    """Accept direct links or a strictly reconciled legacy Q08 retry."""
    review = read(path)
    retry_path = path.with_name("retry_audit.json")
    if review.get("status") != "PASS" or not retry_path.exists():
        return False
    recorded = review.get("baseline_audit_sha256")
    if recorded == digest(audit_path):
        return True
    if recorded != digest(retry_path):
        return False
    rows = read(retry_path)
    if len(rows) != 1 or rows[0].get("query_id") != "Q08":
        return False
    row = rows[0]
    if not (
        review.get("model") == summary["model"]
        and review.get("source_sha256") == summary["source_sha256"]
        and review.get("first_pass") == "9/10"
        and review.get("notebook") == "PASS"
        and review.get("resolved") == 10
        and review.get("sandbox", {}).get("network") == "none"
        and row.get("status") == "PASS"
        and review.get("original_q08") == audit[7]["actual"]
        and row.get("expected") == review.get("expected")
        and math.isclose(row["expected"], audit[7]["expected"], rel_tol=0, abs_tol=1e-7)
        and row.get("actual") == review.get("actual")
    ):
        return False
    print("Legacy retry reconciled by source, model, Q08 values and retry hash.")
    return True


def close_day1(df: pd.DataFrame) -> None:
    """Reconcile the original audit and a matching assisted retry, preserving both."""
    summary = read(REPORTS / "w5d1_validation.json")
    audit_path = REPORTS / "w5d1_query_audit.json"
    audit = read(audit_path)
    check(
        summary["source_sha256"] == digest(DATA) and summary["source_unchanged"],
        "Source changed",
    )
    check(
        summary["attempted_queries"] == 10 and summary["passed_queries"] == 9,
        "Unexpected baseline",
    )
    check(
        [r["query_id"] for r in audit] == [f"Q{i:02}" for i in range(1, 11)],
        "Incomplete audit",
    )
    check(
        all(
            r["status"] == ("INCORRECT" if i == 7 else "PASS")
            for i, r in enumerate(audit)
        ),
        "Unexpected audit",
    )
    folder = next(
        (
            p.parent
            for p in sorted((REPORTS / "q08").glob("*/review.json"), reverse=True)
            if matching_retry(p, audit_path, summary, audit)
        ),
        None,
    )
    check(folder is not None, "No successful Q08 retry for this audit")
    review = read(folder / "review.json")
    retry = read(folder / "retry_audit.json")[0]
    expected = float(df.sales.sum()) / int(df.order_id.nunique())
    check(
        review["source_sha256"] == digest(DATA) and review["model"] == summary["model"],
        "Retry mismatch",
    )
    check(
        review["orders"] == df.order_id.nunique() == 5009
        and review["notebook"] == "PASS",
        "Retry incomplete",
    )
    check(
        retry["query_id"] == "Q08" and retry["status"] == "PASS", "Retry audit mismatch"
    )
    check(
        all(
            math.isclose(float(x), expected, rel_tol=0, abs_tol=0.01)
            for x in [review["actual"], retry["actual"], audit[7]["expected"]]
        ),
        "AOV mismatch",
    )
    check(
        math.isclose(float(audit[7]["actual"]), float(df.sales.mean()), abs_tol=0.01),
        "Line average mismatch",
    )
    verify_book(WEEK / "notebooks/01_pandasai_analysis.ipynb")
    verify_book(folder / "q08_review.ipynb")
    write(
        REPORTS / "w5d1_reconciled.json",
        dict(
            first_pass="9/10",
            assisted_retry="Q08 PASS",
            resolved_across_attempts=10,
            model=review["model"],
            expected_aov=expected,
            retry_aov=review["actual"],
            source_sha256=digest(DATA),
            evidence=folder.relative_to(WEEK).as_posix(),
            status="Validated with assisted retry",
            current_baseline_sha256=digest(audit_path),
            retry_sha256=digest(folder / "retry_audit.json"),
            evidence_link=(
                "direct"
                if review["baseline_audit_sha256"] == digest(audit_path)
                else "legacy reconstruction; original baseline hash unavailable"
            ),
        ),
    )
    note = (
        "# Day 1 | Natural-language analysis with PandasAI\n\n"
        f"Using {review['model']} through Ollama, I checked ten answers against Pandas. "
        "9/10 matched on the first run (90%). Q08 averaged individual line items "
        f"(${df.sales.mean():.2f}). I grouped the 9,994 lines into 5,009 orders and asked "
        f"PandasAI to average their totals. Its result of ${expected:.2f} matched revenue "
        "divided by distinct orders. All ten questions were resolved across attempts. "
        "The original run remains unchanged. The retry used a pre-aggregated table.\n\n"
        f"Retry evidence: {folder.relative_to(WEEK).as_posix()}/review.json\n"
    )
    (DOCS / "w5d1_reconciliation.md").write_text(note, encoding="utf-8")
    print(
        f"DAY 1 VERIFIED | Original 9/10 | Assisted Q08 PASS | AOV ${expected:.2f} | 10 resolved"
    )


def worker(target: Path) -> None:
    """Generate fresh reports with only the isolated EDA environment."""
    os.environ["MPLBACKEND"] = "Agg"
    import sweetviz as sv
    from autoviz.AutoViz_Class import AutoViz_Class
    from PIL import Image, ImageStat

    data = pd.read_csv(DATA)[FIELDS].copy()
    report = sv.analyze([data.copy(), "Superstore"], pairwise_analysis="on")
    report.show_html(filepath=str(target / "sweetviz.html"), open_browser=False)
    charts = target / "autoviz"
    charts.mkdir()
    AutoViz_Class().AutoViz(
        filename="",
        dfte=data.copy(),
        verbose=2,
        chart_format="png",
        max_rows_analyzed=len(data),
        max_cols_analyzed=len(FIELDS),
        save_plot_dir=str(charts),
    )
    files = sorted(charts.rglob("*.png"))
    check(bool(files), "No AutoViz PNGs found")
    for file in files:
        with Image.open(file) as im:
            im.load()
            check(
                min(im.size) >= 100 and ImageStat.Stat(im.convert("L")).stddev[0] > 1,
                f"Unreadable or blank image: {file}",
            )
    (target / "requirements-eda.txt").write_text(
        subprocess.check_output(
            [sys.executable, "-m", "pip", "list", "--format=freeze"], text=True
        ),
        encoding="utf-8",
    )
    print("Verified AutoViz PNGs:", len(files))


def capture(path: Path, image: Path, sweet: bool = False) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = None
        for channel in ("msedge", "chrome", None):
            try:
                browser = pw.chromium.launch(channel=channel, headless=True)
                break
            except Exception:
                continue
        check(
            browser is not None, "Playwright could not launch Edge, Chrome or Chromium."
        )
        try:
            page = browser.new_page(viewport={"width": 1550, "height": 980})
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.route(
                "**/*",
                lambda route: (
                    route.continue_()
                    if route.request.url.startswith(("file:", "data:", "blob:"))
                    else route.abort()
                ),
            )
            page.goto(path.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            text = page.locator("body").inner_text().lower().replace(",", "")
            if sweet:
                import re

                compact = re.sub(r"[^a-z0-9]", "", text)
                check(
                    "9994" in compact
                    and all(f.replace("_", "") in compact for f in FIELDS),
                    "Sweetviz visible row count or field labels missing. Inspect sweetviz.html.",
                )
                check(not errors, f"Report browser errors: {errors[:2]}")
            else:
                check(
                    "9/10" in text and "458.61" in text,
                    "Day 1 summary rendering failed",
                )
            page.screenshot(path=str(image))
        finally:
            browser.close()


def build_book(folder: Path) -> None:
    import nbformat as nb
    from nbclient import NotebookClient

    book = nb.v4.new_notebook()
    book.cells = [
        nb.v4.new_markdown_cell(
            "# Superstore | Automated EDA\nReport review and independent reconciliation. Run week05_eda.py to regenerate the AutoViz and Sweetviz files."
        ),
        nb.v4.new_code_cell(
            "from pathlib import Path\nimport pandas as pd\n"
            "root = Path.cwd()\nif root.name == 'notebooks': root = root.parent\n"
            "d = pd.read_csv(root.parent / 'week-02-python-data-analysis/outputs/exports/clean_data.csv')\n"
            "assert d.shape == (9994,21) and d.isna().sum().sum() == 0 and not d.duplicated().any()\n"
            "assert abs(d.sales.sum()-2297200.86)<0.01 and abs(d.profit.sum()-286397.02)<0.01\n"
            "print('Source:',d.shape,'| Report: 9994 rows, 8 selected fields')\n"
            "print(d.groupby('region')[['sales','profit']].sum().round(2))\n"
            "print(d[['sales','profit','quantity','discount']].corr().round(3))"
        ),
        nb.v4.new_code_cell(
            "from IPython.display import Image, display\n"
            "folder = root / 'outputs/eda_reports/day02'\n"
            "display(Image(filename=str(folder/'sweetviz_preview.png'),width=850))\n"
            "display(Image(filename=str(next(iter(sorted((folder/'autoviz').rglob('*.png'))))),width=850))"
        ),
        nb.v4.new_markdown_cell(
            "AutoViz produces separate plots. Sweetviz provides an interactive profile. Pearson correlations describe linear associations only. The source contains order lines, so revenue per line differs from average order value."
        ),
    ]
    NotebookClient(
        book,
        timeout=120,
        kernel_name="python3",
        resources={"metadata": {"path": str(WEEK)}},
    ).execute()
    path = WEEK / "notebooks/02_automated_eda.ipynb"
    nb.write(book, path)
    verify_book(path)


def main() -> None:
    for p in (REPORTS, DOCS, SHOTS, OUT.parent):
        p.mkdir(exist_ok=True, parents=True)
    df = pd.read_csv(DATA)
    source_hash = digest(DATA)
    check(
        df.shape == (9994, 21)
        and not df.isna().any().any()
        and not df.duplicated().any(),
        "Source check failed",
    )
    if "--day2-only" not in sys.argv:
        close_day1(df)
    if "--day1" in sys.argv:
        return
    env = Path.home() / ".venvs/cynaris-week05-eda/Scripts/python.exe"
    if not env.is_file():
        raise FileNotFoundError(env)
    if "--review" not in sys.argv:
        if OUT.exists():
            raise FileExistsError(
                "Day 2 output exists. Use --review to validate without regenerating."
            )
        with tempfile.TemporaryDirectory(dir=OUT.parent) as tmp:
            stage = Path(tmp) / "day02"
            stage.mkdir()
            subprocess.run(
                [str(env), "-u", str(Path(__file__).resolve()), "--worker", str(stage)],
                cwd=tmp,
                check=True,
            )
            write(stage / "source.json", {"sha256": source_hash})
            stage.rename(OUT)
    check(
        read(OUT / "source.json")["sha256"] == digest(DATA) == source_hash,
        "Source changed",
    )
    if "--day2-only" not in sys.argv:
        notes = (DOCS / "w5d1_reconciliation.md").read_text(encoding="utf-8")
        summary = OUT / "day01_summary.html"
        summary.write_text(
            '<meta charset="utf-8"><style>body{font:26px/1.6 Segoe UI;margin:6%;max-width:1150px;color:#163451}h1{color:#00695c}</style><h1>Superstore | PandasAI validation</h1>'
            + html.escape(notes.split("\n\n", 1)[1]).replace("\n", "<br>"),
            encoding="utf-8",
        )
        capture(summary, SHOTS / "W5D1_01_reconciliation.png")
    capture(OUT / "sweetviz.html", OUT / "sweetviz_preview.png", True)
    import shutil

    shutil.copyfile(OUT / "sweetviz_preview.png", SHOTS / "W5D2_01_sweetviz.png")
    charts = sorted((OUT / "autoviz").rglob("*.png"))
    check(bool(charts), "No AutoViz evidence")
    df[FIELDS].describe(include="all").T.to_csv(OUT / "profile.csv")
    df[NUM].corr().to_csv(OUT / "correlations.csv")
    df.groupby("region")[["sales", "profit"]].sum().to_csv(OUT / "regions.csv")
    df.isna().sum().rename("missing").to_csv(OUT / "missing.csv")
    build_book(OUT)
    corr = df.discount.corr(df.profit)
    note = (
        "# Day 2 | Automated EDA\n\n"
        f"AutoViz saved {len(charts)} PNGs for individual review. Sweetviz combined distributions and associations in one HTML report. "
        "Both tools used 9,994 order lines and eight selected fields from the 21-column source. "
        "The source contained zero missing cells and zero duplicate rows.\n\n"
        f"Pandas measured a Pearson correlation of {corr:.3f} between discount and profit. "
        "This association does not establish a causal effect. Category and order size may influence it. "
        "Compare the same product groups before drawing conclusions about discount policy.\n\n"
        "Check the rendered charts visually and compare sales and profit means against profile.csv before submission.\n"
    )
    (DOCS / "w5d2_eda.md").write_text(note, encoding="utf-8")
    write(
        REPORTS / "w5d2_validation.json",
        dict(
            source_sha256=source_hash,
            source_shape=list(df.shape),
            selected_fields=FIELDS,
            missing=0,
            duplicates=0,
            charts=len(charts),
            browser_render="PASS",
            notebook="PASS",
            visual_review="PENDING",
        ),
    )
    print(note)
    print("DAY 2 | Automated checks passed | Visual review pending:", OUT)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]))
    else:
        main()
