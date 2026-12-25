"""Provision only the private Week 11 Metabase application and its metadata DB."""

import json
import re
import secrets
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from integrations.superset import deploy as host

from .questions import CARDS, DIMS, EXTRA, FILTERS, check_result, layout, query

PRIVATE = host.PRIVATE
CONFIG = PRIVATE / "metabase.env"
EMAIL = "studio@example.com"
IMAGE = "metabase/metabase:v0.65.12"
TITLE = "MetricLoom BI | Self-Service Analytics"
DB = "MetricLoom Retail"
COLLECTION = "MetricLoom | Retail questions"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class API:
    def __init__(self, port):
        self.base = "http://127.0.0.1:" + port
        self.headers = {"Content-Type": "application/json"}
        self.client = build_opener(ProxyHandler({}), NoRedirect())

    def call(self, path, data=None, method=None, timeout=90):
        req = Request(
            self.base + "/api/" + path,
            data=json.dumps(data).encode() if data is not None else None,
            headers=self.headers,
            method=method,
        )
        try:
            with self.client.open(req, timeout=timeout) as response:
                return json.loads(response.read() or b"{}")
        except HTTPError as exc:
            self.failure = {"http": exc.code, "endpoint": path.split("?")[0]}
            if path.endswith("/query"):
                try:
                    details = json.loads(exc.read(32768))
                    if isinstance(details, dict):
                        errors = details.get("errors")
                        if isinstance(errors, dict):
                            self.failure["invalid_fields"] = [
                                k
                                for k in errors
                                if k
                                in (
                                    "parameters",
                                    "type",
                                    "target",
                                    "id",
                                    "value",
                                    "ignore_cache",
                                    "dashboard_id",
                                    "card_id",
                                    "query",
                                )
                            ]
                        message = str(details.get("message", "")).lower()
                        self.failure["hints"] = [
                            w
                            for w in (
                                "parameter",
                                "mapping",
                                "dimension",
                                "target",
                                "field",
                                "invalid",
                                "missing",
                                "permission",
                                "unknown",
                                "filter",
                                "validation",
                                "schema",
                                "type",
                                "query",
                                "required",
                                "column",
                                "database",
                            )
                            if w in message
                        ]
                except (ValueError, OSError):
                    pass
            exc.close()
            raise RuntimeError(
                f"{req.get_method()} {path.split('?')[0]} HTTP {exc.code}"
            ) from None

    def login(self, password, first=False):
        for _ in range(100):
            try:
                if self.call("health", timeout=4).get("status") == "ok":
                    break
            except (URLError, TimeoutError, ConnectionError, RuntimeError):
                pass
            time.sleep(3)
        else:
            raise RuntimeError("Metabase startup timeout")
        props = self.call("session/properties")
        if first and props.get("setup-token") and not props.get("has-user-setup"):
            reply = self.call(
                "setup",
                dict(
                    token=props["setup-token"],
                    user=dict(
                        email=EMAIL,
                        password=password,
                        first_name="Metric",
                        last_name="Loom",
                    ),
                    prefs=dict(
                        site_name="MetricLoom BI",
                        site_locale="en",
                        allow_tracking=False,
                    ),
                ),
            )
        else:
            reply = self.call("session", dict(username=EMAIL, password=password))
        self.headers["X-Metabase-Session"] = reply["id"]
        host.require(
            self.call("user/current")["email"] == EMAIL, "Unexpected Metabase account"
        )

    def ensure(self, kind, name, payload, listing=None):
        if kind in ("dashboard", "card"):
            listing = f"collection/{payload['collection_id']}/items"
        values = self.call(listing or kind)
        values = values["data"] if isinstance(values, dict) else values
        found = [x for x in values if x.get("name") == name and not x.get("archived")]
        host.require(len(found) <= 1, "Duplicate saved object " + name)
        if found:
            if "collection_id" in payload:
                host.require(
                    found[0].get("model", kind) == kind,
                    "Collection conflict " + name,
                )
            return found[0]["id"]
        return self.call(kind, dict(name=name, **payload))["id"]


def config():
    host.require(CONFIG.resolve() == CONFIG, "Unexpected configuration link")
    if not CONFIG.exists():
        for port in (3000, 13000, 23000):
            try:
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", port))
                break
            except OSError:
                continue
        else:
            raise RuntimeError("Metabase ports busy")
        if not host.docker("image", "ls", "-q", IMAGE):
            host.capacity(4)
            print("Pulling the Metabase image ...", flush=True)
            host.docker("pull", IMAGE)
        host.capacity(2)
        digests = json.loads(
            host.docker("image", "inspect", "--format", "{{json .RepoDigests}}", IMAGE)
        )
        image = next(
            x
            for x in digests
            if x.removeprefix("docker.io/").startswith("metabase/metabase@sha256:")
        )
        values = dict(
            MB_IMAGE=image,
            MB_PORT=str(port),
            MB_META_PASSWORD=secrets.token_hex(32),
            MB_ENCRYPTION=secrets.token_hex(32),
            MB_LOGIN="Aa9_" + secrets.token_hex(18),
            MB_PROJECT=host.ENV["PROJECT"],
        )
        with CONFIG.open("x", encoding="ascii") as file:
            for k, v in values.items():
                file.write(k + "=" + v + "\n")
    values = dict(line.split("=", 1) for line in CONFIG.read_text().splitlines())
    host.require(
        values["MB_PROJECT"] == host.ENV["PROJECT"]
        and values["MB_PORT"] in {"3000", "13000", "23000"},
        "Unexpected Metabase project",
    )
    host.require(
        re.fullmatch(
            r"(docker.io/)?metabase/metabase@sha256:[0-9a-f]{64}", values["MB_IMAGE"]
        ),
        "Unexpected image",
    )
    for key in ("MB_ENCRYPTION", "MB_META_PASSWORD"):
        host.require(
            re.fullmatch("[a-f0-9]{64}", values[key]), "Invalid private configuration"
        )
    host.ENV.update(values)
    return values


def compose(*args):
    return host.docker(
        "compose",
        "--env-file",
        str(host.ENV_FILE),
        "--env-file",
        str(CONFIG),
        "-p",
        host.ENV["PROJECT"],
        "-f",
        str(host.W / "infrastructure/compose.yaml"),
        "-f",
        str(host.W / "infrastructure/metabase.yaml"),
        *args,
    )


def metadata():
    if host.sql("SELECT 1 FROM pg_roles WHERE rolname='ml11meta';") != "1":
        host.sql(
            f"CREATE ROLE ml11meta LOGIN PASSWORD '{host.ENV['MB_META_PASSWORD']}';"
        )
    if host.sql("SELECT 1 FROM pg_database WHERE datname='ml11meta';") != "1":
        host.sql("CREATE DATABASE ml11meta OWNER ml11meta;")
    host.require(
        host.sql(
            "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname='ml11meta';"
        )
        == "ml11meta",
        "Unexpected metadata database owner",
    )
    host.sql(
        "REVOKE CONNECT ON DATABASE ml11meta FROM PUBLIC; GRANT CONNECT ON DATABASE ml11meta TO ml11meta;"
    )


def configure(api, state):
    state["stage"] = "connect reporting view"
    db = api.ensure(
        "database",
        DB,
        dict(
            engine="postgres",
            details=dict(
                host="warehouse",
                port=5432,
                dbname="retail",
                user="analyst",
                password=host.ENV["READER_PASSWORD"],
                ssl=False,
            ),
            is_full_sync=True,
        ),
    )
    for _ in range(60):
        tables = api.call(f"database/{db}/metadata")["tables"]
        table = next(
            (
                t
                for t in tables
                if t["name"] == "retail_performance" and t.get("schema") == "public"
            ),
            None,
        )
        if table:
            fields = {f["name"]: f["id"] for f in table.get("fields", [])}
            if {
                "sales",
                "profit",
                "gross_loss",
                "order_key",
                "order_year",
                *FILTERS,
            } <= fields.keys():
                break
        time.sleep(3)
    else:
        raise RuntimeError("Reporting view schema sync timeout")
    state["stage"] = "saved questions"
    collection = api.ensure("collection", COLLECTION, dict(color="#087C78"))
    ids = []
    for name, metric, group, display in CARDS:
        spec = query(db, table["id"], fields, metric, group)
        ids.append(
            api.ensure(
                "card",
                name,
                dict(
                    collection_id=collection,
                    dataset_query=spec,
                    display=display,
                    visualization_settings={},
                    type="question",
                ),
            )
        )
    extras = []
    for name, sql, _, _ in EXTRA:
        spec = {"database": db, "type": "native", "native": {"query": sql}}
        extras.append(
            api.ensure(
                "card",
                name,
                dict(
                    collection_id=collection,
                    dataset_query=spec,
                    display="table",
                    visualization_settings={},
                    type="question",
                ),
            )
        )
    state["stage"] = "dashboard layout"
    dashboard = api.ensure(
        "dashboard",
        TITLE,
        dict(
            collection_id=collection,
            description="Historical Superstore results for 2014–2017. Use the filters to explore sales and profit.",
        ),
    )
    path = f"dashboard/{dashboard}"
    saved = api.call(path)
    if not saved.get("dashcards"):
        api.call(path, layout(ids, fields), "PUT")
    state.update(url=api.base + "/" + path, questions=ids + extras)
    return path, ids, extras, fields


def execute_saved(api, path, linked, cid, parameter=None, trace=None):
    """Execute a dashboard placement in context, or a standalone SQL question."""
    label = "unfiltered"
    params = []
    if cid in linked:
        placement = linked[cid]
        endpoint = f"{path}/dashcard/{placement['id']}/card/{cid}/query"
        if parameter is not None:
            definition, value = parameter
            label = definition["id"]
            matches = [
                m
                for m in placement["parameter_mappings"]
                if m["parameter_id"] == label and m.get("card_id", cid) == cid
            ]
            host.require(
                len(matches) == 1, "Missing or duplicate parameter mapping " + label
            )
            params = [
                dict(
                    id=label,
                    type=definition["type"],
                    target=matches[0]["target"],
                    value=[value],
                )
            ]
    else:
        host.require(
            parameter is None, "Standalone question cannot use a dashboard filter"
        )
        endpoint = f"card/{cid}/query"
    if trace is not None:
        trace.update(endpoint=endpoint, filter=label)
    result = api.call(endpoint, {"parameters": params})
    host.require(
        result.get("status") == "completed", f"Question {cid} failed ({label})"
    )
    return result["data"]["rows"]


def verify(api, report, setup, trace=None):
    path, ids, extras, _ = setup
    saved = api.call(path)
    placements = [c for c in saved["dashcards"] if c.get("card_id")]
    linked = {c["card_id"]: c for c in placements}
    parameters = {p["id"]: p for p in saved["parameters"]}
    host.require(
        len(placements) == len(ids) == len(linked)
        and set(ids) == set(linked)
        and set(parameters) == set(FILTERS),
        "Dashboard or filter mismatch",
    )
    groups = {i["dimension"]: i["groups"] for i in report["insights"]}
    checks = 0
    for cid, (name, metric, group, _) in zip(ids, CARDS, strict=True):
        if trace is not None:
            trace["question"] = name
        expected = groups[DIMS[group]] if group else {"total": report["totals"]}
        check_result(
            execute_saved(api, path, linked, cid, trace=trace), metric, expected
        )
        mapping = linked[cid]["parameter_mappings"]
        host.require(
            {m["parameter_id"] for m in mapping} == set(FILTERS),
            "Filter mapping missing",
        )
        if group is None:
            for key in FILTERS:
                label = (
                    "West"
                    if key == "region" and "West" in groups[key]
                    else sorted(groups[key])[0]
                )
                rows = execute_saved(
                    api, path, linked, cid, (parameters[key], label), trace
                )
                check_result(rows, metric, {"total": groups[key][label]})
                checks += 1
    for cid, (name, _, metric, key) in zip(extras, EXTRA, strict=True):
        if trace is not None:
            trace["question"] = name
        check_result(
            execute_saved(api, path, linked, cid, trace=trace), metric, groups[key]
        )
    return dict(
        questions=len(ids) + len(extras),
        filtered_queries=checks,
        filters=len(parameters),
    )


def run(report, state):
    state["stage"] = "image and storage"
    values = config()
    state["image"] = values["MB_IMAGE"]
    state["stage"] = "metadata"
    metadata()
    state["stage"] = "startup"
    compose("up", "-d", "--no-deps", "metabase")

    def login(first):
        host.require(
            compose("port", "metabase", "3000") == "127.0.0.1:" + values["MB_PORT"],
            "Unexpected Metabase binding",
        )
        api = API(values["MB_PORT"])
        api.login(values["MB_LOGIN"], first)
        return api

    print("Waiting for Metabase initialization ...", flush=True)
    api = login(True)
    setup = configure(api, state)
    state["stage"] = "query validation"
    state["checks"] = verify(api, report, setup)
    state["stage"] = "restart"
    compose("restart", "metabase")
    state["after_restart"] = verify(login(False), report, setup)
    state["stage"] = "API checks passed"
