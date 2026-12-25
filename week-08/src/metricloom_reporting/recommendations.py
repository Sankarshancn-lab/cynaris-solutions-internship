"""Evidence-linked actions; Groq may rank approved actions but cannot invent them."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass

import requests

from .groq_service import DEFAULT_MODEL, _api
from .insights import Context, Evidence, display

PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}


@dataclass(frozen=True)
class Recommendation:
    id: str
    evidence_id: str
    title: str
    finding: str
    supporting_metric: str
    implication: str
    action: str
    priority: str
    monitor: str
    limitation: str


@dataclass(frozen=True)
class RecommendationReport:
    scope: str
    source: str
    model: str
    status: str
    actions: tuple[Recommendation, ...]

    def markdown(self) -> str:
        lines = ["# MetricLoom BI | Business recommendations", "", f"Scope: {self.scope}",
                 f"Method: {self.source}", f"Status: {self.status}", ""]
        if self.model:
            lines.extend([f"Model: {self.model}", ""])
        for item in self.actions:
            lines.extend([f"## {item.priority} | {item.title}", "",
                          f"- Finding: {item.finding}",
                          f"- Evidence [{item.evidence_id}]: {item.supporting_metric}",
                          f"- Implication: {item.implication}", f"- Proposed action: {item.action}",
                          f"- KPI to monitor: {item.monitor}", f"- Limitations: {item.limitation}", ""])
        if not self.actions:
            lines.append("No evidence-supported actions were available.")
        return "\n".join(lines)


def candidates(context: Context) -> tuple[Recommendation, ...]:
    """Build actions only when the corresponding observed evidence is available."""
    by_id = {e.id: e for e in context.evidence}
    actions: list[Recommendation] = []

    def add(e: Evidence, title: str, priority: str, action: str, monitor: str, limitation: str) -> None:
        actions.append(Recommendation(
            id="action_" + e.id, evidence_id=e.id, title=title, finding=e.finding,
            supporting_metric=f"{e.label}: {display(e.value, e.unit)}",
            implication=e.implication, action=action, priority=priority, monitor=monitor, limitation=limitation,
        ))

    for e in context.evidence:
        key = e.id
        if key == "gross_loss" and e.value > 0:
            revenue = by_id.get("sales")
            material = revenue is not None and revenue.value > 0 and e.value / revenue.value >= 0.05
            add(e, "Investigate loss-making transactions", "High" if material else "Medium",
                "Review negative-profit transaction groups by product, region and discount band; shortlist causes for investigation.",
                "Gross loss on negative-profit rows; net margin",
                "High priority uses an illustrative 5% gross-loss-to-revenue threshold, not an external benchmark. Causes and recoverable losses are unknown.")
        elif key == "profit" and e.value < 0:
            add(e, "Investigate negative net profit", "High",
                "Reconcile revenue, costs and loss drivers before approving corrective changes.",
                "Net profit", "No causal attribution or guaranteed profit improvement.")
        elif key == "margin":
            add(e, "Monitor margin and revenue together", "High" if e.value < 0 else "Medium",
                "Create a periodic margin review and compare results against management-approved targets.",
                "Net profit margin; revenue", "No target or historical comparable period was supplied.")
        elif key in {"category_profit", "region_profit", "segment_profit"}:
            group = key.split("_")[0]
            add(e, f"Review the lowest-profit {group}", "High" if e.value < 0 else "Medium",
                f"Compare {group} revenue, product mix, discounts and costs before choosing a targeted intervention.",
                f"Net profit and margin by {group}", "Lowest absolute profit is not necessarily lowest margin or poor performance.")
        elif key == "category_sales":
            add(e, "Assess leading category performance", "Low",
                "Review the leading category's margin and demand pattern before allocating additional resources.",
                "Category revenue and margin", "High revenue alone does not justify additional spending.")
        elif key == "peak_month":
            add(e, "Prepare a demand and capacity review", "Medium",
                "Compare monthly totals across comparable complete periods before setting inventory or staffing plans.",
                "Monthly revenue; period coverage", "Peak observed month alone does not establish seasonality or growth.")
        elif key == "loss_products" and e.value > 0:
            add(e, "Review products with negative aggregate profit", "Medium",
                "Produce a product-level loss shortlist locally; investigate cost and discount drivers before changing assortment.",
                "Count of negative-profit products; product net profit", "Negative aggregate profit does not establish why a product loses money.")
        elif key == "high_discount_margin":
            add(e, "Review high-discount transactions", "High" if e.value < 0 else "Medium",
                "Audit transactions with discounts above 20%; compare comparable products and regions before testing policy changes.",
                "Net margin by discount band", "The 20% cut-off is an analytical band, not a recommended discount limit. Observational differences are not causal.")
        elif key == "missing" and e.value > 0:
            add(e, "Audit missing values", "Medium",
                "Profile missing values by column, document their origin, and agree a treatment with data owners.",
                "Missing-cell count", "Missing values may be legitimate; do not automatically impute.")
        elif key == "duplicates" and e.value > 0:
            add(e, "Investigate duplicate records", "Medium",
                "Check whether duplicates represent valid recurring events before modifying data.",
                "Exact duplicate rows", "Exact duplicates are not proof of erroneous transactions.")
        elif key == "industry_share":
            add(e, "Review industry representation", "Medium",
                "Compare record-share distribution with the intended coverage of the supplied company universe.",
                "Largest industry's record share; distinct industries",
                "This is a snapshot count, not market-cap exposure, expected returns or investment advice.")
        elif key == "rows" and not any(x in by_id for x in ("sales", "profit", "companies")):
            add(e, "Confirm analytical scope", "Low",
                "Verify data definitions, coverage and business objectives before choosing performance indicators.",
                "Record count and data completeness", "Business fields and targets are not established.")
    return tuple(sorted(actions, key=lambda item: (PRIORITY_ORDER[item.priority], item.id)))


def _validate_order(order, actions: tuple[Recommendation, ...]) -> tuple[Recommendation, ...]:
    expected = {a.id for a in actions}
    if not isinstance(order, list) or any(not isinstance(item, str) for item in order):
        raise ValueError("Invalid action ranking.")
    if len(order) != len(expected) or set(order) != expected:
        raise ValueError("Unapproved, omitted or repeated action.")
    lookup = {a.id: a for a in actions}
    # Keep deterministic priority rules. AI ranks only within each priority tier.
    return tuple(sorted((lookup[item] for item in order), key=lambda a: PRIORITY_ORDER[a.priority]))


def recommend(context: Context, *, request_cloud: bool = False, consent: bool = False,
              api_key: str | None = None, transport=None) -> RecommendationReport:
    actions = candidates(context)

    def result(source, status, items=actions, model=""):
        return RecommendationReport(context.scope, source, model, status, items)

    if not request_cloud:
        return result("Deterministic local", "Evidence-linked rules applied.")
    if not consent or not context.cloud_allowed:
        return result("Deterministic fallback", "Cloud sharing not approved for this scope.")
    if not actions:
        return result("Deterministic fallback", "No evidence-supported actions to rank.")
    key = api_key or os.environ.get("GROQ_API_KEY", "")
    if not key:
        return result("Deterministic fallback", "Groq API key not configured.")
    model = os.environ.get("METRICLOOM_GROQ_MODEL", DEFAULT_MODEL)
    call = transport or _api
    stage = "model list"
    try:
        if model not in {item["id"] for item in call("/models", key)["data"]}:
            raise ValueError("Model unavailable.")
        stage = "action ranking"
        ids = [item.id for item in actions]
        schema = {"type": "object", "required": ["ordered_ids"], "additionalProperties": False,
                  "properties": {"ordered_ids": {"type": "array", "items": {"type": "string", "enum": ids}}}}
        response = call("/chat/completions", key, {
            "model": model, "temperature": 0, "max_completion_tokens": 2000,
            "messages": [
                {"role": "system", "content": "You are a business analyst. Rank the supplied proposed actions by "
                 "their evidence and practical importance within each existing priority tier. Return each ID exactly "
                 "once in ordered_ids. Never invent, omit, or change actions, priorities, claims, or outcomes."},
                {"role": "user", "content": json.dumps({"scope": context.scope,
                    "approved_actions": [asdict(a) for a in actions]}, allow_nan=False)}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "business_action_ranking", "strict": True, "schema": schema}}})
        stage = "ranking validation"
        choice = response["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("Incomplete ranking.")
        plan = json.loads(choice["message"]["content"])
        if not isinstance(plan, dict) or set(plan) != {"ordered_ids"}:
            raise ValueError("Unexpected ranking fields.")
        ranked = _validate_order(plan["ordered_ids"], actions)
        return result("Groq AI-ranked recommendations", "Validated action IDs; verified priorities unchanged.", ranked, model)
    except requests.exceptions.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "unknown"
        return result("Deterministic fallback", f"Groq {stage} failed: HTTP {code}.")
    except (ValueError, KeyError, IndexError, TypeError, OSError, requests.exceptions.RequestException) as exc:
        return result("Deterministic fallback", f"Groq {stage} failed: {type(exc).__name__}.")
