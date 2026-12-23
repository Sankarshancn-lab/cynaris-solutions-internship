"""Independent CSV answers. Never send these values to the generator."""

import csv
from decimal import Decimal
from pathlib import Path

QUESTIONS = (
    "How many order item rows are there?",
    "What is total sales revenue?",
    "What is total profit?",
    "How many distinct orders were placed?",
    "How many distinct customers placed orders?",
    "How many units were sold in total?",
    "What is average order value, defined as total sales per distinct order?",
    "How many order item rows had negative profit?",
    "What was the highest sales amount on one order item row?",
    "What was the largest quantity on a single order item row?",
)
EXPECTED = (9994, 2297200.86, 286397.02, 5009, 793, 37873, 458.61)
COUNTS = {0, 3, 4, 5, 7, 9}


def answers(path: Path) -> tuple:
    """Use decimal arithmetic for money and distinct IDs for orders."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    sales = [Decimal(r["sales"]) for r in rows]
    profit = [Decimal(r["profit"]) for r in rows]
    quantity = [int(r["quantity"]) for r in rows]
    orders = len({r["order_id"] for r in rows})
    return (
        len(rows),
        float(sum(sales)),
        float(sum(profit)),
        orders,
        len({r["customer_id"] for r in rows}),
        sum(quantity),
        float(sum(sales) / orders),
        sum(p < 0 for p in profit),
        float(max(sales)),
        max(quantity),
    )


def matches(index: int, actual: float, expected: float) -> bool:
    """Require exact counts and compare monetary answers to cents."""
    if index in COUNTS:
        return actual == expected
    return round(actual, 2) == round(expected, 2)
