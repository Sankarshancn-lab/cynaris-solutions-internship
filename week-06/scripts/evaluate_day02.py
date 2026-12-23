"""Day 2 domain retrieval evaluation and evidence generation."""

import hashlib
import json
import os
import sqlite3
import statistics
import subprocess
import sys
import time
from contextlib import closing
from datetime import UTC, datetime
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()
W = HERE.parents[1]

E = W / "reports/evaluation"

B = E / "baseline_20261223T185825622877Z.jsonl"

T = HERE.with_name("train_day02.py")

V = Path.home() / "Vanna AI/.venv/Scripts/python.exe"

DB = W.parent / "database/internship.db"

CSV = W.parent / "week-02-python-data-analysis/outputs/exports/clean_data.csv"

STORE = W / "reports/environment/chroma_day02"


def sha(path):
    """Calculate a source integrity hash."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def run(*args):
    subprocess.run(args, cwd=W, check=True)


def evaluate(path, meta, old, expected, key):
    """Execute genuine AI-generated SQL using retrieved knowledge."""

    import chromadb
    from chromadb.config import Settings
    from sqlglot.errors import SqlglotError
    from train_day02 import Trained

    from day01.database import connect, scalar, schema, validate
    from day01.generator import MODEL, api
    from day01.reference import matches

    client = chromadb.PersistentClient(
        path=str(STORE),
        settings=Settings(anonymized_telemetry=False),
    )

    index = client.get_collection(
        "w6-domain-" + key,
        embedding_function=None,
    )

    models = {model["name"]: model["digest"] for model in api("tags")["models"]}

    require(
        MODEL == meta["model"] and models.get(MODEL) == meta["digest"],
        "Ollama model missing or changed",
    )

    require(
        api("version") == meta["ollama"],
        "Ollama version changed",
    )

    with closing(connect(DB)) as db:
        require(
            schema(db) == meta["schema"],
            "Database schema changed",
        )

        engine = Trained(
            schema(db),
            index,
        )

        print("=" * 70)
        print("DAY 2 - POST-TRAINING AI EVALUATION")
        print("=" * 70)

        with path.open(
            "x",
            encoding="utf-8",
        ) as report:
            for index_number, item in enumerate(old):
                question = item["question"]

                row = {
                    "question": question,
                    "expected": expected[index_number],
                    "sql": None,
                    "actual": None,
                    "executed": False,
                    "correct": False,
                    "error": None,
                    "sql_ms": None,
                }

                started = time.perf_counter()

                try:
                    sql = engine.generate_sql(
                        question=question,
                        allow_llm_to_see_data=False,
                    )

                    row["sql"] = sql

                    validate(sql)

                    query_started = time.perf_counter()

                    actual = scalar(db, sql)

                    row.update(
                        actual=actual,
                        executed=True,
                        sql_ms=round(
                            1000 * (time.perf_counter() - query_started),
                            2,
                        ),
                        correct=matches(
                            index_number,
                            actual,
                            expected[index_number],
                        ),
                    )

                except (
                    ValueError,
                    TypeError,
                    SqlglotError,
                    sqlite3.Error,
                ) as error:
                    row["error"] = (f"{type(error).__name__} {error}")[:240]

                row["total_ms"] = round(
                    1000 * (time.perf_counter() - started),
                    2,
                )

                print(
                    json.dumps(
                        row,
                        allow_nan=False,
                    ),
                    file=report,
                    flush=True,
                )

                print()
                print(
                    f"Question {index_number + 1}:",
                    question,
                )
                print("SQL:", row["sql"])
                print("Expected:", row["expected"])
                print("Actual:", row["actual"])
                print("Correct:", row["correct"])
                print("Latency:", row["total_ms"], "ms")

                if row["error"]:
                    print("Error:", row["error"])

                print("-" * 70, flush=True)


def worker():
    """Validate training data and evaluate the same ten questions."""

    from importlib.metadata import version

    from train_day02 import EXAMPLES, NOTES, VOCAB

    from day01.reference import QUESTIONS, answers, matches

    meta, *old = map(
        json.loads,
        B.read_text("utf-8").splitlines(),
    )

    manifest = json.loads((E / "day01_evidence.json").read_text("utf-8"))

    require(
        sha(B) == manifest["baseline_sha256"],
        "Baseline report changed",
    )

    print("[PASS] Baseline integrity verified")

    for path in (DB, CSV):
        require(
            sha(path) == meta["sha256"][path.name],
            f"Source changed: {path.name}",
        )

        print("[PASS]", path.name)

    for package in ("vanna", "sqlglot"):
        require(
            version(package) == meta[package],
            f"Changed version of {package}",
        )

    expected = answers(CSV)

    require(
        tuple(row["question"] for row in old) == QUESTIONS and len(old) == 10,
        "Evaluation question set changed",
    )

    documents = [
        json.dumps(
            {
                "question": question,
                "sql": sql,
            },
            sort_keys=True,
        )
        for question, sql in EXAMPLES
    ]

    key = hashlib.sha256(json.dumps([documents, NOTES, VOCAB]).encode()).hexdigest()[
        :16
    ]

    retrieval_report = E / f"retrieval_{key}.json"

    if not retrieval_report.exists() or not (STORE / "chroma.sqlite3").exists():
        print("Building persistent knowledge collection")

        run(
            sys.executable,
            T,
            "--build",
        )

    print("Validating persistent retrieval")

    run(
        sys.executable,
        T,
    )

    info = json.loads(retrieval_report.read_text("utf-8"))

    require(
        info["validated_examples"] == info["self_retrieval"] == 6
        and info["retrieved"][0]["question"] == EXAMPLES[1][0],
        "Retrieval verification failed",
    )

    print("[PASS] Six SQL examples validated")
    print("[PASS] Six retrieval checks passed")
    print("[PASS] Paraphrase retrieval passed")
    print("[PASS] Persistent storage verified")

    path = E / f"trained_{key}.jsonl"

    if not path.exists():
        print(
            "Starting ten live evaluation questions",
            flush=True,
        )

        evaluate(
            path,
            meta,
            old,
            expected,
            key,
        )

    else:
        print("Reusing preserved evaluation:", path)

    new = list(
        map(
            json.loads,
            path.read_text("utf-8").splitlines(),
        )
    )

    require(
        len(new) == 10,
        f"Partial evaluation preserved. Inspect {path}",
    )

    for group in (old, new):
        for index, row in enumerate(group):
            correct = row["executed"] and matches(
                index,
                row["actual"],
                expected[index],
            )

            require(
                row["question"] == QUESTIONS[index]
                and row["correct"] == correct
                and matches(
                    index,
                    row["expected"],
                    expected[index],
                ),
                f"Evaluation mismatch Q{index + 1}",
            )

    require(
        sum(row["correct"] for row in old) == 9,
        "Unexpected baseline accuracy",
    )

    require(
        any(row["executed"] for row in new),
        "No trained SQL executed. Inspect evaluation report.",
    )

    print("[PASS] Evaluation results verified")

    key_file = W / "reports/environment/day02_key.txt"

    key_file.write_text(
        key,
        encoding="utf-8",
    )


def render(key):
    """Generate comparison documentation and browser screenshots."""

    from playwright.sync_api import Error, sync_playwright

    meta, *old = map(
        json.loads,
        B.read_text("utf-8").splitlines(),
    )

    result = E / f"trained_{key}.jsonl"

    new = list(
        map(
            json.loads,
            result.read_text("utf-8").splitlines(),
        )
    )

    retrieval = E / f"retrieval_{key}.json"

    info = json.loads(retrieval.read_text("utf-8"))

    folder = W / "screenshots/day_02"

    folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    docs = W / "docs"

    docs.mkdir(exist_ok=True)

    scores = [sum(row["correct"] for row in group) * 10 for group in (old, new)]

    title = (
        f"{scores[0]}% to {scores[1]}% ({scores[1] - scores[0]:+d} percentage points)"
    )

    print()
    print("=" * 70)
    print("BASELINE VS POST-TRAINING RESULTS")
    print("=" * 70)
    print(title)

    summary = []

    for label, group in zip(
        ("Baseline", "Retrieval"),
        (old, new),
        strict=True,
    ):
        times = [row["total_ms"] for row in group]

        executed = sum(row["executed"] for row in group)

        output = (
            f"{label} | "
            f"{executed}/10 executed | "
            f"Mean {statistics.mean(times):.2f} ms | "
            f"Median {statistics.median(times):.2f} ms"
        )

        summary.append(output)

        print(output)

    lines = []

    for index, (before, after) in enumerate(
        zip(old, new, strict=True),
        1,
    ):
        if before["correct"] == after["correct"]:
            change = "Correct" if after["correct"] else "Miss"

        else:
            change = "Improved" if after["correct"] else "Regressed"

        line = (
            f"{index:02}  {change}  |  {after['question']}  |  {after['total_ms']} ms"
        )

        lines.append(line)

        print(line)

    first = [
        "6 SQL examples executed and 6 self-lookups passed",
        "Persistent collection reopened: " + info["collection"],
        "Probe: " + info["probe"],
        "Top match: " + info["retrieved"][0]["question"],
        *info["notes"],
    ]

    second = [
        *summary,
        *lines,
        "Q7 SQL: " + str(new[6]["sql"]),
        (f"Q7 actual {new[6]['actual']} / expected {new[6]['expected']:.4f}"),
    ]

    shots = []

    print()
    print("GENERATING PROFESSIONAL SCREENSHOTS")

    with sync_playwright() as playwright:
        for channel in (
            "msedge",
            "chrome",
            None,
        ):
            try:
                browser = playwright.chromium.launch(
                    channel=channel,
                    headless=True,
                )

                break

            except Error:
                continue

        else:
            raise SystemExit("No usable browser. Evaluation results retained.")

        page = browser.new_page(
            offline=True,
            viewport={
                "width": 1480,
                "height": 760,
            },
        )

        for name, heading, items in [
            (
                "01_training_validation",
                "Domain retrieval validation",
                first,
            ),
            (
                "02_accuracy_comparison",
                title,
                second,
            ),
        ]:
            image = folder / f"W6D2_{name}.png"

            cards = "".join(f"<p>{escape(item)}</p>" for item in items)

            style = """
            <style>
            body {
                margin: 0;
                color: #143451;
                background: #eef3f7;
                font: 21px Arial;
            }
            main {
                padding: 36px;
            }
            header {
                background: #102a43;
                color: white;
                padding: 26px;
                border-radius: 14px;
            }
            h1 {
                margin: 12px 0;
            }
            p {
                padding: 13px;
                background: white;
                margin: 9px 0;
                border-left: 6px solid teal;
                border-radius: 7px;
                overflow-wrap: anywhere;
            }
            </style>
            """

            page.set_content(
                style
                + "<main><header>"
                + "CYNARIS SOLUTIONS / P74 / WEEK 06 / DAY 02"
                + f"<h1>{escape(heading)}</h1>"
                + f"{key}</header>"
                + cards
                + "</main>"
            )

            page.locator("main").screenshot(path=str(image))

            require(
                image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"),
                "Invalid screenshot",
            )

            shots.append(image)

            print("[CAPTURED]", image.name)

        browser.close()

    print()
    print("GENERATING TECHNICAL DOCUMENTATION")

    md = docs / "day02.md"

    text = [
        "# Day 2 | Domain SQL retrieval",
        "## " + title,
        *summary,
        "## Objective",
        (
            "Evaluate whether domain-specific knowledge and retrieved "
            "SQL examples improve natural language SQL generation."
        ),
        "## Methodology",
        (
            "Vanna used six separate SQL examples, local word-overlap "
            "vectors in ChromaDB and three domain knowledge notes. "
            "The language model weights remained unchanged."
        ),
        (
            "The generator received the approved database schema "
            "and up to two retrieved examples per question."
        ),
        "## Evaluation methodology",
        (
            "The same ten questions were scored against independent "
            "CSV reference answers. Counts must match exactly and "
            "monetary metrics are compared to two decimal places."
        ),
        (
            "Blocked or incorrect SQL queries count as unsuccessful "
            "attempts. No automatic model retries are used."
        ),
        "## Retrieval validation",
        *first,
        "## Question-level results",
        *lines,
        "## Average order value analysis",
        (
            "The Day 1 baseline used AVG(sales). The reference "
            "calculation divides total sales by distinct orders."
        ),
        "Day 2 generated SQL: " + str(new[6]["sql"]),
        second[-1],
        "## Limitations",
        (
            "Day 1 exposed the order-grain error. The new domain "
            "notes explicitly address it. This is a targeted "
            "regression comparison. Independent generalization "
            "requires additional unseen business questions."
        ),
        (
            "The retrieval implementation uses lexical similarity. "
            "Response latency includes generation and SQL execution. "
            "Model warm-up may affect timing."
        ),
        "## Reproduction",
        (
            "Run python week-06/scripts/evaluate_day02.py from "
            "the internship repository root with the development "
            "environment active. Completed evaluation results "
            "are preserved and reused."
        ),
        "## Technology stack",
        f"Model: {meta['model']}",
        f"Vanna: {meta['vanna']}",
        f"ChromaDB: {info['chromadb']}",
        f"SQLGlot: {meta['sqlglot']}",
        "## Evaluation evidence",
        *[
            f"[{path.name}](../reports/evaluation/{path.name})"
            for path in (
                B,
                retrieval,
                result,
            )
        ],
        "## Screenshots",
        *[f"![{path.stem}](../screenshots/day_02/{path.name})" for path in shots],
    ]

    md.write_text(
        "\n\n".join(text) + "\n",
        encoding="utf-8",
    )

    evidence = {
        "verified": datetime.now(UTC).isoformat(),
        "baseline_accuracy": scores[0],
        "trained_accuracy": scores[1],
        "improvement_percentage_points": (scores[1] - scores[0]),
        "questions": 10,
        "training_examples": 6,
        "screenshots": len(shots),
        "files": {
            path.relative_to(W).as_posix(): sha(path)
            for path in [
                B,
                T,
                HERE,
                retrieval,
                result,
                md,
                *shots,
            ]
        },
    }

    manifest = E / "day02_evidence.json"

    manifest.write_text(
        json.dumps(
            evidence,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print("[PASS] Documentation:", md)
    print("[PASS] Evidence manifest:", manifest)
    print("[PASS] Screenshots:", folder)

    print()
    print("=" * 70)
    print("DAY 2 EVALUATION AND REPORTING COMPLETE")
    print("=" * 70)

    print("Baseline accuracy:", scores[0], "%")
    print("Day 2 accuracy:", scores[1], "%")
    print(
        "Change:",
        scores[1] - scores[0],
        "percentage points",
    )


if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker()

    else:
        require(
            V.exists() and T.exists(),
            "Missing Vanna interpreter or training script",
        )

        print("=" * 70)
        print("DAY 2 PRE-FLIGHT VALIDATION")
        print("=" * 70)

        run(
            sys.executable,
            "scripts/run_day01.py",
            "--check-only",
        )

        run(
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--isolated",
            T,
        )

        os.environ.update(
            PYTHONPATH=str(W / "src"),
            PYTHONDONTWRITEBYTECODE="1",
            ANONYMIZED_TELEMETRY="False",
            PYTHONUTF8="1",
        )

        run(
            V,
            HERE,
            "--worker",
        )

        key_file = W / "reports/environment/day02_key.txt"

        render(key_file.read_text("utf-8"))

        run(
            "git",
            "status",
            "--short",
            "--untracked-files=all",
            "--",
            ".",
        )
