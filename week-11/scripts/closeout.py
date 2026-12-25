"""Independent Week 11 checks. A service outage does not discard other results."""

import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from executive_reporting.brief import memo
from executive_reporting.metrics import read_rows
from executive_reporting.narrative import story
from executive_reporting.pipeline import protected, validate
from integrations.metabase import service
from integrations.superset import deploy as host
from integrations.superset.dashboard import API, CHARTS, verify

W = Path(__file__).resolve().parents[1]


def reporting(state):
    protected()
    source = read_rows(W.parent / "data/processed/superstore_cleaned.csv")
    report = story(source)
    folder = W / ".runtime/reports"
    validate(report, folder)
    text = memo(report)
    output = W / ".runtime/closeout" / state["run"]
    output.mkdir(parents=True, exist_ok=True)
    (output / "stakeholder_report.md").write_text(text, encoding="utf-8")
    state["report"] = dict(
        path=str(output.relative_to(W) / "stakeholder_report.md"),
        totals=report["totals"],
        findings=[x["headline"] for x in report["insights"]],
    )
    return report


def database(report, state):
    host.require(
        host.ENV_FILE.is_file() and host.ENV_FILE.resolve() == host.ENV_FILE,
        "Missing Week 11 settings",
    )
    host.images()
    host.require(host.compose("ps", "-q", "warehouse"), "Start the existing warehouse")
    raw = host.sql(
        "SELECT count(*), count(distinct order_key), count(distinct customer_key),sum(sales),sum(profit),sum(gross_loss) FROM public.retail_performance;",
        "analyst",
    )
    for k, v in zip(
        ("lines", "orders", "customers", "sales", "profit", "gross_loss"),
        raw.split("|"),
        strict=True,
    ):
        host.require(Decimal(v) == report["totals"][k], "SQL mismatch " + k)
    state["postgres"] = "6 checks passed"


def superset(report, previous, state):
    port = host.ENV["SS_PORT"]
    host.require(port in ("8088", "18088", "28088"), "Unknown port")
    dash = int(previous["url"].rstrip("/").split("/")[-1])
    cid = host.compose("ps", "-q", "superset")
    host.require(
        cid and host.compose("port", "superset", "8088") == f"127.0.0.1:{port}",
        "Check Superset binding",
    )

    def login():
        for _ in range(8):
            try:
                return API(port, host.ENV["ADMIN_PASSWORD"])
            except (ConnectionError, TimeoutError):
                time.sleep(3)
        raise RuntimeError("Superset connection timeout")

    api = login()
    linked = api.call(f"dashboard/{dash}/charts")["result"]
    mapping = {
        x.get("slice_name") or api.call(f"chart/{x['id']}")["result"]["slice_name"]: x[
            "id"
        ]
        for x in linked
    }
    charts = [(mapping[n], n) for n, _, _ in CHARTS]
    state["checks"] = verify(api, dash, charts, report)
    state["url"] = api.base + f"/superset/dashboard/{dash}/"

    def started():
        return datetime.fromisoformat(
            host.docker("inspect", "--format", "{{.State.StartedAt}}", cid).replace(
                "Z", "+00:00"
            )
        )

    original = datetime.strptime(previous["run"], "%Y%m%dT%H%M%S%fZ").replace(
        tzinfo=timezone.utc
    )
    if (
        started() > original
        and previous.get("checks") == state["checks"]
        and previous.get("stage")
        in ("restart verification", "API checks passed, browser review pending")
    ):
        state["restart"] = (
            "Original pre-restart results match the running service after restart"
        )
    else:
        before = started()
        host.compose("restart", "superset")
        host.require(
            started() > before
            and verify(login(), dash, charts, report) == state["checks"],
            "Superset restart check",
        )
        state["restart"] = "Verified on this run"


def finish(state, previous):
    report = reporting(state)
    database(report, state)
    for key, action in [
        ("superset", lambda part: superset(report, previous, part)),
        ("metabase", lambda part: service.run(report, part)),
    ]:
        print("Checking", key, flush=True)
        part = state[key] = {}
        try:
            action(part)
            part["status"] = "passed"
        except Exception as exc:
            part["status"] = "blocked"
            part["error_type"] = type(exc).__name__
            if isinstance(exc, (RuntimeError, ValueError, KeyError)):
                message = host.clean(str(exc))
                if len(message) < 180 and not message.startswith("Docker "):
                    part["detail"] = message
            print(
                key,
                "blocked",
                part.get("stage", "API"),
                part.get("detail", type(exc).__name__),
            )
    protected()
