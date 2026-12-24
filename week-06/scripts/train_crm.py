"""Week 6 CRM retrieval and held-out, first-answer KPI validation."""

import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import time
from contextlib import closing
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

W = Path(__file__).resolve().parents[1]
LOCAL = W / "reports/environment"
DB = LOCAL / "crm/crm.db"
STORE = LOCAL / "chroma_crm"
OUT = W / "reports/evaluation"
NOTES = {
    "opportunities": "Total number of opportunities across all stages including open and closed deals.",
    "won": "Number of deals won successfully.",
    "lost": "Number of deals lost unsuccessfully.",
    "open_deals": "Unresolved opportunities, engaging plus prospecting.",
    "engaging": "Count of opportunities at the engaging stage.",
    "prospecting": "Count of opportunities at the prospecting stage.",
    "missing_account": "Count of opportunities with no assigned customer account.",
    "won_revenue": "Realized sales revenue in USD from deals closed won.",
    "average_won_deal": "Mean dollar amount per successful deal.",
    "win_rate_pct": "Percentage of closed deals won, on a 0 to 100 scale.",
    "loss_rate_pct": "Percentage of closed deals lost, on a 0 to 100 scale.",
    "open_list_price_proxy": "Estimated open pipeline at one unit of list price per open deal. Actual amounts unavailable.",
}
EXAMPLES = {
    "How many records lack an account?": "missing_account",
    "Count the deals currently engaging.": "engaging",
}
TESTS = {
    "How many sales opportunities are in our entire pipeline across all stages?": "opportunities",
    "How many deals did our team win?": "won",
    "How many opportunities ended in a loss?": "lost",
    "How many deals remain open across both active stages?": "open_deals",
    "How many leads are still in prospecting?": "prospecting",
    "What revenue did we realize from closed won deals in dollars?": "won_revenue",
    "What was the average dollar value of a won opportunity?": "average_won_deal",
    "Among closed deals, what was the win rate as a percentage?": "win_rate_pct",
    "What percentage of concluded opportunities did we lose?": "loss_rate_pct",
    "Estimate the open pipeline at one unit of list price per opportunity.": "open_list_price_proxy",
}
REAL = {"average_won_deal", "win_rate_pct", "loss_rate_pct"}
DDL = (
    "CREATE TABLE crm_kpis ("
    + ", ".join(k + (" REAL" if k in REAL else " INTEGER") for k in NOTES)
    + ");"
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(db):
    """Recompute the snapshot from raw tables and compare with view and Batch 1 evidence."""
    manifest = json.loads((OUT / "day05_crm.json").read_text(encoding="utf-8-sig"))
    digest = hashlib.sha256(DB.read_bytes()).hexdigest()
    require(digest == manifest["db_sha256"], "CRM file differs from Batch 1")
    require(
        db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity"
    )
    require(not db.execute("PRAGMA foreign_key_check").fetchall(), "Foreign keys")
    prices = dict(db.execute("SELECT product,sales_price FROM products"))
    rows = db.execute(
        "SELECT deal_stage,close_value,product,account IS NULL FROM sales_pipeline"
    ).fetchall()
    stages = [r[0] for r in rows]
    won = [v for s, v, _, _ in rows if s == "Won"]
    lost = stages.count("Lost")
    opened = [p for s, _, p, _ in rows if s in ("Engaging", "Prospecting")]
    require(
        (len(rows), len(won), lost, len(opened), sum(won))
        == (8800, 4238, 2473, 2089, 10005534),
        "Snapshot baseline",
    )
    values = {
        "opportunities": len(rows),
        "won": len(won),
        "lost": lost,
        "open_deals": len(opened),
        "engaging": stages.count("Engaging"),
        "prospecting": stages.count("Prospecting"),
        "missing_account": sum(r[3] for r in rows),
        "won_revenue": sum(won),
        "average_won_deal": sum(won) / len(won),
        "win_rate_pct": 100 * len(won) / (len(won) + lost),
        "loss_rate_pct": 100 * lost / (len(won) + lost),
        "open_list_price_proxy": sum(prices[p] for p in opened),
    }
    cur = db.execute("SELECT * FROM crm_kpis")
    (row,) = cur.fetchall()
    for source in (
        dict(zip([c[0] for c in cur.description], row, strict=True)),
        manifest["kpis"],
    ):
        require(source.keys() == values.keys() == NOTES.keys(), "Unexpected metrics")
        for k, v in values.items():
            require(
                math.isclose(source[k], v, rel_tol=0, abs_tol=1e-8), "Mismatch: " + k
            )
    print(
        "[PASS] Batch 1 | read-only database, source hash, integrity, foreign keys, 12 measures"
    )
    return values, digest


def validate(sql):
    """Allow a single direct column lookup. No free-form expressions or table changes."""
    import sqlglot
    from sqlglot import exp

    require(isinstance(sql, str) and len(sql) <= 300, "Missing or oversized SQL")
    match = re.fullmatch(
        r"\s*SELECT\s+([a-z_]+)\s+FROM\s+crm_kpis\s*;?\s*",
        sql,
        re.IGNORECASE | re.ASCII,
    )
    require(
        match is not None and match[1].lower() in NOTES,
        "Unsupported SQL shape or metric",
    )
    key = match[1].lower()
    statements = sqlglot.parse(sql, read="sqlite")
    require(
        len(statements) == 1 and isinstance(statements[0], exp.Select),
        "Expected one SELECT",
    )
    query = statements[0]
    require(
        len(query.expressions) == 1
        and isinstance(query.expressions[0], exp.Column)
        and query.expressions[0].name.lower() == key
        and query.find(exp.Table).name.lower() == "crm_kpis",
        "Parser mismatch",
    )
    return key


def execute(db, sql):
    key = validate(sql)
    end = time.monotonic() + 3
    db.set_progress_handler(lambda: int(time.monotonic() > end), 1000)
    try:
        result = db.execute(sql).fetchmany(2)
        require(
            len(result) == 1 and len(result[0]) == 1 and math.isfinite(result[0][0]),
            "Expected one numeric result",
        )
        return key, result[0][0]
    finally:
        db.set_progress_handler(None, 0)


def checks(db):
    invalid = [
        "DROP TABLE crm_kpis",
        "SELECT won FROM crm_kpis; SELECT lost FROM crm_kpis",
        "SELECT account FROM sales_pipeline",
        "SELECT * FROM crm_kpis",
        "SELECT bogus FROM crm_kpis",
        "SELECT won FROM crm_kpis UNION SELECT lost FROM crm_kpis",
        "SELECT 4238 FROM crm_kpis",
    ]
    for sql in invalid:
        try:
            validate(sql)
        except ValueError:
            continue
        raise RuntimeError("Guard accepted an invalid statement")
    for key in NOTES:
        execute(db, f"SELECT {key} FROM crm_kpis;")
    require(
        not set(TESTS).intersection(EXAMPLES)
        and not set(TESTS.values()).intersection(EXAMPLES.values()),
        "Example overlap",
    )
    print("[PASS] 12 permitted queries and 7 rejection checks")


def tokens(text):
    return set(re.findall("[a-z]+", text.lower())) - {
        "a",
        "the",
        "of",
        "and",
        "how",
        "what",
        "in",
        "is",
        "to",
        "our",
        "per",
        "from",
        "at",
        "on",
    }


def train():
    """Persist a local lexical retrieval index with no embedding model download."""
    import chromadb
    from chromadb.config import Settings

    docs = {k: k.replace("_", " ") + " | " + v for k, v in NOTES.items()}
    vocab = sorted(set().union(*(tokens(d) for d in docs.values())))

    def vector(text):
        words = tokens(text)
        return [float(w in words) for w in vocab] + [0.01]

    identity = json.dumps([docs, EXAMPLES, vocab], sort_keys=True).encode()
    name = "crm-kpis-" + hashlib.sha256(identity).hexdigest()[:16]
    client = chromadb.PersistentClient(
        path=str(STORE), settings=Settings(anonymized_telemetry=False)
    )
    index = client.get_or_create_collection(
        name, embedding_function=None, metadata={"hnsw:space": "cosine"}
    )
    pairs = {k: q for q, k in EXAMPLES.items()}
    index.upsert(
        ids=list(docs),
        documents=list(docs.values()),
        embeddings=[vector(s) for s in docs.values()],
        metadatas=[{"example": pairs.get(k, "")} for k in docs],
    )
    index = client.get_collection(name, embedding_function=None)
    require(index.count() == len(docs), "Unexpected index size")

    def retrieve(text):
        result = index.query(query_embeddings=[vector(text)], n_results=4)
        return result["ids"][0]

    for k, text in docs.items():
        require(retrieve(text)[0] == k, "Retrieval self-check: " + k)
    stored = index.get(include=["documents", "metadatas"])
    notes = dict(zip(stored["ids"], stored["documents"], strict=True))
    require(notes == docs, "Document readback differs")
    examples = [
        {"question": m["example"], "sql": f"SELECT {k} FROM crm_kpis;"}
        for k, m in zip(stored["ids"], stored["metadatas"], strict=True)
        if m["example"]
    ]
    examples.sort(key=lambda e: e["question"])
    require(len(examples) == 2, "Missing training pairs")
    print("[PASS] Chroma", name, "| 12 definitions, 2 examples, 12 self-checks")
    return name, retrieve, notes, examples


def evaluate(db, values, digest):
    from sqlglot.errors import SqlglotError

    from day01.generator import MODEL, Baseline, api

    models = {row["name"]: row["digest"] for row in api("tags")["models"]}
    require(MODEL in models, "Required Ollama model missing: " + MODEL)
    name, retrieve, notes, examples = train()

    class CRM(Baseline):
        def get_similar_question_sql(self, question, **kwargs):
            return examples

        def get_related_documentation(self, question, **kwargs):
            self.hits = retrieve(question)
            return [
                "crm_kpis contains one row of already computed totals. Return exactly SELECT column_name FROM crm_kpis; Substitute one actual column. No alias, expression, filter, LIMIT or explanation."
            ] + [notes[k] for k in self.hits]

        def extract_sql(self, llm_response, **kwargs):
            text = llm_response.strip()
            block = re.fullmatch(
                r"```(?:sql|sqlite)?\s*(.*?)\s*```", text, re.IGNORECASE | re.DOTALL
            )
            return block[1] if block else text

    engine = CRM(DDL)
    engine.config["initial_prompt"] = (
        "Return one SQLite SELECT of one existing column from crm_kpis. Each measure is precomputed. Output only SQL."
    )
    attempts = []
    for q, expected in TESTS.items():
        start = time.perf_counter()
        record = {
            "question": q,
            "expected_metric": expected,
            "expected": values[expected],
            "executed": False,
            "correct": False,
        }
        engine.hits = []
        try:
            sql = engine.generate_sql(question=q, allow_llm_to_see_data=False)
            key, value = execute(db, sql)
            record.update(
                sql=sql,
                metric=key,
                actual=value,
                executed=True,
                correct=key == expected
                and math.isclose(value, values[expected], rel_tol=0, abs_tol=1e-8),
            )
        except (
            ValueError,
            TypeError,
            sqlite3.Error,
            SqlglotError,
            OSError,
            KeyError,
            AttributeError,
            IndexError,
        ) as exc:
            record["error"] = (
                type(exc).__name__ + ": " + str(exc)[:120]
                if type(exc) is ValueError
                else type(exc).__name__
            )
        record.update(
            retrieved=engine.hits,
            elapsed_ms=round((time.perf_counter() - start) * 1000, 2),
        )
        attempts.append(record)
        print(
            len(attempts),
            expected,
            "=>",
            record.get("sql", record.get("error")),
            "| correct",
            record["correct"],
            flush=True,
        )
    correct = sum(r["correct"] for r in attempts)
    executed = sum(r["executed"] for r in attempts)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    path = OUT / f"day05_vanna_{stamp}.json"
    report = {
        "utc": stamp,
        "db_sha256": digest,
        "model": MODEL,
        "model_digest": models[MODEL],
        "collection": name,
        "versions": {p: version(p) for p in ("vanna", "chromadb", "sqlglot")},
        "examples": examples,
        "retrieval": "binary word vectors, cosine, four nearest definitions",
        "attempts": attempts,
        "executed": executed,
        "correct": correct,
        "total": len(attempts),
        "accuracy_pct": 100 * correct / len(attempts),
    }
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("Report:", path)
    print(
        f"Executed {executed}/10 | Correct {correct}/10 | Accuracy {report['accuracy_pct']:.1f}%"
    )
    if correct != len(attempts):
        raise SystemExit(
            "Review missed questions before Batch 3. The evidence is saved."
        )
    print("[PASS] Day 5 Batch 2 | 10 first-answer KPI checks")


def main():
    require(
        DB.is_file() and (OUT / "day05_crm.json").is_file(), "Batch 1 files missing"
    )
    sys.path.insert(0, str(W / "src"))
    os.environ["ANONYMIZED_TELEMETRY"] = "False"
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True, timeout=3)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        values, digest = verify(db)
        checks(db)
        evaluate(db, values, digest)


if __name__ == "__main__":
    main()
