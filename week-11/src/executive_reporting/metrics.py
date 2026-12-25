"""Historical order-line validation and exact, filter-aware measures."""

import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal as D
from pathlib import Path

FIELDS = "row_id order_id order_date ship_date ship_mode customer_id customer_name segment country city state postal_code region product_id category sub_category product_name sales quantity discount profit".split()


def read_rows(path: Path) -> list[dict]:
    rows, seen = [], set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected Superstore schema")
        for number, r in enumerate(reader, 2):
            try:
                if None in r or any(not (v or "").strip() for v in r.values()):
                    raise ValueError("Incomplete row")
                if r["row_id"] in seen:
                    raise ValueError("Duplicate row ID")
                seen.add(r["row_id"])
                for key in ("order_date", "ship_date"):
                    r[key] = date.fromisoformat(r[key])
                if r["ship_date"] < r["order_date"]:
                    raise ValueError("Shipment before order")
                for key in ("sales", "profit", "discount", "quantity"):
                    r[key] = D(r[key])
                    if not r[key].is_finite():
                        raise ValueError("Non-finite measure")
                if (
                    not 0 <= r["discount"] <= 1
                    or r["quantity"] <= 0
                    or r["quantity"] % 1
                ):
                    raise ValueError("Invalid discount or quantity")
                r["year"] = str(r["order_date"].year)
                r["band"] = (
                    "No discount"
                    if not r["discount"]
                    else ("Up to 20%" if r["discount"] <= D(".2") else "Over 20%")
                )
                rows.append(r)
            except (ValueError, ArithmeticError) as exc:
                raise ValueError(f"Invalid source line {number} ({exc})") from exc
    if not rows:
        raise ValueError("No order lines")
    return rows


def ratio(n, d):
    return D(n) / D(d) if d else None


def measure(rows: list[dict], **filters) -> dict:
    if set(filters) - set(FIELDS + ["band", "year"]):
        raise ValueError("Unknown filter")
    subset = [r for r in rows if all(r[k] == v for k, v in filters.items())]
    sales = sum((r["sales"] for r in subset), D(0))
    profit = sum((r["profit"] for r in subset), D(0))
    orders = len({r["order_id"] for r in subset})
    customers = len({r["customer_id"] for r in subset})
    products = defaultdict(D)
    for r in subset:
        products[r["product_id"]] += r["profit"]
    losses = [-r["profit"] for r in subset if r["profit"] < 0]
    return dict(
        lines=len(subset),
        sales=sales,
        profit=profit,
        margin=ratio(profit, sales),
        orders=orders,
        customers=customers,
        aov=ratio(sales, orders),
        revenue_per_customer=ratio(sales, customers),
        gross_loss=sum(losses, D(0)),
        loss_lines=len(losses),
        loss_rate=ratio(len(losses), len(subset)),
        loss_products=sum(v < 0 for v in products.values()),
    )


def breakdown(rows: list[dict], key: str) -> dict:
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r)
    return {name: measure(group) for name, group in sorted(groups.items())}
