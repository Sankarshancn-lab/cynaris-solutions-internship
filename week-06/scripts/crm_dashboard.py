"""Launch CRM reporting locally. Reuses Day 3 authentication and Batch 2 safeguards."""

import csv
import io
import json
import math
import os
import re
import socket
import sqlite3
import subprocess
import sys
import time
import webbrowser
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve()
W = HERE.parents[1]
PRIVATE = W / "reports/environment/crm"
DB = PRIVATE / "crm.db"
EVAL = W / "reports/evaluation"
SHOTS = W / "screenshots/day_05"
VENV = Path.home() / "Vanna AI/.venv/Scripts/python.exe"
STATE = PRIVATE / "dashboard_state_v1.json"
API = "http://127.0.0.1:8088"
SLUG = "p74-crm-sales-day05"
DASH = API + "/superset/dashboard/" + SLUG + "/"
TITLE = "P74 | CRM sales pipeline"
TABLE = "p74_crm_deals_v1"
BASE = "http://127.0.0.1:8502"
COLUMNS = "opportunity_id,deal_stage,product,regional_office,sales_agent,manager,close_date,close_value,sales_price"
sys.path[:0] = [str(W / "scripts"), str(W / "src")]
os.environ["ANONYMIZED_TELEMETRY"] = "False"


def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    temp.replace(path)


def source():
    db = sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


def review():
    import train_crm as crm

    with closing(source()) as db:
        values, digest = crm.verify(db)
    report = EVAL / "day05_vanna_20261224T183305994640Z.json"
    if not report.exists():
        report = max(EVAL.glob("day05_vanna_*.json"))
    data = json.loads(report.read_text(encoding="utf-8"))
    rows = data["attempts"]
    need(
        data["db_sha256"] == digest and len(rows) == len(crm.TESTS) == 10,
        "Batch 2 source or count mismatch",
    )
    need({r["question"] for r in rows} == set(crm.TESTS), "Unexpected question set")
    for r in rows:
        key = crm.TESTS[r["question"]]
        sql = re.fullmatch(
            r"\s*select\s+([a-z_]+)\s+from\s+crm_kpis\s*;?\s*", r["sql"], re.IGNORECASE
        )
        need(
            sql
            and sql[1].lower() == key == r["metric"] == r["expected_metric"]
            and r["executed"]
            and r["correct"]
            and all(
                math.isclose(r[k], values[key], rel_tol=0, abs_tol=1e-8)
                for k in ("actual", "expected")
            ),
            "Batch 2 mismatch: " + key,
        )
    print("[PASS] Rechecked all 10 saved first answers")
    return digest


def ai():
    import train_crm as crm

    from day01.generator import Baseline

    _, retrieve, notes, examples = crm.train()

    class Assistant(Baseline):
        def get_similar_question_sql(self, question, **kwargs):
            return examples

        def get_related_documentation(self, question, **kwargs):
            return [
                "One precomputed row. Select exactly one column without expressions, aliases, LIMIT or filters."
            ] + [notes[k] for k in retrieve(question)]

        def extract_sql(self, llm_response, **kwargs):
            text = llm_response.strip()
            block = re.fullmatch(
                r"\x60{3}(?:sql|sqlite)?\s*(.*?)\s*\x60{3}",
                text,
                re.IGNORECASE | re.DOTALL,
            )
            return block[1] if block else text

    engine = Assistant(crm.DDL)
    engine.config["initial_prompt"] = (
        "Return exactly SELECT column_name FROM crm_kpis; using one existing column. Only SQL."
    )
    return engine


def ui():
    import pandas as pd
    import plotly.express as px
    import streamlit as st
    import train_crm as crm
    from sqlglot.errors import SqlglotError

    st.set_page_config(page_title="P74 | Sales desk", layout="wide")
    st.markdown(
        """<style>.block-container{padding-top:3.5rem;max-width:1580px}
    [data-testid="stMetric"]{border-top:3px solid #14a794;background:#138d8910;padding:12px;border-radius:9px}
    [data-testid="stMetricValue"]{font-size:1.6rem}
    .crm-table table{width:100%;font-size:14px}.crm-table th{position:sticky;top:0;background:#11435b;color:white}
    .crm-table th,.crm-table td{text-align:right;padding:7px 14px}.crm-table tr:nth-child(even){background:#138d890c}
    .crm-table :is(th,td):first-child{text-align:left}</style>""",
        unsafe_allow_html=True,
    )
    st.caption("CYNARIS SOLUTIONS    /    P74    /    SALES OPERATIONS")
    st.title("CRM pipeline & performance")
    with closing(source()) as db:
        df = pd.read_sql_query(f"SELECT {COLUMNS} FROM crm_deals", db)
    st.sidebar.header("Portfolio filters")
    for field in ("regional_office", "product", "manager", "deal_stage"):
        chosen = st.sidebar.multiselect(
            field.replace("_", " ").title(), sorted(df[field].unique())
        )
        if chosen:
            df = df[df[field].isin(chosen)]
    st.sidebar.link_button("Open Superset", DASH)
    st.sidebar.caption(
        "Filters apply to Performance. Ask Vanna uses the full CRM snapshot."
    )
    summary, ask = st.tabs(["Performance", "Ask Vanna"])
    with summary:
        if df.empty:
            st.warning("No matching opportunities. Clear a filter.")
        else:
            won = df[df.deal_stage == "Won"]
            closed = df.close_value.notna().sum()
            active = df[df.close_value.isna()]
            for cell, (label, val) in zip(
                st.columns(5),
                [
                    ("Opportunities", f"{len(df):,}"),
                    ("Won revenue", "$" + f"{won.close_value.sum():,.0f}"),
                    ("Won deals", f"{len(won):,}"),
                    ("Win rate", f"{len(won) / closed:.2%}" if closed else "—"),
                    ("Open deals", f"{len(active):,}"),
                ],
                strict=True,
            ):
                cell.metric(label, val)
            st.caption(
                f"Win rate uses closed deals. Open pipeline at list price: USD {active.sales_price.sum():,.0f}, assuming one unit per deal. Negotiated open values are unknown."
            )
            a, b = st.columns([3, 2])

            def plot(cell, fig):
                fig.update_layout(
                    height=315,
                    margin={"t": 50, "l": 12, "b": 14, "r": 14},
                    showlegend=False,
                )
                cell.plotly_chart(fig, width="stretch")

            if not won.empty:
                trend = (
                    won.groupby(won.close_date.str[:7]).close_value.sum().sort_index()
                )
                plot(
                    a,
                    px.line(
                        x=trend.index,
                        y=trend.values,
                        markers=True,
                        title="Monthly won revenue · USD",
                        labels={"x": "Close month", "y": "Revenue"},
                        color_discrete_sequence=["#078879"],
                    ),
                )
            else:
                a.info("No wins in this selection.")
            counts = df.deal_stage.value_counts()
            plot(
                b,
                px.bar(
                    x=counts.index,
                    y=counts.values,
                    color=counts.index,
                    title="Stage mix",
                    labels={"x": "Stage", "y": "Deals"},
                    color_discrete_sequence=[
                        "#0b9188",
                        "#486897",
                        "#da9053",
                        "#9374aa",
                    ],
                ),
            )
            field = st.radio(
                "Compare performance",
                ["sales_agent", "product", "regional_office", "manager"],
                horizontal=True,
                format_func=lambda s: s.replace("_", " ").title(),
            )
            grouped = (
                df.assign(wins=df.deal_stage.eq("Won"))
                .groupby(field)
                .agg(
                    deals=("deal_stage", "size"),
                    won=("wins", "sum"),
                    closed=("close_value", "count"),
                    revenue=("close_value", "sum"),
                )
            )
            grouped["win_rate_pct"] = (
                100 * grouped.won / grouped.closed.replace(0, float("nan"))
            ).round(2)
            grouped = grouped.sort_values("revenue", ascending=False)
            display = grouped.copy()
            display["revenue"] = display["revenue"].map("${:,.0f}".format)
            display["win_rate_pct"] = display["win_rate_pct"].map(
                lambda rate: "—" if pd.isna(rate) else f"{rate:.2f}%"
            )
            display = display.reset_index()
            display.columns = [
                field.replace("_", " ").title(),
                "Deals",
                "Won",
                "Closed",
                "Revenue",
                "Win rate",
            ]
            st.markdown(
                '<div class="crm-table" style="max-height:255px;overflow:auto">'
                + display.to_html(index=False, escape=True, border=0)
                + "</div>",
                unsafe_allow_html=True,
            )
            st.download_button(
                "Download comparison",
                grouped.to_csv(),
                "crm_comparison.csv",
                "text/csv",
                on_click="ignore",
            )
    with ask:
        st.subheader("Ask about one company-wide KPI")
        st.caption(
            "Vanna · ChromaDB · Qwen 2.5 Coder · read-only SQLite. Confirm the selected metric below."
        )
        with st.form("question"):
            q = st.text_input(
                "Business question",
                "What revenue did we realize from closed won deals in dollars?",
                max_chars=180,
            )
            submit = st.form_submit_button("Run question", type="primary")
        if submit:
            allowed = {
                "won",
                "win",
                "wins",
                "closed",
                "revenue",
                "value",
                "lost",
                "lose",
                "loss",
                "opportunities",
                "deals",
                "leads",
                "prospecting",
                "open",
                "pipeline",
                "account",
                "accounts",
                "engaging",
                "rate",
                "sales",
            }
            if not set(re.findall("[a-z]+", q.lower())) & allowed or re.search(
                r"\b(by|per region|where|delete|drop|update|insert|select|top|region|agent|manager|product|monthly|quarter|office|west|east|central|north|south)\b|\d|;",
                q,
                re.IGNORECASE,
            ):
                st.warning(
                    "Ask for one overall sales KPI. Use Performance for breakdowns."
                )
            else:
                try:
                    with st.spinner("Retrieving definitions and checking SQL…"):
                        engine = st.cache_resource(ai)()
                        sql = engine.generate_sql(
                            question=q, allow_llm_to_see_data=False
                        )
                        with closing(source()) as db:
                            key, value = crm.execute(db, sql)
                    fmt = f"{value:,.0f}"
                    if key.endswith("_pct"):
                        fmt = f"{value:.2f}%"
                    elif key in (
                        "won_revenue",
                        "average_won_deal",
                        "open_list_price_proxy",
                    ):
                        fmt = "$" + f"{value:,.2f}"
                    st.metric(key.replace("_", " ").title(), fmt)
                    st.write(crm.NOTES[key])
                    st.code(sql, language="sql")
                    st.caption(
                        "SQL passed the allowlist. Check the metric definition against your question."
                    )
                except (
                    OSError,
                    ValueError,
                    TypeError,
                    RuntimeError,
                    KeyError,
                    sqlite3.Error,
                    SqlglotError,
                ):
                    st.warning(
                        "No validated answer. Check Ollama or rephrase as one KPI."
                    )
        with st.expander("Available KPI definitions"):
            for note in crm.NOTES.values():
                st.write(note)


def ready(url):
    try:
        with urlopen(url, timeout=3) as r:
            return r.status == 200
    except OSError:
        return False


def wait_for(test, seconds, label):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return
        time.sleep(2)
    raise RuntimeError("Timed out waiting for " + label)


def docker():
    def engine():
        return (
            subprocess.run(
                ["docker", "info", "--format", "{{.ServerVersion}}"],
                capture_output=True,
                check=False,
            ).returncode
            == 0
        )

    if not engine():
        desktop = (
            Path(os.environ.get("ProgramFiles", "C:/Program Files"))
            / "Docker/Docker/Docker Desktop.exe"
        )
        need(desktop.exists(), "Open Docker Desktop and retry")
        os.startfile(desktop)
        wait_for(engine, 180, "Docker Desktop")
    for service in ("analytics", "superset"):
        name = "cynaris_w6-" + service + "-1"
        project = subprocess.check_output(
            [
                "docker",
                "inspect",
                "-f",
                '{{index .Config.Labels "com.docker.compose.project"}}',
                name,
            ],
            text=True,
        ).strip()
        need(project == "cynaris_w6", "Unexpected Docker project")
        subprocess.run(["docker", "start", name], check=True)
        if service == "analytics":
            wait_for(
                lambda name=name: (
                    subprocess.run(
                        [
                            "docker",
                            "exec",
                            name,
                            "pg_isready",
                            "-U",
                            "p74_owner",
                            "-d",
                            "p74",
                        ],
                        capture_output=True,
                        check=False,
                    ).returncode
                    == 0
                ),
                60,
                "PostgreSQL",
            )
    wait_for(lambda: ready(API + "/health"), 150, "Superset")


def mirror():
    buf = io.StringIO()
    with closing(source()) as db:
        csv.writer(buf, lineterminator="\n").writerows(
            db.execute(f"SELECT {COLUMNS} FROM crm_deals")
        )
    sql = f"""BEGIN;
CREATE TEMP TABLE incoming(opportunity_id text PRIMARY KEY,deal_stage text,product text,
regional_office text,sales_agent text,manager text,close_date date,close_value integer,sales_price integer);
COPY incoming FROM STDIN WITH (FORMAT csv);
{buf.getvalue()}\\.
DO $crm$ BEGIN
IF to_regclass('public.{TABLE}') IS NULL THEN
 CREATE TABLE public.{TABLE} (LIKE incoming INCLUDING ALL);
 INSERT INTO public.{TABLE} SELECT * FROM incoming;
 COMMENT ON TABLE public.{TABLE} IS 'P74 CRM snapshot v1';
END IF;
IF obj_description('public.{TABLE}'::regclass,'pg_class') IS DISTINCT FROM 'P74 CRM snapshot v1'
 OR (SELECT count(*) FROM incoming)<>8800
 OR EXISTS (SELECT * FROM incoming EXCEPT ALL SELECT * FROM public.{TABLE})
 OR EXISTS (SELECT * FROM public.{TABLE} EXCEPT ALL SELECT * FROM incoming)
THEN RAISE EXCEPTION 'Snapshot conflict. Existing table preserved.'; END IF;
END $crm$;
GRANT SELECT ON public.{TABLE} TO p74_reader;
COMMIT;
"""
    subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            "cynaris_w6-analytics-1",
            "psql",
            "-X",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "p74_owner",
            "-d",
            "p74",
        ],
        input=sql.encode(),
        check=True,
    )


REV = "SUM(CASE WHEN deal_stage='Won' THEN close_value ELSE 0 END)"
COUNT = "COUNT(*)"
SPECS = [
    ("Opportunities", None, COUNT, ",d"),
    ("Won revenue", None, REV, "$,.0f"),
    (
        "Win rate",
        None,
        "100.0 * SUM(CASE WHEN deal_stage='Won' THEN 1 ELSE 0 END) / NULLIF(COUNT(close_value),0)",
        ".2f",
    ),
    ("Open deals", None, "SUM(CASE WHEN close_date IS NULL THEN 1 ELSE 0 END)", ",d"),
    ("Pipeline by stage", "deal_stage", COUNT, ",d"),
    ("Revenue by office", "regional_office", REV, "$,.0f"),
    ("Revenue by product", "product", REV, "$,.0f"),
    ("Revenue by manager", "manager", REV, "$,.0f"),
]


def payload(ds, spec):
    title, dim, expression, fmt = spec
    viz = "echarts_timeseries_bar" if dim else "big_number_total"
    metric = {
        "expressionType": "SQL",
        "sqlExpression": expression,
        "label": "Value",
        "hasCustomLabel": True,
        "optionName": "metric_crm",
    }
    form = {
        "datasource": f"{ds}__table",
        "viz_type": viz,
        "adhoc_filters": [],
        "time_range": "No filter",
        "y_axis_format": fmt,
        "row_limit": 100,
        "extra_form_data": {},
    }
    if dim:
        form.update(
            x_axis=dim,
            metrics=[metric],
            groupby=[],
            show_value=True,
            show_legend=False,
            rich_tooltip=True,
            truncate_metric=False,
            x_axis_label_rotation=25,
            order_desc=True,
        )
    else:
        form.update(
            metric=metric,
            header_font_size=0.36,
            subheader="Percent of closed deals" if title == "Win rate" else "",
        )
    query = {
        "columns": [dim] if dim else [],
        "metrics": [metric],
        "filters": [],
        "orderby": [[metric, False]] if dim else [],
        "row_limit": 100,
        "is_timeseries": False,
        "extras": {"having": "", "where": ""},
    }
    ctx = {
        "datasource": {"id": ds, "type": "table"},
        "force": False,
        "queries": [query],
        "form_data": form,
        "result_format": "json",
        "result_type": "full",
    }
    return {
        "slice_name": title,
        "datasource_id": ds,
        "datasource_type": "table",
        "viz_type": viz,
        "params": json.dumps(form),
        "query_context": json.dumps(ctx),
    }


def layout(ds, ids):
    root, grid = "ROOT_ID", "GRID_ID"
    pos = {
        "DASHBOARD_VERSION_KEY": "v2",
        root: {"id": root, "type": "ROOT", "children": [grid]},
        grid: {"id": grid, "type": "GRID", "parents": [root], "children": []},
    }
    for j, group in enumerate([ids[:4], ids[4:6], ids[6:]]):
        row = f"ROW-crm{j}"
        pos[grid]["children"].append(row)
        pos[row] = {
            "id": row,
            "type": "ROW",
            "parents": [root, grid],
            "children": [],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        for cid in group:
            key = f"CHART-crm{cid}"
            pos[row]["children"].append(key)
            pos[key] = {
                "type": "CHART",
                "id": key,
                "children": [],
                "parents": [root, grid, row],
                "meta": {
                    "chartId": cid,
                    "sliceName": SPECS[ids.index(cid)][0],
                    "width": 12 // len(group),
                    "height": 20 if j == 0 else 43,
                },
            }
    filters = []
    for col in ("regional_office", "manager", "product"):
        filters.append(
            {
                "id": "NATIVE_FILTER-crm" + col,
                "name": col.replace("_", " ").title(),
                "type": "NATIVE_FILTER",
                "filterType": "filter_select",
                "targets": [{"datasetId": ds, "column": {"name": col}}],
                "scope": {"rootPath": [root], "excluded": []},
                "cascadeParentIds": [],
                "defaultDataMask": {
                    "extraFormData": {},
                    "filterState": {},
                    "ownState": {},
                },
                "controlValues": {
                    "multiSelect": True,
                    "enableEmptyFilter": False,
                    "searchAllOptions": False,
                    "inverseSelection": False,
                },
            }
        )
    return {
        "position_json": json.dumps(pos),
        "json_metadata": json.dumps(
            {
                "native_filter_configuration": filters,
                "expanded_slices": {},
                "timed_refresh_immune_slices": [],
                "refresh_frequency": 0,
            }
        ),
    }


def validate_chart(call, item, spec, region=None):
    title, dim, expr, _ = spec
    ctx = json.loads(item["query_context"])
    ctx["force"] = True
    if region:
        ctx["queries"][0]["filters"] = [
            {"col": "regional_office", "op": "IN", "val": [region]}
        ]
    response = call("chart/data", ctx)["result"][0]
    need(not response.get("error"), "Chart error: " + title)
    rows = response["data"]
    query = "SELECT " + (dim or "'total'") + ", " + expr + " FROM crm_deals"
    if region:
        query += " WHERE regional_office=?"
    if dim:
        query += " GROUP BY " + dim
    with closing(source()) as db:
        expected = dict(db.execute(query, (region,) if region else ()))
    actual = {r[dim] if dim else "total": float(r["Value"]) for r in rows}
    need(
        len(rows) == len(expected)
        and actual.keys() == expected.keys()
        and all(
            math.isclose(actual[k], v, abs_tol=0.0001) for k, v in expected.items()
        ),
        "Chart mismatch: " + title,
    )
    return actual


def configure(digest):
    from connect_day03 import ENV, Superset, read_keys

    client = Superset(read_keys(ENV)["P74_ADMIN"])

    def call(path, body=None, method=None):
        req = Request(
            API + "/api/v1/" + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers=client.headers,
            method=method,
        )
        try:
            with client.http.open(req, timeout=80) as response:
                return json.load(response)
        except HTTPError as exc:
            raise RuntimeError(
                f"Superset {path} HTTP {exc.code}. Credentials and response withheld."
            ) from None

    dbid = int(json.loads((EVAL / "day03_sql_lab.json").read_text())["database_id"])
    state = (
        json.loads(STATE.read_text())
        if STATE.exists()
        else {"digest": digest, "charts": []}
    )
    need(state["digest"] == digest, "Different CRM snapshot")
    if "dataset" not in state:
        ds = client.find(
            "dataset",
            lambda r: (
                r.get("table_name") == TABLE
                and r.get("schema") == "public"
                and (r.get("database") or {}).get("id") == dbid
            ),
        )
        state["dataset"] = (
            ds
            or call(
                "dataset/", {"database": dbid, "schema": "public", "table_name": TABLE}
            )["id"]
        )
        save(STATE, state)
    ds = state["dataset"]
    obj = call(f"dataset/{ds}")["result"]
    need(
        ds != 1
        and obj["table_name"] == TABLE
        and set(COLUMNS.split(",")) <= {c["column_name"] for c in obj["columns"]},
        "Unexpected CRM dataset",
    )
    if "dashboard" not in state:
        need(
            client.find(
                "dashboard",
                lambda r: r.get("slug") == SLUG or r.get("dashboard_title") == TITLE,
            )
            is None,
            "CRM draft exists without local state. Review before retry.",
        )
        state["dashboard"] = call(
            "dashboard/", {"dashboard_title": TITLE, "slug": SLUG, "published": False}
        )["id"]
        save(STATE, state)
    dash = state["dashboard"]
    before = call(f"dashboard/{dash}")["result"]
    need(
        dash != 1 and before["slug"] == SLUG and not before["published"],
        "Expected the separate CRM draft",
    )
    ids = state["charts"]
    all_data = {}
    filtered = {}
    with closing(source()) as db:
        region = db.execute("SELECT MIN(regional_office) FROM crm_deals").fetchone()[0]
    for i, spec in enumerate(SPECS):
        if len(ids) == i:
            item = payload(ds, spec)
            item["dashboards"] = [dash]
            ids.append(call("chart/", item)["id"])
            save(STATE, state)
        chart = call(f"chart/{ids[i]}")["result"]
        need(
            chart["datasource_id"] == ds and chart["slice_name"] == spec[0],
            "Chart identity mismatch",
        )
        all_data[spec[0]] = validate_chart(call, chart, spec)
        filtered[spec[0]] = validate_chart(call, chart, spec, region)
        print("[MATCH]", spec[0], "| all and", region)
    if not state.get("configured"):
        call(f"dashboard/{dash}", layout(ds, ids), "PUT")
    current = call(f"dashboard/{dash}")["result"]
    pos = json.loads(current["position_json"])
    need(
        {
            x["meta"]["chartId"]
            for x in pos.values()
            if isinstance(x, dict) and x.get("type") == "CHART"
        }
        == set(ids),
        "CRM dashboard layout incomplete",
    )
    need(
        len(json.loads(current["json_metadata"])["native_filter_configuration"]) == 3,
        "Missing filters",
    )
    state["configured"] = True
    save(STATE, state)
    return {**state, "full": all_data, "office": region, "filtered": filtered}


def streamlit():
    log = PRIVATE / "streamlit_8502.log"
    if ready(BASE + "/_stcore/health"):
        need(
            (PRIVATE / "app_path_8502.txt").is_file()
            and (PRIVATE / "app_path_8502.txt").read_text() == str(HERE),
            "Port 8502 is busy",
        )
        return
    with socket.socket() as sock:
        need(sock.connect_ex(("127.0.0.1", 8502)) != 0, "Another app is using 8502")
    with log.open("wb") as out:
        process = subprocess.Popen(
            [
                str(VENV),
                "-m",
                "streamlit",
                "run",
                str(HERE),
                "--global.developmentMode=false",
                "--server.address=127.0.0.1",
                "--server.port=8502",
                "--server.headless=true",
                "--browser.gatherUsageStats=false",
                "--server.fileWatcherType=none",
                "--",
                "--ui",
            ],
            stdout=out,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            cwd=W,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    wait_for(lambda: ready(BASE + "/_stcore/health"), 60, "Streamlit. See " + str(log))
    need(process.poll() is None, "Streamlit exited. See " + str(log))
    (PRIVATE / "app_path_8502.txt").write_text(str(HERE))


def app_checks(browser):
    p = browser.new_page(viewport={"width": 1660, "height": 1280})
    p.goto(BASE, wait_until="domcontentloaded")
    p.get_by_text("CRM pipeline & performance", exact=True).first.wait_for(
        timeout=60000
    )
    p.get_by_text("$10,005,534", exact=True).first.wait_for(timeout=20000)
    p.locator('[data-testid="stPlotlyChart"]').nth(1).wait_for(timeout=30000)
    button = p.get_by_role("button", name="Download comparison", exact=True).first
    p.locator(
        '[data-testid="stDownloadButton"], [data-testid="stException"]'
    ).first.wait_for(timeout=45000)
    need(
        not p.locator('[data-testid="stException"]:visible').count(),
        "Streamlit error. Check private streamlit_8502.log",
    )
    with p.expect_download(timeout=20000) as download:
        button.click(timeout=15000)
    with Path(download.value.path()).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    need(
        sum(int(r["deals"]) for r in rows) == 8800
        and sum(float(r["revenue"]) for r in rows) == 10005534
        and sum(int(r["won"]) for r in rows) == 4238,
        "Downloaded comparison totals differ",
    )
    print("[PASS] Browser CSV download and three totals")
    p.wait_for_timeout(1200)
    p.screenshot(path=str(SHOTS / "W6D5_01_crm_dashboard.png"))
    p.get_by_role("tab", name="Ask Vanna").click()
    p.get_by_role("button", name="Run question").click()
    p.get_by_text("$10,005,534.00", exact=True).first.wait_for(timeout=170000)
    p.locator("code").filter(
        has_text=re.compile(r"select\s+won_revenue\s+from\s+crm_kpis", re.IGNORECASE)
    ).first.wait_for(timeout=15000)
    p.wait_for_timeout(600)
    p.screenshot(
        path=str(SHOTS / "W6D5_02_natural_language_interface.png"),
        clip={"x": 0, "y": 0, "width": 1660, "height": 920},
    )
    p.close()


def superset_checks(browser):
    from connect_day03 import ENV, read_keys

    p = browser.new_page(viewport={"width": 1850, "height": 1580})
    p.goto(API + "/login/", wait_until="domcontentloaded")
    p.locator('input[name="username"],#username').first.fill("admin")
    p.locator('input[type="password"]').first.fill(read_keys(ENV)["P74_ADMIN"])
    p.locator('button[type="submit"],input[type="submit"]').first.click()
    p.wait_for_function("!location.pathname.includes('/login')", timeout=30000)
    p.goto(DASH, wait_until="domcontentloaded", timeout=60000)
    p.get_by_text("$10,005,534", exact=False).first.wait_for(timeout=70000)
    for spec in SPECS:
        p.get_by_text(spec[0], exact=True).first.wait_for(timeout=20000)
    p.locator("canvas:visible").nth(3).wait_for(timeout=30000)
    p.wait_for_timeout(1800)
    need(
        not p.locator(
            '.anticon-warning:visible,[data-icon="warning"]:visible,.ant-alert-error:visible'
        ).count(),
        "Check CRM dashboard warnings",
    )
    p.screenshot(path=str(SHOTS / "W6D5_03_superset_crm.png"), full_page=True)
    p.close()


def main():
    from playwright.sync_api import Error, sync_playwright

    need(
        HERE.name == "crm_dashboard.py" and W.name == "week-06",
        "Save as week-06/scripts/crm_dashboard.py",
    )
    evidence = EVAL / "day05_dashboard.json"
    result = {
        "complete": False,
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    SHOTS.mkdir(parents=True, exist_ok=True)
    stage = "Batch 2 checks"
    try:
        digest = review()
        result["verified_answers"] = 10
        stage = "Ollama and Vanna"
        if not ready("http://127.0.0.1:11434/api/tags"):
            subprocess.Popen(
                ["ollama", "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wait_for(lambda: ready("http://127.0.0.1:11434/api/tags"), 40, "Ollama")
        subprocess.run(
            [str(VENV), "-c", "import streamlit,plotly,vanna,chromadb,sqlglot"],
            check=True,
        )
        stage = "Streamlit startup"
        print("Starting", BASE)
        streamlit()
        with sync_playwright() as pw:
            stage = "Browser launch"
            for channel in ("msedge", "chrome", None):
                try:
                    browser = pw.chromium.launch(channel=channel, headless=True)
                    break
                except Error:
                    continue
            else:
                raise RuntimeError("Playwright could not launch Edge or Chrome")
            try:
                stage = "Streamlit dashboard and live Vanna question"
                app_checks(browser)
                result["live_revenue_query"] = True
                result["csv_verified"] = True
                print("[PASS]", stage)
                stage = "Docker and CRM PostgreSQL snapshot"
                docker()
                mirror()
                stage = "Superset CRM setup and query checks"
                result["superset"] = configure(digest)
                print("[PASS] Separate draft", DASH)
                stage = "Superset browser review"
                superset_checks(browser)
                result["superset_rendered"] = True
            finally:
                browser.close()
        result["complete"] = True
        print(
            "[PASS] 8 Superset charts, 8 office checks, live Vanna revenue and 3 screenshots"
        )
        webbrowser.open(BASE)
        webbrowser.open(DASH)
    finally:
        result["last_stage"] = stage
        if not result["complete"]:
            evidence = PRIVATE / "batch3_partial.json"
        save(evidence, result)
        print("Last stage:", stage, "| Report:", evidence)
        print("Streamlit:", BASE, "| Superset:", DASH)


if __name__ == "__main__":
    if "--ui" in sys.argv:
        ui()
    else:
        main()
