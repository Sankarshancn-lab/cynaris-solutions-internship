"""Reconcile source data, then evaluate the frozen questions once each."""

import hashlib
import json
import sys
from contextlib import closing
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from day01.database import connect, scalar, schema, validate
from day01.reference import EXPECTED, QUESTIONS, answers, matches

WEEK = Path(__file__).resolve().parents[2]
DB = WEEK.parent / "database/internship.db"
CSV = WEEK.parent / "week-02-python-data-analysis/outputs/exports/clean_data.csv"


def check_data() -> None:
    """Compare SQLite and CSV against the seven verified DuckDB values."""
    values = answers(CSV)
    with closing(connect(DB)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        print(schema(db))
        row = db.execute("""
            SELECT COUNT(*), SUM(sales), SUM(profit), COUNT(DISTINCT order_id),
                   COUNT(DISTINCT customer_id), SUM(quantity),
                   SUM(sales) / COUNT(DISTINCT order_id)
            FROM order_items
        """).fetchone()
    for i, target in enumerate(EXPECTED):
        print(QUESTIONS[i], "SQLite:", row[i], "CSV:", values[i])
        if not all(matches(i, value, target) for value in (row[i], values[i])):
            raise ValueError(f"KPI mismatch at question {i + 1}")
    print("PASS: SQLite integrity and seven reference KPIs")


def evaluate() -> None:
    """Preserve first attempts in a new report on every run."""
    import sqlite3

    from sqlglot.errors import SqlglotError

    from day01.generator import MODEL, Baseline, api

    models = {item["name"]: item["digest"] for item in api("tags")["models"]}
    if MODEL not in models:
        raise RuntimeError(f"Missing local model {MODEL}")
    expected = answers(CSV)
    directory = WEEK / "reports/evaluation"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"baseline_{stamp}.jsonl"
    with closing(connect(DB)) as db, path.open("x", encoding="utf-8") as report:
        engine = Baseline(schema(db))
        metadata = {
            "model": MODEL,
            "digest": models[MODEL],
            "ollama": api("version"),
            "vanna": version("vanna"),
            "sqlglot": version("sqlglot"),
            "sha256": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (DB, CSV)
            },
            "schema": engine.ddl,
            "utc": stamp,
        }
        print(json.dumps(metadata), file=report, flush=True)
        print("READY", MODEL, "Vanna", version("vanna"), "SQLite read-only")
        correct = executed = 0
        for i, question in enumerate(QUESTIONS):
            record = {
                "question": question,
                "expected": expected[i],
                "correct": False,
                "executed": False,
                "sql": None,
                "actual": None,
                "error": None,
            }
            start = perf_counter()
            try:
                sql = engine.generate_sql(
                    question=question, allow_llm_to_see_data=False
                )
                record["sql"] = sql
                validate(sql)
                before_sql = perf_counter()
                actual = scalar(db, sql)
                record["sql_ms"] = round((perf_counter() - before_sql) * 1000, 2)
                record.update(
                    actual=actual,
                    executed=True,
                    correct=matches(i, actual, expected[i]),
                )
            except (
                OSError,
                ValueError,
                TypeError,
                KeyError,
                sqlite3.Error,
                SqlglotError,
            ) as exc:
                record["error"] = f"{type(exc).__name__}: {exc}"[:300]
            record["total_ms"] = round((perf_counter() - start) * 1000, 2)
            print(json.dumps(record), file=report, flush=True)
            print(
                i + 1,
                question,
                "\n",
                record["sql"],
                "\n",
                record["error"]
                or f"Actual {actual} | Expected {expected[i]} | Correct {record['correct']}",
                "|",
                record["total_ms"],
                "ms",
                flush=True,
            )
            correct += record["correct"]
            executed += record["executed"]
            if (
                i == 0
                and record["error"]
                and record["error"].startswith(
                    (
                        "URLError",
                        "HTTPError",
                        "TimeoutError",
                        "TypeError",
                        "AttributeError",
                    )
                )
            ):
                raise RuntimeError(f"First attempt failed. Inspect {path}")
        print(
            f"Executed {executed}/10 | Correct {correct}/10 | Accuracy {correct * 10}%"
        )
        print(path)
        if not executed:
            raise RuntimeError("No query executed successfully")


if __name__ == "__main__":
    check_data()
    if "--live" in sys.argv:
        evaluate()
