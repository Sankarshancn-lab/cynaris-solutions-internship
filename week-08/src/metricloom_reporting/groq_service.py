"""Constrained Groq narrative planning; deterministic rendering prevents invented figures."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

import requests

from .insights import Context, display

BASE = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "openai/gpt-oss-120b"
SECTIONS = ("overview", "findings", "risks", "implications")


@dataclass(frozen=True)
class Report:
    source: str
    model: str
    text: str
    status: str


def _api(path: str, key: str, payload: dict | None = None) -> dict:
    if path not in {"/models", "/chat/completions"}:
        raise ValueError("Unapproved API route.")
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
    raw = None if payload is None else json.dumps(payload, allow_nan=False).encode()
    if raw is not None:
        headers["Content-Type"] = "application/json"
    with requests.request(
        "GET" if raw is None else "POST",
        BASE + path,
        headers=headers,
        data=raw,
        timeout=(10, 60),
        allow_redirects=False,
        stream=True,
    ) as response:
        response.raise_for_status()
        if not 200 <= response.status_code < 300:
            raise ValueError("Redirect or unexpected HTTP response.")
        data = bytearray()
        for chunk in response.iter_content(chunk_size=8192):
            data.extend(chunk)
            if len(data) > 512_000:
                raise ValueError("Provider response exceeds limit.")
    result = json.loads(data)
    if not isinstance(result, dict):
        raise ValueError("Invalid provider response.")
    return result


def _options(context: Context) -> dict[str, list[str]]:
    ids = [e.id for e in context.evidence]
    risks = [e.id for e in context.evidence if e.risk]
    return {"overview": ids, "findings": ids, "risks": risks, "implications": ids}


def _validate(plan: dict, context: Context) -> dict:
    options = _options(context)
    if not isinstance(plan, dict) or set(plan) != set(SECTIONS):
        raise ValueError("Invalid narrative sections.")
    for section, allowed in options.items():
        values = plan[section]
        if not isinstance(values, list) or any(not isinstance(v, str) or v not in allowed for v in values):
            raise ValueError("Unsupported evidence reference.")
        limit = 1 if section == "overview" else 4
        if len(values) > limit or len(set(values)) != len(values):
            raise ValueError("Invalid evidence selection.")
        if section != "risks" and not values:
            raise ValueError("Missing required evidence.")
    return plan


def _fallback(context: Context) -> dict:
    ids = [e.id for e in context.evidence]
    priority = [x for x in ("sales", "profit", "margin", "companies", "industry_share", "gross_loss",
                            "region_profit", "category_profit", "peak_month", "rows") if x in ids]
    ordered = list(dict.fromkeys(priority + ids))
    risks = [e.id for e in context.evidence if e.risk]
    return {"overview": ordered[:1], "findings": ordered[:4], "risks": risks[:4], "implications": ordered[:3]}


def _render(context: Context, plan: dict, source: str, model: str, status: str) -> Report:
    plan = _validate(plan, context)
    by_id = {e.id: e for e in context.evidence}
    lines = ["# MetricLoom BI | Executive summary", "", f"Scope: {context.scope}",
             f"Reporting method: {source}", "", "## Executive overview"]
    lines.extend(by_id[x].finding for x in plan["overview"])
    lines.extend(["", "## Key performance indicators"])
    lines.extend(f"- {e.label}: {display(e.value, e.unit)}" for e in context.evidence)
    lines.extend(["", "## Significant findings"])
    lines.extend(f"- {by_id[x].finding}" for x in plan["findings"])
    lines.extend(["", "## Risks and limitations"])
    if not plan["risks"]:
        lines.append("- No flagged risk was selected; this does not establish absence of risk.")
    lines.extend(f"- {by_id[x].finding}" for x in plan["risks"])
    lines.extend(f"- {lim}" for lim in context.limitations)
    lines.extend(["", "## Business implications"])
    lines.extend(f"- {text}" for text in dict.fromkeys(by_id[x].implication for x in plan["implications"]))
    return Report(source, model, "\n".join(lines), status)


def generate(context: Context, *, request_cloud: bool = False, consent: bool = False,
             api_key: str | None = None, transport=None) -> Report:
    """Cloud provider chooses evidence and narrative order, never numerical or free-text facts."""
    if not context.evidence:
        raise ValueError("No evidence available.")
    if not request_cloud:
        return _render(context, _fallback(context), "Deterministic local", "", "Local report requested.")
    if not consent or not context.cloud_allowed:
        return _render(context, _fallback(context), "Deterministic fallback", "", "Cloud sharing not approved for this scope.")
    key = api_key or os.environ.get("GROQ_API_KEY", "")
    if not key:
        return _render(context, _fallback(context), "Deterministic fallback", "", "Groq API key is not configured.")
    call = transport or _api
    model = os.environ.get("METRICLOOM_GROQ_MODEL", DEFAULT_MODEL)
    stage = "model list"
    try:
        models = call("/models", key)
        if model not in {item["id"] for item in models["data"]}:
            raise ValueError("Configured model unavailable.")
        options = _options(context)
        schema = {"type": "object", "additionalProperties": False, "required": list(SECTIONS),
                  "properties": {section: {"type": "array", "items": {"type": "string", "enum": ids or ["NONE"]}}
                                 for section, ids in options.items()}}
        payload = {"model": model, "temperature": 0, "max_completion_tokens": 2000,
                   "messages": [
                       {"role": "system", "content": "Act as a business reporting editor. Select evidence IDs only. "
                        "Choose one overview, one to four findings, zero to four actual risks, one to four implications. "
                        "Use an empty risks array if no valid risks exist. Do not invent values, IDs, prose or claims. "
                        "Return a JSON object matching the schema."},
                       {"role": "user", "content": json.dumps({"context": context.cloud_payload(),
                                                                "allowed_ids": options}, allow_nan=False)}],
                   "response_format": {"type": "json_schema", "json_schema": {
                       "name": "executive_report_plan", "strict": True, "schema": schema}}}
        stage = "report generation"
        response = call("/chat/completions", key, payload)
        stage = "response validation"
        choice = response["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("Incomplete model response.")
        plan = json.loads(choice["message"]["content"])
        return _render(context, plan, "Groq AI-selected narrative", model, "Validated evidence references.")
    except requests.exceptions.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "unknown"
        return _render(context, _fallback(context), "Deterministic fallback", "",
                       f"Groq {stage} failed: HTTP {code}.")
    except (ValueError, KeyError, TypeError, IndexError, OSError, requests.exceptions.RequestException) as exc:
        return _render(context, _fallback(context), "Deterministic fallback", "",
                       f"Groq {stage} failed: {type(exc).__name__}.")
