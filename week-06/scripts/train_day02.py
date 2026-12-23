"""Persistent local retrieval for domain SQL examples."""

import hashlib
import json
import math
import re
import sys
from contextlib import closing
from pathlib import Path

import chromadb
from chromadb.config import Settings

from day01.database import connect, scalar, schema, validate
from day01.generator import Baseline
from day01.reference import QUESTIONS

WEEK = Path(__file__).resolve().parents[1]

EXAMPLES = [
    (
        "How many different orders included a loss-making item?",
        "SELECT COUNT(DISTINCT order_id) FROM order_items WHERE profit < 0",
    ),
    (
        "What is profit per distinct order?",
        "SELECT SUM(profit) / NULLIF(COUNT(DISTINCT order_id), 0) FROM order_items",
    ),
    (
        "What is the smallest quantity sold on one line?",
        "SELECT MIN(quantity) FROM order_items",
    ),
    (
        "What are total sales for profitable lines?",
        "SELECT SUM(sales) FROM order_items WHERE profit > 0",
    ),
    (
        "How many customers bought at least three units on a line?",
        "SELECT COUNT(DISTINCT customer_id) FROM order_items WHERE quantity >= 3",
    ),
    (
        "What is the maximum loss on one line?",
        "SELECT MAX(-profit) FROM order_items WHERE profit < 0",
    ),
]


NOTES = [
    "One row is an order line. Multiple lines can share order_id.",
    (
        "Revenue means sales. Order-level averages divide the sum of the metric "
        "by distinct orders. AVG(sales) is the mean line value."
    ),
    "Count distinct customer_id for buyers. Quantity represents units.",
]


def tokens(text):
    """Extract relevant words for lightweight local retrieval."""
    return set(re.findall(r"[a-z]+", text.lower())) - {
        "a",
        "an",
        "the",
        "of",
        "on",
        "what",
        "how",
        "is",
        "are",
        "for",
        "in",
        "at",
    }


VOCAB = sorted(set().union(*(tokens(q) for q, _ in EXAMPLES)))


def vector(text):
    """Build normalized binary word vectors without downloading models."""
    words = tokens(text)

    values = [float(word in words) for word in VOCAB]

    scale = math.sqrt(sum(values)) or 1

    return [value / scale for value in values]


class Trained(Baseline):
    """Extend the baseline using domain notes and retrieved examples."""

    def __init__(self, ddl, collection):
        super().__init__(ddl)
        self.collection = collection

    def get_related_documentation(
        self,
        question,
        **kwargs,
    ):
        return NOTES.copy()

    def get_similar_question_sql(
        self,
        question,
        **kwargs,
    ):
        query = vector(question)

        if not any(query):
            return []

        result = self.collection.query(
            query_embeddings=[query],
            n_results=2,
        )

        return [json.loads(document) for document in result["documents"][0]]


def main():
    """Build or validate the persistent training collection."""

    corpus = [
        {
            "question": question,
            "sql": sql,
        }
        for question, sql in EXAMPLES
    ]

    training_questions = {question.casefold() for question, _ in EXAMPLES}

    evaluation_questions = {question.casefold() for question in QUESTIONS}

    if training_questions & evaluation_questions:
        raise ValueError("Evaluation question found in training data")

    print("[PASS] No exact evaluation question overlap")

    docs = [json.dumps(item, sort_keys=True) for item in corpus]

    key = hashlib.sha256(json.dumps([docs, NOTES, VOCAB]).encode()).hexdigest()[:16]

    client = chromadb.PersistentClient(
        path=str(WEEK / "reports/environment/chroma_day02"),
        settings=Settings(anonymized_telemetry=False),
    )

    name = "w6-domain-" + key

    with closing(connect(WEEK.parent / "database/internship.db")) as db:
        for question, sql in EXAMPLES:
            validate(sql)

            result = scalar(db, sql)

            print("[SQL PASS]", question)
            print("Result:", result)

        if "--build" in sys.argv:
            index = client.get_or_create_collection(
                name,
                embedding_function=None,
            )

            index.upsert(
                ids=[str(i) for i in range(len(docs))],
                documents=docs,
                embeddings=[vector(question) for question, _ in EXAMPLES],
            )

            print(
                "Built",
                index.count(),
                "examples",
                name,
            )

            return

        index = client.get_collection(
            name,
            embedding_function=None,
        )

        if sorted(index.get()["documents"]) != sorted(docs):
            raise ValueError("Persisted example mismatch")

        model = Trained(
            schema(db),
            index,
        )

        for expected in corpus:
            hits = model.get_similar_question_sql(expected["question"])

            if not hits or hits[0] != expected:
                raise ValueError("Self-retrieval failed")

        probe = "Show profit per order"

        hits = model.get_similar_question_sql(probe)

        if not hits or hits[0] != corpus[1]:
            raise ValueError("Paraphrase retrieval failed")

        report = {
            "collection": name,
            "chromadb": chromadb.__version__,
            "retrieval": "normalized binary word vectors",
            "validated_examples": len(corpus),
            "self_retrieval": len(corpus),
            "probe": probe,
            "retrieved": hits,
            "notes": NOTES,
            "model_evaluation": "pending",
        }

        output = WEEK / "reports/evaluation" / f"retrieval_{key}.json"

        output.write_text(
            json.dumps(
                report,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        print()
        print("[PASS] Persistent collection verified")
        print("[PASS] Six SQL examples executed")
        print("[PASS] Six self-retrieval checks")
        print("[PASS] Paraphrase retrieval")
        print("Top match:", hits[0]["question"])
        print("Report:", output)


if __name__ == "__main__":
    main()
