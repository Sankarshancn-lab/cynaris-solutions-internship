"""Prepare a bounded local report payload and invoke the isolated PPTX worker."""
import json
import os
import subprocess
import zipfile
from dataclasses import asdict
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd

from .groq_service import generate
from .insights import Context
from .recommendations import recommend

ROOT = Path(__file__).resolve().parents[2]
WORKER = ROOT / "scripts/pptx_worker.py"
PYTHON = ROOT / ".venv-pptx/Scripts/python.exe"


def chart_data(context: Context, df: pd.DataFrame | None, counts=None) -> list[dict]:
    charts = []
    if counts:
        ranked = sorted(counts, key=lambda item: (-item[1], item[0]))
        leaders = ranked[:7]
        if len(ranked) > 7:
            leaders.append(("Other industries", sum(value for _, value in ranked[7:])))
        charts.append({"title": "Industry record distribution", "kind": "bar", "unit": "count",
                       "labels": [str(k) for k, _ in leaders], "values": [int(v) for _, v in leaders]})
    if df is None or context.scope != "Superstore sample":
        return charts
    if {"order_date", "sales"} <= set(df.columns):
        dates = pd.to_datetime(df["order_date"], errors="coerce")
        sales = pd.to_numeric(df["sales"], errors="coerce").replace([float("inf"), -float("inf")], float("nan"))
        totals = sales.groupby(dates.dt.to_period("M")).sum(min_count=1).dropna().sort_index().tail(12)
        if not totals.empty:
            charts.append({"title": "Revenue by month | latest 12 observed months", "kind": "line", "unit": "USD",
                           "labels": [str(k) for k in totals.index], "values": [float(v) for v in totals]})
    for group, metric, title in (("category", "sales", "Revenue by category"), ("region", "profit", "Net profit by region")):
        if {group, metric} <= set(df.columns):
            numeric = pd.to_numeric(df[metric], errors="coerce").replace([float("inf"), -float("inf")], float("nan"))
            totals = numeric.groupby(df[group]).sum(min_count=1).dropna().sort_values(ascending=False).head(8)
            if not totals.empty:
                charts.append({"title": title, "kind": "bar", "unit": "USD",
                               "labels": [str(k) for k in totals.index], "values": [float(v) for v in totals]})
    return charts


def make_payload(context: Context, df=None, counts=None, summary=None, recommendations=None) -> dict:
    # Any saved report has already been linked to this context by the UI; default
    # generation is local and never invokes Groq.
    summary = summary or generate(context)
    recommendations = recommendations or recommend(context)
    return {"scope": context.scope, "created": datetime.now().astimezone().date().isoformat(),
            "evidence": [asdict(e) for e in context.evidence],
            "limitations": list(context.limitations),
            "summary": {"source": summary.source, "model": summary.model, "text": summary.text},
            "recommendations": {"source": recommendations.source, "model": recommendations.model,
                                "actions": [asdict(a) for a in recommendations.actions]},
            "charts": chart_data(context, df, counts)}


def export_pptx(payload: dict) -> bytes:
    if not PYTHON.is_file() or not WORKER.is_file():
        raise RuntimeError("The isolated PowerPoint worker is not configured.")
    raw = json.dumps(payload, allow_nan=False, ensure_ascii=False).encode("utf-8")
    if not 0 < len(raw) <= 256_000:
        raise ValueError("The report payload exceeds its safe size limit.")
    env = os.environ.copy()
    for key in ("GROQ_API_KEY", "OPENAI_API_KEY", "VANNA_API_KEY", "API_TOKEN"):
        env.pop(key, None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run([str(PYTHON), "-B", str(WORKER)], input=raw, capture_output=True,
                            timeout=90, env=env, check=False)
    if result.returncode or not result.stdout or len(result.stdout) > 20_000_000:
        raise RuntimeError("PowerPoint worker failed; check the local validation script.")
    with zipfile.ZipFile(BytesIO(result.stdout)) as archive:
        if not {"[Content_Types].xml", "ppt/presentation.xml"} <= set(archive.namelist()) or archive.testzip():
            raise ValueError("Invalid PowerPoint archive.")
    return result.stdout
