"""Calculate evidence locally. Never send raw records to a reporting provider."""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

SAMPLE_CSV_HASH = "d9fdc55e05fea0b82bfe9a7ac4e943259d12c92ee9356e3a40ab30b2105c1e6e"
SAMPLE_DB_HASH = "305ea69ecac6af8c53750f4862f9a6ff6bcb325ce42be9133f290e115bb42b23"


@dataclass(frozen=True)
class Evidence:
    id: str
    label: str
    value: float | int
    unit: str
    finding: str
    implication: str
    risk: bool = False


@dataclass(frozen=True)
class Context:
    scope: str
    evidence: tuple[Evidence, ...]
    cloud_allowed: bool
    limitations: tuple[str, ...]

    def cloud_payload(self) -> dict:
        if not self.cloud_allowed:
            raise ValueError("Cloud reporting is restricted to verified supplied samples.")
        return {"scope": self.scope, "evidence": [asdict(e) for e in self.evidence],
                "limitations": list(self.limitations)}

    def identity(self) -> str:
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def display(value: int | float, unit: str) -> str:
    if unit == "USD":
        return f"${value:,.2f}" if value >= 0 else f"-${abs(value):,.2f}"
    if unit == "%":
        return f"{value:,.2f}%"
    if unit == "count":
        return f"{value:,.0f}"
    return f"{value:,.2f}"


def _valid_numeric(frame: pd.DataFrame, column: str) -> pd.Series | None:
    if column not in frame or not pd.api.types.is_numeric_dtype(frame[column]):
        return None
    series = frame[column]
    return series.where(series.map(lambda v: pd.isna(v) or math.isfinite(float(v))))


def from_frame(frame: pd.DataFrame, *, sample_verified: bool = False) -> Context:
    if frame.empty:
        raise ValueError("A nonempty dataset is required.")
    scope = "Superstore sample" if sample_verified else "Uploaded CSV (local only)"
    currency = "USD" if sample_verified else "numeric units"
    evidence: list[Evidence] = []
    limitations = ["Descriptive analysis only; no causal or forecast claims.",
                   "Totals exclude missing or non-finite numeric values."]
    if not sample_verified:
        limitations.append("Unverified uploaded data remains local; currency and business semantics are not assumed.")
    def add(key, label, value, unit, finding, implication, risk=False):
        if not math.isfinite(float(value)):
            return
        evidence.append(Evidence(key, label, value, unit, finding, implication, risk))

    for key, label, value, implication in [
        ("rows", "Records", len(frame), "Use record volume to establish analytical scope."),
        ("columns", "Fields", len(frame.columns), "Review available fields before selecting KPIs."),
        ("missing", "Missing cells", int(frame.isna().sum().sum()), "Review completeness before interpreting results."),
        ("duplicates", "Exact duplicate rows", int(frame.duplicated().sum()), "Investigate duplicates before altering data."),
    ]:
        add(key, label, value, "count", f"{label}: {value:,}.", implication, key in {"missing", "duplicates"} and value > 0)

    sums = {}
    for field, label in (("sales", "Revenue"), ("profit", "Net profit")):
        values = _valid_numeric(frame, field)
        if values is not None and values.notna().any():
            total = float(values.sum())
            if math.isfinite(total):
                sums[field] = total
                add(field, label, total, currency, f"{label} totals {display(total, currency)}.",
                    "Track this measure against business targets; targets were not supplied.", field == "profit" and total < 0)
    if "sales" in sums and "profit" in sums and sums["sales"] > 0:
        margin = 100 * sums["profit"] / sums["sales"]
        add("margin", "Profit margin", margin, "%", f"Net profit divided by revenue is {display(margin, '%')}.",
            "Monitor margin alongside revenue to assess profitability.", margin < 0)
    profit = _valid_numeric(frame, "profit")
    if profit is not None and profit.notna().any():
        loss = float(-profit[profit < 0].sum())
        add("gross_loss", "Gross loss on negative rows", loss, currency,
            f"Negative-profit records contribute gross losses of {display(loss, currency)}.",
            "Investigate loss-making transactions before changing discount or product policies.", loss > 0)
    for field, label in (("order_id", "Distinct orders"), ("customer_id", "Distinct customers")):
        if field in frame:
            count = int(frame[field].nunique(dropna=True))
            add(field, label, count, "count", f"{label}: {count:,}.", "Use distinct counts rather than transaction counts.")

    # Group labels from uploads are never included in a cloud payload. Approved
    # sample labels are restricted to known non-personal business categories.
    if sample_verified:
        for group, allowed in {
            "category": {"Furniture", "Office Supplies", "Technology"},
            "region": {"Central", "East", "South", "West"},
            "segment": {"Consumer", "Corporate", "Home Office"},
        }.items():
            if group not in frame:
                continue
            for metric, method in (("sales", "max"), ("profit", "min")):
                values = _valid_numeric(frame, metric)
                if values is None:
                    continue
                valid = frame[group].isin(allowed) & values.notna()
                totals = values[valid].groupby(frame[group][valid]).sum()
                if totals.empty:
                    continue
                name = str(totals.idxmax() if method == "max" else totals.idxmin())
                val = float(totals.loc[name])
                label = f"{group.title()} {'highest revenue' if metric == 'sales' else 'lowest net profit'}"
                add(f"{group}_{metric}", label, val, currency,
                    f"{name} has the {label.split(' ', 1)[1]} among included {group} groups: {display(val, currency)}.",
                    f"Compare {group} performance and investigate the underlying mix; differences do not establish causation.",
                    metric == "profit" and val < 0)
        if "order_date" in frame and (sales := _valid_numeric(frame, "sales")) is not None:
            dates = pd.to_datetime(frame["order_date"], errors="coerce")
            monthly = sales.groupby(dates.dt.to_period("M")).sum(min_count=1).dropna()
            if not monthly.empty:
                month = str(monthly.idxmax())
                value = float(monthly.loc[monthly.idxmax()])
                add("peak_month", "Highest observed monthly revenue", value, currency,
                    f"{month} has the highest observed monthly revenue: {display(value, currency)}.",
                    "Inspect seasonality and period coverage before drawing growth conclusions.")
                limitations.append("Monthly totals reflect observed dates; incomplete months may not be comparable.")
    if sample_verified and profit is not None and "product_id" in frame:
        valid = frame["product_id"].notna() & profit.notna()
        per_product = profit[valid].groupby(frame.loc[valid, "product_id"]).sum(min_count=1).dropna()
        count = int((per_product < 0).sum())
        add("loss_products", "Products with negative aggregate profit", count, "count",
            f"{count:,} product identifiers have negative aggregate net profit.",
            "Investigate the product mix and transaction economics without assuming a causal driver.", count > 0)
    if sample_verified and profit is not None and (discount := _valid_numeric(frame, "discount")) is not None:
        sales_values = _valid_numeric(frame, "sales")
        if sales_values is not None:
            mask = discount.gt(0.20) & discount.le(1) & profit.notna() & sales_values.notna()
            if mask.any():
                band_revenue = float(sales_values[mask].sum())
                band_profit = float(profit[mask].sum())
                if band_revenue > 0:
                    band_margin = 100 * band_profit / band_revenue
                    add("high_discount_margin", "Margin for discounts above 20%", band_margin, "%",
                        f"Records with discounts above 20% have aggregate net margin of {display(band_margin, '%')}.",
                        "Investigate comparable transaction groups before changing discount policy.", band_margin < 0)
                    limitations.append("Discount bands are descriptive; the 20% cut-off is an analytical convention, not a policy recommendation.")
    return Context(scope, tuple(evidence), sample_verified, tuple(limitations))


def from_industries(counts: list[tuple[str, int]], *, sample_verified: bool) -> Context:
    if not counts or any(not isinstance(name, str) or not name.strip() or not isinstance(count, int) or count < 1
                         for name, count in counts):
        raise ValueError("Invalid industry counts.")
    total = sum(count for _, count in counts)
    group, maximum = max(counts, key=lambda item: item[1])
    share = 100 * maximum / total
    evidence = (
        Evidence("companies", "Company records", total, "count", f"The supplied snapshot contains {total:,} records.",
                 "Interpret counts as coverage of the supplied snapshot."),
        Evidence("industries", "Distinct industries", len(counts), "count", f"There are {len(counts):,} observed industries.",
                 "Review diversification using the industry distribution."),
        Evidence("industry_top", "Largest industry count", maximum, "count", f"{group} has the most records: {maximum:,}.",
                 "Investigate concentration in the supplied universe."),
        Evidence("industry_share", "Largest industry's record share", share, "%", f"{group} accounts for {share:.2f}% of records.",
                 "Record share is not market-cap weight or investment performance."),
    )
    return Context("NSE 500 supplied snapshot", evidence, sample_verified,
                   ("Not a live market feed.", "Counts are not market-cap weights or investment returns.",
                    "Descriptive analysis only; no investment recommendation."))
