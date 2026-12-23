"""Run a separate, auditable order-level Q08 retry from week-05/scripts."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd


def order_totals(data: pd.DataFrame) -> pd.DataFrame:
    """Sum all line items for each order, retaining no identifiers."""
    if data.empty or data[["order_id", "sales"]].isna().any().any():
        raise ValueError("Empty or incomplete order data.")
    totals = data.groupby("order_id", sort=False)["sales"].sum()
    if not math.isclose(
        float(totals.sum()), float(data.sales.sum()), abs_tol=1e-6, rel_tol=0
    ):
        raise ValueError("Revenue changed during grouping.")
    return totals.rename("order_total").reset_index(drop=True).to_frame()


def check_baseline(mod, data: pd.DataFrame, audit: list, summary: dict) -> float:
    """Check all original results against the same source before reusing them."""
    cases = mod.build_queries(data)
    if (
        summary["source_sha256"] != mod.fingerprint(mod.SOURCE)
        or not summary["source_unchanged"]
        or summary["model"] != mod.MODEL
        or summary["attempted_queries"] != 10
        or summary["passed_queries"] != 9
        or summary["notebook_status"] != "PASS"
        or summary["runtime_error"]
        or len(audit) != 10
        or len(cases) != 10
    ):
        raise ValueError("Expected the original 9/10 run on the same dataset.")
    for case, row in zip(cases, audit, strict=True):
        correct = mod.compare_answers(case.expected, row["actual"], case.tolerance)
        target = "INCORRECT" if case.query_id == "Q08" else "PASS"
        if (
            row["query_id"] != case.query_id
            or row["status"] != target
            or correct != (target == "PASS")
        ):
            raise ValueError(f"Unexpected baseline at {case.query_id}")
    return float(data.sales.sum()) / data.order_id.nunique()


def notebook(folder: Path) -> None:
    """Execute a separate review notebook using the original notebook environment."""
    import nbformat as nb
    from nbclient import NotebookClient

    book = nb.v4.new_notebook()
    book.cells = [
        nb.v4.new_markdown_cell(
            "# Average order value | Q08 follow-up\n"
            "The original evaluation scored 9/10. The first answer matched mean "
            "line-item sales. For the retry, Pandas grouped sales by order ID "
            "and PandasAI was asked for the average of these order totals. "
            "The original run and this assisted retry are reported separately."
        ),
        nb.v4.new_code_cell(
            "from pathlib import Path\nimport json\nimport pandas as pd\n"
            "review = json.loads(Path('review.json').read_text(encoding='utf-8'))\n"
            "df = pd.read_csv(Path('../../../..') / 'week-02-python-data-analysis' "
            "/ 'outputs/exports/clean_data.csv')\n"
            "expected = df.sales.sum() / df.order_id.nunique()\n"
            "assert abs(expected - review['expected']) < 1e-6\n"
            "print('Original result: 9/10')\n"
            "print('Mean line item:', round(df.sales.mean(), 2))\n"
            "print('Average order:', round(expected, 2))\n"
            "print('Q08 retry:', review['actual'], review['status'])\n"
            "print('Questions resolved across attempts:', review['resolved'], '/10')"
        ),
    ]
    NotebookClient(
        book,
        timeout=120,
        kernel_name="python3",
        resources={"metadata": {"path": str(folder)}},
    ).execute()
    nb.write(book, folder / "q08_review.ipynb")
    nb.validate(nb.read(folder / "q08_review.ipynb", as_version=4))


def main() -> int:
    import pandasai_analysis as mod

    data = mod.load_dataset()
    summary = json.loads(mod.VALIDATION_FILE.read_text(encoding="utf-8"))
    audit = json.loads(mod.AUDIT_FILE.read_text(encoding="utf-8"))
    expected = check_baseline(mod, data, audit, summary)
    totals = order_totals(data)
    if len(totals) != 5009 or not math.isclose(
        totals.order_total.mean(), expected, rel_tol=0, abs_tol=1e-6
    ):
        raise ValueError("Order totals failed reconciliation.")
    print(f"Baseline 9/10 | {len(totals)} orders | Expected AOV ${expected:.2f}")
    print(
        "Original Q08 code (audit only):",
        ascii(audit[7].get("generated_code", ""))[:800],
    )
    mod.verify_ollama()
    if mod.run_command("docker", "info", "--format", "{{.OSType}}") != "linux":
        raise RuntimeError("Start Docker Desktop in Linux container mode.")
    folder = mod.REPORTS / "q08" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    # Route every save from the existing runner to this attempt's own folder.
    mod.RESULT_FILE = folder / "retry.csv"
    original_audit_hash = mod.fingerprint(mod.AUDIT_FILE)
    mod.AUDIT_FILE = folder / "retry_audit.json"
    question = (
        "Each row is one complete order. What is the average order value? "
        "Compute the arithmetic mean of the order_total column across all rows. "
        "Return a single number."
    )
    case = mod.QueryCase("Q08", question, float(expected))
    rows, log = [], []
    print("Retry evidence:", folder)
    sandbox = mod.execute_ai_queries(totals, [case], rows, log)
    if len(rows) != 1 or len(log) != 1 or sandbox["network"] != "none":
        raise RuntimeError("Incomplete retry evidence.")
    if mod.fingerprint(mod.SOURCE) != summary["source_sha256"]:
        raise RuntimeError("Source changed during evaluation.")
    row = rows[0]
    passed = row["status"] == "PASS" and mod.compare_answers(
        float(expected), row["actual"], 0.01
    )
    review = {
        "model": mod.MODEL,
        "source_sha256": summary["source_sha256"],
        "baseline_audit_sha256": original_audit_hash,
        "first_pass": "9/10",
        "original_q08": audit[7]["actual"],
        "method": "Pandas sums sales per order. PandasAI computes mean order_total.",
        "orders": len(totals),
        "expected": float(expected),
        "actual": row["actual"],
        "status": row["status"],
        "resolved": 9 + int(passed),
        "sandbox": sandbox,
        "notebook": "PENDING",
    }
    review_path = folder / "review.json"
    mod.write_json(review_path, review)
    python = mod.ROOT / ".venv" / "Scripts" / "python.exe"
    subprocess.run(
        [str(python), str(Path(__file__).resolve()), "--notebook", str(folder)],
        check=True,
        timeout=240,
    )
    review["notebook"] = "PASS"
    mod.write_json(review_path, review)
    print("Original accuracy: 90% | Assisted Q08:", row["status"])
    print("Resolved across attempts:", review["resolved"], "/10")
    print("Review notebook: PASS | Source unchanged: PASS")
    print(review_path)
    return 0 if passed else 1


if __name__ == "__main__":
    os.environ["PYTHONUTF8"] = "1"
    if len(sys.argv) == 3 and sys.argv[1] == "--notebook":
        notebook(Path(sys.argv[2]))
    else:
        raise SystemExit(main())
