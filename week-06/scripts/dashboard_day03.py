"""Create a local Superset dashboard and compare its chart data with SQLite."""

import hashlib
import json
import math
import sqlite3
import webbrowser
from datetime import UTC, datetime
from urllib.error import HTTPError
from urllib.request import Request

from connect_day03 import API, ENV, SOURCE, Superset, W, need, read_keys

OUT = W / "reports/evaluation"
INFO = json.loads((OUT / "day03_sql_lab.json").read_text("utf-8"))
ID = INFO["dataset_id"]
DS = {"id": ID, "type": "table"}
NAME = "P74 | Superstore sales and profitability"
SLUG = "p74-superstore-day03"
STATE = W / "reports/environment/day03_dashboard.json"
STAMP = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
MONEY = "$,.2f"
METRICS = [
    ("Revenue", "SUM(sales)", MONEY),
    ("Profit", "SUM(profit)", MONEY),
    ("Orders", "COUNT(DISTINCT order_id)", ",.0f"),
    ("Customers", "COUNT(DISTINCT customer_id)", ",.0f"),
    ("Average order value", "SUM(sales) / NULLIF(COUNT(DISTINCT order_id),0)", MONEY),
    ("Profit margin", "SUM(profit) / NULLIF(SUM(sales),0)", ".2%"),
]
CARDS = [
    (label, "big_number_total", None, i) for i, (label, _, _) in enumerate(METRICS)
]
SPECS = CARDS + [
    ("Monthly revenue", "echarts_timeseries_line", "order_date", 0),
    ("Revenue by region", "echarts_timeseries_bar", "region", 0),
    ("Category revenue share", "pie", "category", 0),
    ("Revenue by segment", "echarts_timeseries_bar", "segment", 0),
    ("Profit by subcategory", "echarts_timeseries_bar", "sub_category", 1),
    ("Top 10 products by revenue", "table", "product_name", 0),
]


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def request(route, payload=None, method=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(API + "/api/v1/" + route, data, client.headers, method=method)
    try:
        with client.http.open(req, timeout=90) as reply:
            raw = reply.read()
            return json.loads(raw) if raw else {}
    except HTTPError as exc:
        message = exc.read().decode(errors="replace")[:500]
        if any(
            word in message.lower() for word in ("token", "password", "secret", "://")
        ):
            message = "Response withheld. Check Superset logs locally."
        raise SystemExit(f"{route} HTTP {exc.code}: {message}") from None


def chart(spec):
    title, kind, dim, n = spec
    label, sql, fmt = METRICS[n]
    metric = {
        "expressionType": "SQL",
        "sqlExpression": sql,
        "label": label,
        "hasCustomLabel": True,
        "optionName": f"metric_p74_{n}",
    }
    monthly = dim == "order_date"
    limit = 10 if kind == "table" else 1000
    form = {
        "viz_type": kind,
        "datasource": f"{ID}__table",
        "time_range": "No filter",
        "granularity_sqla": "order_date",
        "adhoc_filters": [],
        "row_limit": limit,
        "color_scheme": "supersetColors",
    }
    groups = [dim] if dim else []
    query = {
        "columns": groups,
        "metrics": [metric],
        "filters": [],
        "granularity": "order_date",
        "time_range": "No filter",
        "row_limit": limit,
        "orderby": [[metric, False]],
        "is_timeseries": False,
    }
    if not dim:
        form.update(metric=metric, y_axis_format=fmt, header_font_size=0.32)
    elif kind == "pie":
        form.update(
            metric=metric,
            groupby=groups,
            donut=True,
            show_labels=True,
            label_type="key_percent",
            show_legend=True,
            number_format=fmt,
        )
    elif kind == "table":
        form.update(
            groupby=groups,
            query_mode="aggregate",
            metrics=[metric],
            order_by_cols=[],
            order_desc=True,
            percent_metrics=[],
            column_config={label: {"d3NumberFormat": fmt}},
            page_length=10,
        )
    else:
        form.update(
            x_axis=dim,
            groupby=[],
            metrics=[metric],
            show_legend=False,
            y_axis_format="$,.0f",
            show_value=not monthly,
            x_axis_sort="name" if monthly else "sum",
            x_axis_sort_asc=monthly,
            orientation="horizontal" if dim == "sub_category" else "vertical",
        )
        if monthly:
            form.update(
                time_grain_sqla="P1M", x_axis_time_format="%b %Y", show_value=False
            )
            query.update(
                columns=[],
                is_timeseries=True,
                extras={"time_grain_sqla": "P1M"},
                orderby=[],
            )
    ctx = {
        "datasource": DS,
        "queries": [query],
        "result_format": "json",
        "result_type": "full",
        "form_data": form,
        "force": True,
    }
    return {
        "slice_name": title,
        "viz_type": kind,
        "datasource_id": ID,
        "datasource_type": "table",
        "params": json.dumps(form),
        "query_context": json.dumps(ctx),
    }


def validate(db, spec, payload, filtered=False):
    title, kind, dim, n = spec
    ctx = json.loads(payload["query_context"])
    query = ctx["queries"][0]
    where = ""
    if filtered:
        for key, value in [
            ("region", "West"),
            ("category", "Technology"),
            ("segment", "Consumer"),
        ]:
            query["filters"].append({"col": key, "op": "IN", "val": [value]})
        query["time_range"] = "2017-01-01 : 2018-01-01"
        where = (
            " WHERE region='West' AND category='Technology' AND segment='Consumer'"
            " AND date(order_date)>='2017-01-01' AND date(order_date)<'2018-01-01'"
        )
    result = request("chart/data", ctx)["result"][0]
    need(result.get("status") == "success", f"Query failed: {title}")
    label, sql, _ = METRICS[n]
    column = "substr(order_date,1,7)" if dim == "order_date" else dim
    statement = f"SELECT {column or '1'}, {sql} FROM order_items" + where
    if dim:
        statement += " GROUP BY 1 ORDER BY 2 DESC"
    if kind == "table":
        statement += " LIMIT 10"
    expected = {str(k): float(v) for k, v in db.execute(statement)}
    actual = {}
    for row in result["data"]:
        key = str(row[dim]) if dim and dim != "order_date" else "1"
        if dim == "order_date":
            val = row.get("__timestamp", row.get(dim))
            if isinstance(val, (float, int)):
                key = datetime.fromtimestamp(val / 1000, UTC).strftime("%Y-%m")
            else:
                key = str(val)[:7]
        actual[key] = float(row[label])
    need(
        len(actual) == len(result["data"]) and actual.keys() == expected.keys(),
        f"{title}: groups differ. Expected {len(expected)}, received {len(actual)}",
    )
    for k, v in expected.items():
        need(
            math.isclose(actual[k], v, rel_tol=1e-10, abs_tol=1e-7),
            f"{title}: mismatch for {k}",
        )
    print(
        "[PASS]",
        title,
        "filtered" if filtered else "all",
        len(actual),
        "groups",
        flush=True,
    )
    return actual


def layout(ids):
    root, grid = "ROOT_ID", "GRID_ID"
    pos = {
        "DASHBOARD_VERSION_KEY": "v2",
        root: {"id": root, "type": "ROOT", "children": [grid]},
        grid: {"id": grid, "type": "GRID", "children": [], "parents": [root]},
    }
    rows = [
        ([0, 1, 2, 3, 4, 5], [2] * 6, 17),
        ([6, 7], [8, 4], 42),
        ([8, 9], [6, 6], 38),
        ([10, 11], [6, 6], 58),
    ]
    for j, (indexes, widths, height) in enumerate(rows):
        rid = f"ROW-p74-{j}"
        pos[grid]["children"].append(rid)
        pos[rid] = {
            "id": rid,
            "type": "ROW",
            "parents": [root, grid],
            "children": [],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        for i, width in zip(indexes, widths, strict=True):
            cid = f"CHART-p74-{i}"
            pos[rid]["children"].append(cid)
            pos[cid] = {
                "id": cid,
                "type": "CHART",
                "parents": [root, grid, rid],
                "children": [],
                "meta": {
                    "chartId": ids[i],
                    "sliceName": SPECS[i][0],
                    "width": width,
                    "height": height,
                },
            }
    return pos


def filters():
    configs = []
    for col in ["order_date", "region", "category", "segment"]:
        date = col == "order_date"
        configs.append(
            {
                "id": "NATIVE_FILTER-p74-" + col,
                "name": col.replace("_", " ").title(),
                "filterType": "filter_time" if date else "filter_select",
                "type": "NATIVE_FILTER",
                "targets": [{}]
                if date
                else [{"datasetId": ID, "column": {"name": col}}],
                "defaultDataMask": {
                    "extraFormData": {},
                    "filterState": {},
                    "ownState": {},
                },
                "cascadeParentIds": [],
                "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
                "controlValues": {}
                if date
                else {
                    "multiSelect": True,
                    "enableEmptyFilter": False,
                    "inverseSelection": False,
                    "searchAllOptions": True,
                },
            }
        )
    return configs


def build(payloads):
    state = json.loads(STATE.read_text("utf-8")) if STATE.exists() else {"charts": []}
    if "id" not in state:
        need(
            not client.find("dashboard", lambda r: r.get("slug") == SLUG),
            "Slug already exists. Preserve that dashboard and check local state.",
        )
        state["id"] = request(
            "dashboard/", {"dashboard_title": NAME, "slug": SLUG, "published": False}
        )["id"]
        save(STATE, state)
    did = state["id"]
    route = f"dashboard/{did}"
    dash = request(route)["result"]
    need(
        dash["slug"] == SLUG and dash["dashboard_title"] == NAME,
        "Dashboard identity changed",
    )
    ids = state["charts"]
    for i, payload in enumerate(payloads):
        if i == len(ids):
            cid = request("chart/", {**payload, "dashboards": [did]})["id"]
            ids.append(cid)
            save(STATE, state)
        info = request(f"chart/{ids[i]}")["result"]
        need(
            info["slice_name"] == payload["slice_name"] and info["datasource_id"] == ID,
            "Saved chart changed. Review before continuing.",
        )
    native = filters()
    if not state.get("complete"):
        metadata = {
            "native_filter_configuration": native,
            "color_scheme": "supersetColors",
            "timed_refresh_immune_slices": [],
            "refresh_frequency": 0,
        }
        request(
            route,
            {
                "position_json": json.dumps(layout(ids)),
                "json_metadata": json.dumps(metadata),
                "published": False,
            },
            "PUT",
        )
    saved = request(route)["result"]
    positions = json.loads(saved["position_json"])
    need(
        {
            v["meta"]["chartId"]
            for v in positions.values()
            if isinstance(v, dict) and v.get("type") == "CHART"
        }
        == set(ids),
        "Incomplete layout",
    )

    def filter_ids():
        data = json.loads(request(route)["result"]["json_metadata"] or "{}")
        return {f["id"] for f in data.get("native_filter_configuration", [])}

    wanted = {f["id"] for f in native}
    if filter_ids() != wanted and not state.get("complete"):
        request(
            route + "/filters",
            {"modified": native, "deleted": [], "reordered": [f["id"] for f in native]},
            "PUT",
        )
    need(filter_ids() == wanted, "Filter configuration was not saved")
    state["complete"] = True
    save(STATE, state)
    return state


def inspect_browser(url, state):
    """Capture the live dashboard. Verify one real filter by observing its chart query."""
    from playwright.sync_api import Error, sync_playwright

    shots = W / "screenshots/day_03"
    shots.mkdir(parents=True, exist_ok=True)
    status = {"loaded_chart_ids": [], "west_filter": False}
    ids = state["charts"]
    seen = set()
    with sqlite3.connect(SOURCE.as_uri() + "?mode=ro", uri=True) as db:
        west = db.execute(
            "SELECT SUM(sales) FROM order_items WHERE region='West'"
        ).fetchone()[0]
    db.close()

    def observe(response):
        if "/api/v1/chart/data" not in response.url or response.status != 200:
            return
        try:
            body = response.request.post_data_json or {}
            sid = int((body.get("form_data") or {}).get("slice_id") or 0)
            result = response.json()["result"][0]
            if result.get("status") != "success" or not result.get("data"):
                return
            if sid in ids:
                seen.add(sid)
            row = result["data"][0]
            if sid == ids[0] and len(result["data"]) == 1:
                value = row.get("Revenue")
                if value is not None and math.isclose(
                    float(value), west, abs_tol=0.005
                ):
                    status["west_filter"] = True
        except (Error, KeyError, TypeError, ValueError, IndexError):
            return

    with sync_playwright() as pw:
        for channel in ("msedge", "chrome", None):
            try:
                browser = pw.chromium.launch(channel=channel, headless=True)
                break
            except Error:
                continue
        else:
            return {"browser": "Unavailable", "west_filter": False}
        page = browser.new_page(viewport={"width": 1800, "height": 2300})
        page.set_default_timeout(12000)
        try:
            page.goto(API + "/login/", wait_until="domcontentloaded", timeout=45000)
            page.locator(
                'input[name="username"], #username, input[autocomplete="username"]'
            ).first.fill("admin")
            page.locator('input[type="password"]').first.fill(
                read_keys(ENV)["P74_ADMIN"]
            )
            page.locator('button[type="submit"],input[type="submit"]').first.click()
            page.wait_for_function(
                "!location.pathname.includes('/login')", timeout=30000
            )
            page.on("response", observe)
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.locator(".dashboard-component-chart").first.wait_for(timeout=45000)
            for _ in range(90):
                if len(seen) == len(ids):
                    break
                page.wait_for_timeout(500)
            page.wait_for_timeout(1600)
            status["rendered_tiles"] = page.locator(
                ".dashboard-component-chart"
            ).count()
            status["loaded_chart_ids"] = sorted(seen)
            page.screenshot(path=str(shots / "W6D3_01_overview.png"), full_page=True)
            region = page.get_by_text("Region", exact=True).first
            if not region.is_visible():
                toggle = page.locator(
                    '[data-test="filter-bar__expand-button"],[aria-label="Expand filters"],[title="Expand filters"]'
                ).first
                if toggle.is_visible():
                    toggle.click()
            region.wait_for()
            selector = region.locator(
                "xpath=ancestor::*[.//input[@role='combobox']][1]"
            )
            selector.locator(
                ".ant-select-selector, input[role='combobox']"
            ).first.click()
            page.locator(".ant-select-item-option").filter(
                has_text="West"
            ).first.click()
            page.keyboard.press("Escape")
            page.get_by_role("button", name="Apply filters").first.click()
            for _ in range(50):
                if status["west_filter"]:
                    break
                page.wait_for_timeout(500)
            if status["west_filter"]:
                page.wait_for_timeout(2500)
                page.screenshot(path=str(shots / "W6D3_02_west.png"), full_page=True)
                status["west_revenue"] = round(west, 2)
        except Error as exc:
            status["review"] = str(exc).splitlines()[0][:120]
        finally:
            browser.close()
    return status


def export_dashboard(did):
    """Keep the original deployment bundle private until inspected."""
    import io
    import zipfile

    endpoint = API + f"/api/v1/dashboard/export/?q=!({did})"
    req = Request(endpoint, headers=client.headers)
    with client.http.open(req, timeout=90) as reply:
        data = reply.read()
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        paths = bundle.namelist()
        count = sum("/charts/" in p and p.endswith((".yaml", ".yml")) for p in paths)
        need(
            bundle.testzip() is None and count >= 12, "Check dashboard export contents"
        )
    archive = STATE.parent / f"superset_day03_{STAMP}.zip"
    archive.write_bytes(data)
    print("Private export:", archive)
    return {"charts": count, "sha256": hashlib.sha256(data).hexdigest()}


def main():
    global client
    need(
        hashlib.sha256(SOURCE.read_bytes()).hexdigest() == INFO["source_sha256"],
        "Source changed",
    )
    client = Superset(read_keys(ENV)["P74_ADMIN"])
    data = request(f"dataset/{ID}")["result"]
    need(
        data["table_name"] == "superstore"
        and data["schema"] == "public"
        and data["database"]["id"] == INFO["database_id"],
        "Dataset changed",
    )
    required = {d for _, _, d, _ in SPECS if d} | {
        "sales",
        "order_id",
        "customer_id",
        "profit",
    }
    need(required <= {c["column_name"] for c in data["columns"]}, "Missing fields")
    payloads = [chart(spec) for spec in SPECS]
    db = sqlite3.connect(SOURCE.as_uri() + "?mode=ro", uri=True)
    try:
        checks = {
            s[0]: validate(db, s, p) for s, p in zip(SPECS, payloads, strict=True)
        }
        sample = {
            s[0]: validate(db, s, p, True)
            for s, p in zip(CARDS, payloads[:6], strict=True)
        }
    finally:
        db.close()
    state = build(payloads)
    url = f"{API}/superset/dashboard/{state['id']}/"
    report = OUT / "day03_dashboard.json"
    save(
        report,
        {
            "dashboard_id": state["id"],
            "chart_ids": state["charts"],
            "dataset": ID,
            "validated_utc": STAMP,
            "all": checks,
            "west_technology_consumer_2017": sample,
            "native_filters": [f["name"] for f in filters()],
            "browser_review": "pending",
        },
    )
    print(
        "PASS: 12 chart queries, six filtered KPI queries, layout and four filter definitions"
    )
    print(url, report, sep="\n")
    evidence = json.loads(report.read_text("utf-8"))
    print("Capturing live dashboard. Allow up to two minutes.", flush=True)
    evidence["browser_review"] = inspect_browser(url, state)
    save(report, evidence)
    print("Browser result:", evidence["browser_review"])
    webbrowser.open(url)
    evidence["export"] = export_dashboard(state["id"])
    save(report, evidence)
    check = evidence["browser_review"]
    if check.get("west_filter") and len(check.get("loaded_chart_ids", [])) == 12:
        print("PASS: observed all 12 chart data responses and West revenue")
    else:
        print("REVIEW: browser interaction or some chart responses remain unverified")
    doc = W / "docs/day03.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    if not doc.exists():
        description = [
            "# Day 3 | Superstore sales and profitability",
            "Open the local draft in Superset as its owner. The dashboard uses public.superstore and a read-only PostgreSQL role.",
            "## Measures",
            *[f"- {label} — `{sql}`" for label, sql, _ in METRICS],
            "## Validation",
            "Compare full chart results and six KPI queries for West, Technology, Consumer, 2017 against the Day 1 SQLite source. The browser separately checks West revenue. Review the browser fields before claiming a successful interaction.",
            "[SQL Lab checks](../reports/evaluation/day03_sql_lab.json)  ",
            "[Chart checks and browser status](../reports/evaluation/day03_dashboard.json)",
            "## Repeat",
            "Run `python week-06/scripts/dashboard_day03.py` from the repository root with the internship environment active and both containers running. Keep local state and raw exports under reports/environment private. The dashboard stays in draft.",
        ]
        doc.write_text("\n\n".join(description) + "\n", encoding="utf-8")
    print("Dashboard:", url)


if __name__ == "__main__":
    main()
