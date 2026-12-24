import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sql_security import execute_readonly  # noqa: E402
from vanna_backend import create_vanna, generate_sql  # noqa: E402

CASES = {
    "Superstore": [
        ("What is the total revenue?", "SELECT SUM(sales) FROM order_items"),
        ("What is the total loss?", "SELECT SUM(CASE WHEN profit < 0 THEN -profit ELSE 0 END) FROM order_items"),
        ("Which region has the highest total profit?", "SELECT region,SUM(profit) FROM order_items GROUP BY region ORDER BY SUM(profit) DESC LIMIT 1"),
        ("Show the top 10 product names by total sales.", "SELECT product_name,SUM(sales) FROM order_items GROUP BY product_name ORDER BY SUM(sales) DESC LIMIT 10"),
        ("Compare monthly revenue in chronological order.", "SELECT STRFTIME('%Y-%m',order_date),SUM(sales) FROM order_items GROUP BY 1 ORDER BY 1"),
        ("How many distinct orders are there?", "SELECT COUNT(DISTINCT order_id) FROM order_items"),
        ("Which category has the highest profit margin as a percentage?", "SELECT category,100.0*SUM(profit)/NULLIF(SUM(sales),0) FROM order_items GROUP BY category ORDER BY 2 DESC LIMIT 1"),
    ],
    "NSE 500": [
        ("How many companies are in this dataset?", "SELECT COUNT(*) FROM nse500_companies"),
        ("Which industry contains the greatest number of companies? Return both the industry name and its company count.", "SELECT industry,COUNT(*) FROM nse500_companies GROUP BY industry ORDER BY COUNT(*) DESC LIMIT 1"),
    ],
}


def equal_rows(a, b):
    if a["truncated"] or b["truncated"] or len(a["rows"]) != len(b["rows"]):
        return False
    def equal(x, y):
        if type(x) in (int, float) and type(y) in (int, float):
            if type(x) is int and type(y) is int:
                return x == y
            return math.isclose(x, y, rel_tol=1e-12, abs_tol=0.0051)
        return x == y
    def same(actual, expected):
        return len(actual) == len(expected) and all(equal(x, y) for x, y in zip(actual, expected))
    if all(same(x, y) for x, y in zip(a["rows"], b["rows"])):
        return True
    # Permit label/value column order to differ, but preserve row ordering and pairing.
    if a["rows"] and all(len(x) == 2 and len(y) == 2 for x, y in zip(a["rows"], b["rows"])):
        return all(same(list(reversed(x)), y) for x, y in zip(a["rows"], b["rows"]))
    return False


def main():
    results = []
    for scope, cases in CASES.items():
        try:
            vn, catalog, size = create_vanna(scope)
            print("VANNA TRAINING PASS", scope, size, "records", catalog["rows"], "source rows", flush=True)
        except Exception as exc:
            for question, reference in cases:
                results.append({"scope": scope, "question": question, "passed": False, "error": str(exc)})
            print("VANNA TRAINING FAILED", scope, str(exc), flush=True)
            continue
        for question, reference in cases:
            t = time.monotonic()
            item = {"scope": scope, "question": question, "reference_sql": reference}
            try:
                g = generate_sql(question, scope, vn)
                actual = execute_readonly(g["sql"], scope)
                expected = execute_readonly(reference, scope)
                item.update(g, passed=equal_rows(actual, expected), row_count=len(actual["rows"]),
                            preview=actual["rows"][:5])
            except Exception as exc:
                item.update(passed=False, error=str(exc))
            item["seconds"] = round(time.monotonic() - t, 2)
            results.append(item)
            print(("PASS" if item["passed"] else "FAIL"), question, json.dumps(item, default=str), flush=True)
    (ROOT / "reports" / "m4_live.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print("M4 LIVE:", sum(r["passed"] for r in results), "/", len(results), flush=True)
    return 0 if results and all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
