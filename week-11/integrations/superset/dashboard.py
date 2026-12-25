"""Superset REST provisioning and data reconciliation for MetricLoom."""

import json
import math
import time
from http.client import IncompleteRead
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

METRICS = {
    "Revenue": "SUM(sales)",
    "Net profit": "SUM(profit)",
    "Margin": "SUM(profit)/NULLIF(SUM(sales),0)",
    "Orders": "COUNT(DISTINCT order_key)",
    "Gross loss": "SUM(gross_loss)",
}
CHARTS = [
    ("Revenue", "Revenue", None),
    ("Net profit", "Net profit", None),
    ("Profit margin", "Margin", None),
    ("Orders", "Orders", None),
    ("Annual revenue", "Revenue", "order_year"),
    ("Regional profit", "Net profit", "region"),
    ("Category margin", "Margin", "category"),
    ("Gross loss by segment", "Gross loss", "segment"),
]


class API:
    def __init__(self, port, password):
        self.base = f"http://127.0.0.1:{port}"
        self.client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
        self.headers = {"Content-Type": "application/json", "Referer": self.base + "/"}
        deadline = time.monotonic() + 180
        for attempt in range(1, 62):
            try:
                with self.client.open(self.base + "/health", timeout=5) as response:
                    if response.read().strip() != b"OK":
                        raise ConnectionError("Not ready")
                break
            except HTTPError as exc:
                if exc.code not in (502, 503, 504):
                    raise RuntimeError(f"Health HTTP {exc.code}") from None
                exc.close()
            except (ConnectionError, TimeoutError, URLError, IncompleteRead):
                pass
            if time.monotonic() >= deadline or attempt == 61:
                raise RuntimeError("Superset health timeout. Check container state.")
            if attempt in (1, 5, 15, 30, 45):
                print("Waiting for Superset health check ...", flush=True)
            time.sleep(min(attempt, 4))
        token = self.call(
            "security/login",
            {
                "username": "studio",
                "password": password,
                "provider": "db",
                "refresh": True,
            },
        )["access_token"]
        self.headers["Authorization"] = "Bearer " + token
        self.headers["X-CSRFToken"] = self.call("security/csrf_token/")["result"]

    def call(self, path, body=None, method=None):
        req = Request(
            self.base + "/api/v1/" + path,
            headers=self.headers,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
        )
        # Creation and update calls must never be replayed after an ambiguous failure.
        retryable = req.get_method() == "GET" or (
            req.get_method() == "POST" and path in {"security/login", "chart/data"}
        )
        attempts = 6 if retryable else 1
        for attempt in range(attempts):
            try:
                with self.client.open(req, timeout=60) as response:
                    return json.loads(response.read() or b"{}")
            except HTTPError as exc:
                exc.close()
                if exc.code not in (502, 503, 504) or attempt + 1 == attempts:
                    raise RuntimeError(
                        f"{path.split('?')[0]} HTTP {exc.code}"
                    ) from None
            except (ConnectionError, TimeoutError, URLError, IncompleteRead) as exc:
                if attempt + 1 == attempts:
                    raise RuntimeError(
                        f"{path.split('?')[0]} failed: {type(exc).__name__}"
                    ) from None
            time.sleep(min(2**attempt, 6))

    def ensure(self, kind, key, payload, update=False):
        query = urlencode({"q": "(page:0,page_size:100)"})
        matches = [
            x
            for x in self.call(kind + "/?" + query)["result"]
            if x.get(key) == payload[key]
        ]
        if len(matches) > 1:
            raise RuntimeError("Multiple matching " + kind)
        if matches:
            return matches[0]["id"]
        return self.call(kind + "/", payload)["id"]


def config(dataset, metric, dimension):
    fmt = {"Orders": ",.0f", "Margin": ".2%"}.get(metric, "$,.2f")
    kind = "table" if dimension else "big_number_total"
    form = dict(
        datasource=f"{dataset}__table",
        viz_type=kind,
        adhoc_filters=[],
        row_limit=100,
        time_range="No filter",
        y_axis_format=fmt,
    )
    if dimension:
        form.update(
            query_mode="aggregate",
            groupby=[dimension],
            metrics=[metric],
            percent_metrics=[],
            column_config={metric: {"d3NumberFormat": fmt}},
            show_cell_bars=True,
            order_desc=True,
        )
    else:
        form.update(metric=metric, header_font_size=0.4, subheader_font_size=0.15)
    query = dict(
        columns=[dimension] if dimension else [],
        metrics=[metric],
        filters=[],
        row_limit=100,
        orderby=[[metric, False]],
        extras={"having": "", "where": ""},
    )
    context = dict(
        datasource=dict(id=dataset, type="table"),
        queries=[query],
        force=True,
        result_format="json",
        result_type="full",
        form_data=form,
    )
    return form, context


def layout(charts):
    positions = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": dict(id="ROOT_ID", type="ROOT", children=["GRID_ID"]),
        "GRID_ID": dict(id="GRID_ID", type="GRID", parents=["ROOT_ID"], children=[]),
    }
    for idx, (cid, title) in enumerate(charts):
        number = 0 if idx < 4 else 1 + (idx - 4) // 2
        row = f"ROW-{number}"
        if row not in positions:
            positions["GRID_ID"]["children"].append(row)
            positions[row] = dict(
                id=row,
                type="ROW",
                parents=["ROOT_ID", "GRID_ID"],
                children=[],
                meta={"background": "BACKGROUND_TRANSPARENT"},
            )
        name = f"CHART-{cid}"
        positions[row]["children"].append(name)
        positions[name] = dict(
            id=name,
            type="CHART",
            parents=["ROOT_ID", "GRID_ID", row],
            children=[],
            meta=dict(
                chartId=cid,
                sliceName=title,
                width=3 if idx < 4 else 6,
                height=18 if idx < 4 else 39,
            ),
        )
    return positions


def reconcile(rows, metric, dimension, expected):
    if len(rows) != len(expected):
        raise ValueError("Group count mismatch " + metric)
    observed = {
        str(r[dimension]) if dimension else "total": float(r[metric]) for r in rows
    }
    if set(observed) != set(expected) or any(
        not math.isclose(
            v,
            float(expected[k]),
            rel_tol=1e-10,
            abs_tol=1e-8 if metric == "Margin" else 0.005,
        )
        for k, v in observed.items()
    ):
        raise ValueError("KPI mismatch " + metric)


def setup(api, password, report):
    db = api.ensure(
        "database",
        "database_name",
        dict(
            database_name="MetricLoom Retail",
            sqlalchemy_uri=f"postgresql+psycopg2://analyst:{password}@warehouse:5432/retail",
            expose_in_sqllab=True,
        ),
    )
    dataset = api.ensure(
        "dataset",
        "table_name",
        dict(database=db, schema="public", table_name="retail_performance"),
    )
    current = api.call(f"dataset/{dataset}")["result"]["metrics"]
    existing = {m["metric_name"]: m["expression"] for m in current}
    if not all(existing.get(k) == v for k, v in METRICS.items()):
        if any(k in existing and existing[k] != v for k, v in METRICS.items()):
            raise RuntimeError("Existing metric changed. Preserved.")
        metrics = [
            dict(id=m["id"], metric_name=m["metric_name"], expression=m["expression"])
            for m in current
        ]
        metrics.extend(
            dict(metric_name=k, expression=v)
            for k, v in METRICS.items()
            if k not in existing
        )
        api.call(f"dataset/{dataset}", {"metrics": metrics}, "PUT")
    title = "MetricLoom BI | Stakeholder Performance"
    dash = api.ensure(
        "dashboard", "dashboard_title", dict(dashboard_title=title, published=False)
    )
    chart_ids = []
    for name, metric, dimension in CHARTS:
        form, context = config(dataset, metric, dimension)
        cid = api.ensure(
            "chart",
            "slice_name",
            dict(
                slice_name=name,
                datasource_id=dataset,
                datasource_type="table",
                viz_type=form["viz_type"],
                params=json.dumps(form),
                query_context=json.dumps(context),
                dashboards=[dash],
            ),
        )
        chart_ids.append((cid, name))
    filters = []
    for column in ("region", "category", "segment"):
        filters.append(
            dict(
                id="NATIVE_FILTER-" + column,
                name=column.title(),
                filterType="filter_select",
                targets=[dict(datasetId=dataset, column={"name": column})],
                defaultDataMask={"extraFormData": {}, "filterState": {}},
                cascadeParentIds=[],
                scope=dict(rootPath=["ROOT_ID"], excluded=[]),
                type="NATIVE_FILTER",
                controlValues=dict(
                    multiSelect=True,
                    enableEmptyFilter=False,
                    searchAllOptions=False,
                    inverseSelection=False,
                ),
            )
        )
    prior = api.call(f"dashboard/{dash}")["result"]
    if not prior.get("published"):
        api.call(
            f"dashboard/{dash}",
            dict(
                position_json=json.dumps(layout(chart_ids)),
                json_metadata=json.dumps({"native_filter_configuration": filters}),
                published=True,
            ),
            "PUT",
        )
    return dash, chart_ids


def verify(api, dash, chart_ids, report):
    result = api.call(f"dashboard/{dash}")["result"]
    metadata = json.loads(result["json_metadata"])
    if (
        not result["published"]
        or len(metadata.get("native_filter_configuration", [])) != 3
    ):
        raise ValueError("Dashboard filters or publication missing")
    saved = {x["id"] for x in api.call(f"dashboard/{dash}/charts")["result"]}
    if saved != {k for k, _ in chart_ids}:
        raise ValueError("Dashboard membership mismatch")
    groups = {i["dimension"]: i["groups"] for i in report["insights"]}
    names = {
        "Revenue": "sales",
        "Net profit": "profit",
        "Orders": "orders",
        "Margin": "margin",
        "Gross loss": "gross_loss",
    }
    for (cid, _), (_, metric, dim) in zip(chart_ids, CHARTS):
        saved_chart = api.call(f"chart/{cid}")["result"]
        raw = saved_chart.get("query_context")
        if raw:
            ctx = json.loads(raw) if isinstance(raw, str) else raw
        else:
            params = json.loads(saved_chart["params"])
            _, ctx = config(int(params["datasource"].split("__")[0]), metric, dim)
            if params.get("metrics", [params.get("metric")]) != [metric]:
                raise ValueError("Unexpected saved chart metric")
            ctx["form_data"] = params
        expected = (
            groups["year" if dim == "order_year" else dim]
            if dim
            else {"total": report["totals"]}
        )
        rows = api.call("chart/data", ctx)["result"][0]["data"]
        reconcile(rows, metric, dim, {k: g[names[metric]] for k, g in expected.items()})
        if not dim:
            for col in ("region", "category", "segment"):
                value = sorted(groups[col])[0]
                ctx["queries"][0]["filters"] = [dict(col=col, op="IN", val=[value])]
                rows = api.call("chart/data", ctx)["result"][0]["data"]
                reconcile(
                    rows, metric, None, {"total": groups[col][value][names[metric]]}
                )
    return dict(saved_charts=len(saved), filtered_checks=12, filters=3)
