import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from analyst import calculate, request_plan  # noqa: E402
from data_workspace import load_csv  # noqa: E402

path = ROOT.parent / "data" / "processed" / "superstore_cleaned.csv"
df = load_csv(path.read_bytes(), path.name)
print("Dataset:", df.shape, list(df.columns), flush=True)


def column(*names):
    keys = {str(c).lower().replace("_", "").replace(" ", "").replace("-", ""): c for c in df.columns}
    for name in names:
        if name in keys:
            return keys[name]
    raise ValueError("Required column unavailable: " + str(names))


sales = column("sales", "revenue")
profit = column("profit")
region = column("region")
product = column("productname", "product")
category = column("category")
date = column("orderdate", "date")
cases = [
    ("What is the total revenue?", {"operation": "sum", "metric": sales}),
    ("Which region generates the highest profit?", {"operation": "group_sum", "metric": profit, "group": region, "limit": 1}),
    ("Show the top 10 products by sales.", {"operation": "group_sum", "metric": sales, "group": product, "limit": 10}),
    ("Compare monthly revenue.", {"operation": "monthly_sum", "metric": sales, "date": date}),
    ("Identify products with negative total profit.", {"operation": "negative_groups", "metric": profit, "group": product}),
    ("Which category has the highest profit margin (total profit / total sales)?",
     {"operation": "group_margin", "metric": profit, "denominator": sales, "group": category, "limit": 1}),
]
results = []
for question, reference in cases:
    started = time.monotonic()
    item = {"question": question, "reference_plan": reference}
    try:
        actual_plan = request_plan(question, df)
        actual = calculate(df, actual_plan)
        expected = calculate(df, reference)
        # Compare complete sets of group/value pairs, independent of row ordering.
        def pairs(table):
            return {str(row[0]): float(row[1]) for row in table.itertuples(index=False, name=None)}
        a, e = pairs(actual), pairs(expected)
        same = (a.keys() == e.keys() and all(math.isclose(a[k], e[k], rel_tol=1e-8, abs_tol=1e-6) for k in e))
        item.update(plan=actual_plan, passed=same, rows=len(actual), preview=actual.head(5).to_dict("records"))
    except Exception as exc:
        item.update(passed=False, error=str(exc))
    item["seconds"] = round(time.monotonic() - started, 2)
    results.append(item)
    print(("PASS" if item["passed"] else "FAIL"), question, json.dumps(item, default=str), flush=True)
output = ROOT / "reports" / "m1_live.json"
output.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
print("LIVE:", sum(r["passed"] for r in results), "/", len(results), flush=True)
raise SystemExit(0 if all(r["passed"] for r in results) else 1)
