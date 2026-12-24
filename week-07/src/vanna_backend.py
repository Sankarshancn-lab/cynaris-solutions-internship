import hashlib
import json
import math
import os
import re
import urllib.request
from pathlib import Path

from sql_catalog import inspect_scope, validate_question
from sql_security import execute_readonly, validate_sql

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "reports" / "vanna_store"
MODEL = "qwen2.5-coder:3b"
URL = "http://127.0.0.1:11434/api/chat"

TRAINING = {
    "Superstore": [
        ("Compute the combined sales amount.", "SELECT SUM(sales) AS total_revenue FROM order_items"),
        ("Compute total earnings on all items.", "SELECT SUM(profit) AS total_profit FROM order_items"),
        ("What is the combined monetary loss on loss-making order lines?", "SELECT COALESCE(-SUM(profit),0) AS total_loss FROM order_items WHERE profit < 0"),
        ("Find the most profitable sales territory.", "SELECT region, SUM(profit) AS total_profit FROM order_items GROUP BY region ORDER BY total_profit DESC LIMIT 1"),
        ("Rank five product names by total sales.", "SELECT product_name, SUM(sales) AS total_sales FROM order_items GROUP BY product_name ORDER BY total_sales DESC LIMIT 5"),
        ("Show revenue totals by calendar month.", "SELECT STRFTIME('%Y-%m', order_date) AS month, SUM(sales) AS revenue FROM order_items GROUP BY month ORDER BY month"),
        ("List all products whose combined profit is below zero.", "SELECT product_name, SUM(profit) AS total_profit FROM order_items GROUP BY product_name HAVING SUM(profit) < -0.000000001 ORDER BY total_profit ASC"),
        ("Rank categories by percentage profit margin.", "SELECT category, 100.0 * SUM(profit) / NULLIF(SUM(sales),0) AS margin_pct FROM order_items GROUP BY category ORDER BY margin_pct DESC"),
        ("How many unique order identifiers exist?", "SELECT COUNT(DISTINCT order_id) AS orders FROM order_items"),
        ("Show total sales grouped by customer segment.", "SELECT segment, SUM(sales) AS total_sales FROM order_items GROUP BY segment ORDER BY total_sales DESC"),
    ],
    "NSE 500": [
        ("Count listed company records.", "SELECT COUNT(*) AS company_count FROM nse500_companies"),
        ("Rank industries by number of listed companies.", "SELECT industry, COUNT(*) AS companies FROM nse500_companies GROUP BY industry ORDER BY companies DESC"),
        ("Show the leading industry together with its number of listed companies.", "SELECT industry, COUNT(*) AS companies FROM nse500_companies GROUP BY industry ORDER BY companies DESC LIMIT 1"),
        ("Count companies by security series.", "SELECT series, COUNT(*) AS companies FROM nse500_companies GROUP BY series ORDER BY companies DESC"),
    ],
}
DOCS = {
    "Superstore": [
        "Use only order_items. Each row is one order line, not a whole order. Revenue is SUM(sales); profit is SUM(profit); count unique orders with COUNT(DISTINCT order_id). Total loss means the positive magnitude of losses on negative-profit order lines: COALESCE(-SUM(profit),0) WHERE profit < 0. WHERE filters individual rows; aggregate filters use HAVING. Never place SUM or another aggregate inside WHERE.",
        "Calendar-month analysis uses STRFTIME('%Y-%m', order_date). Use order_date for sales, not ship_date. Return month chronologically.",
        "Product analysis uses product_name unless explicitly asked for IDs. Rank descending for highest/top, ascending for lowest. Apply LIMIT only when the question asks for a ranking or row count. Negative aggregate profit uses HAVING SUM(profit) < -0.000000001 to remove numerical zero noise.",
        "Profit margin in percent = 100.0 * SUM(profit) / NULLIF(SUM(sales),0), not AVG(row-level profit margin). For category highest margin, order descending and LIMIT 1.",
    ],
    "NSE 500": [
        "Use only nse500_companies. Each row is a listed company. symbol is the primary key. Count companies with COUNT(*). Industry counts group by industry. This table has no sales or profit.",
        "For largest industry by number of companies, GROUP BY industry, ORDER BY COUNT(*) DESC, LIMIT 1. When asked to return the number as well, SELECT industry, COUNT(*) AS companies.",
    ],
}


class LocalHashEmbedding:
    # Deterministic lexical vectors: no remote embedding API or model download.
    def __call__(self, input):
        vectors = []
        for text in input:
            words = re.findall(r"[a-z0-9_]+", str(text).casefold())
            features = words + [a + " " + b for a, b in zip(words, words[1:])]
            v = [0.0] * 384
            for word in features:
                d = hashlib.blake2b(word.encode(), digest_size=8).digest()
                pos = int.from_bytes(d, "little") % len(v)
                v[pos] += 1.0
            norm = math.sqrt(sum(x*x for x in v)) or 1.0
            vectors.append([x/norm for x in v])
        return vectors

    @staticmethod
    def name():
        return "cia-local-hash-384-v1"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def create_vanna(scope):
    # These are the genuine existing Vanna classes, not a replacement SQL generator.
    os.environ["ANONYMIZED_TELEMETRY"] = "False"
    from vanna.chromadb import ChromaDB_VectorStore
    from vanna.ollama import Ollama

    catalog = inspect_scope(scope)
    seed = json.dumps([catalog["ddl"], DOCS[scope], TRAINING[scope], "hash-v1"], sort_keys=True)
    path = STORE / (catalog["table"] + "_" + hashlib.sha256(seed.encode()).hexdigest()[:16])
    path.mkdir(parents=True, exist_ok=True)

    class LocalVanna(ChromaDB_VectorStore, Ollama):
        def __init__(self, config):
            ChromaDB_VectorStore.__init__(self, config=config)
            Ollama.__init__(self, config=config)
            self.dialect = "SQLite"

        def submit_prompt(self, prompt, **kwargs):
            # Vanna creates the prompt from retrieved Chroma context; only its transport is customized.
            if not isinstance(prompt, list):
                raise ValueError("Unexpected Vanna prompt format.")
            messages = [{"role": p["role"], "content": str(p["content"])} for p in prompt]
            body = json.dumps({
                "model": MODEL, "messages": messages, "stream": False, "keep_alive": "2m",
                "options": {"temperature": 0, "num_predict": 500},
            }).encode("utf-8")
            request = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
            with opener.open(request, timeout=90) as response:
                raw = response.read(131073)
            if len(raw) > 131072:
                raise ValueError("Oversized local model response.")
            return json.loads(raw)["message"]["content"]

    vn = LocalVanna({
        "path": str(path), "embedding_function": LocalHashEmbedding(), "model": MODEL,
        "ollama_host": "http://127.0.0.1:11434", "n_results_sql": 4,
        "n_results_ddl": 1, "n_results_documentation": 4,
        "initial_prompt": f"You are a SQLite SQL analyst. Use only table {catalog['table']}. "
                          "Return exactly one SELECT query and no commentary. Use the schema and examples. "
                          "Never use other tables, system tables, writes, or intermediate queries. "
                          "Use accurate aggregate functions and explicit ranking only when requested. "
                          "WHERE filters rows before aggregation; HAVING filters aggregate groups. "
                          "Never use SUM, COUNT, AVG, MIN or MAX directly inside WHERE.",
    })
    marker = path / "cia_training.json"
    if not marker.is_file():
        vn.train(ddl=catalog["ddl"])
        for doc in DOCS[scope]:
            vn.train(documentation=doc)
        for question, query in TRAINING[scope]:
            validate_sql(query, scope)
            vn.train(question=question, sql=query)
        marker.write_text(json.dumps({"table": catalog["table"], "examples": len(TRAINING[scope]),
                                     "documents": len(DOCS[scope])}, indent=2), encoding="utf-8")
    training = vn.get_training_data()
    if len(training) < 1 + len(DOCS[scope]) + len(TRAINING[scope]):
        raise RuntimeError("Vanna training store is incomplete.")
    return vn, catalog, len(training)


def generate_sql(question, scope, vn=None):
    question = validate_question(question)
    if vn is None:
        vn, catalog, size = create_vanna(scope)
    else:
        catalog = inspect_scope(scope)
        size = len(vn.get_training_data())
    evidence = {"training_rows": size, "retrieved_examples": len(vn.get_similar_question_sql(question)),
                "retrieved_ddl": len(vn.get_related_ddl(question)),
                "retrieved_docs": len(vn.get_related_documentation(question))}
    if not evidence["retrieved_ddl"] or not evidence["retrieved_examples"]:
        raise RuntimeError("Vanna retrieval did not return schema and SQL examples.")
    # Vanna retrieves context and generates SQL; SQLite prepares the query independently.
    # A successful AST check alone does not establish database-level validity.
    feedback = ""
    for attempt in range(1, 4):
        ask = question if not feedback else question + "\nCorrect this database validation feedback: " + feedback
        try:
            sql = vn.generate_sql(question=ask, allow_llm_to_see_data=False)
            checked = validate_sql(sql, scope)
            execute_readonly(checked, scope, prepare_only=True)
            return {"sql": checked, "retrieval": evidence, "table": catalog["table"],
                    "prepared": True, "attempts": attempt}
        except (ValueError, TypeError) as exc:
            feedback = str(exc)[:350]
            print(f"Rejected SQL generation attempt {attempt}/3: {feedback}", flush=True)
    raise ValueError("SQL generation could not produce a valid read-only query after three attempts: " + feedback)
