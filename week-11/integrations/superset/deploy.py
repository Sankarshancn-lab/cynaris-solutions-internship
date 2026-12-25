"""Local-only Docker deployment for the Week 11 stakeholder dashboard."""

import csv
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
from pathlib import Path

from executive_reporting.metrics import read_rows
from executive_reporting.pipeline import protected

from .dashboard import API, setup, verify

W = Path(__file__).resolve().parents[2]
PRIVATE = W / ".runtime/bi"
ENV_FILE = PRIVATE / "studio.env"
ENV = {}
SOCKET = "npipe:////./pipe/docker_engine"


def require(value, reason):
    if not value:
        raise RuntimeError(reason)


def clean(s):
    for key, value in ENV.items():
        if key.endswith(("PASSWORD", "SECRET")):
            s = s.replace(value, "[private]")
    return s


def docker(*args, data=None, timeout=1000):
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ENV and not k.startswith(("COMPOSE_", "DOCKER_"))
    }
    p = subprocess.run(
        ["docker", "--host", SOCKET, *args],
        input=data or "",
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=timeout,
        env=env,
    )
    if p.returncode:
        msg = (
            clean((p.stdout + p.stderr)[-1800:]) if not data else clean(p.stderr[-650:])
        )
        raise RuntimeError(f"Docker {args[0]} failed. {msg}")
    return p.stdout.strip()


def compose(*args, **kwargs):
    return docker(
        "compose",
        "--env-file",
        str(ENV_FILE),
        "-p",
        ENV["PROJECT"],
        "-f",
        str(W / "infrastructure/compose.yaml"),
        *args,
        **kwargs,
    )


def capacity(limit):
    free = shutil.disk_usage(W).free / 2**30
    print(f"Available disk {free:.2f} GiB", flush=True)
    require(
        free >= limit,
        f"Storage guard paused deployment. Need {limit} GiB free for this step.",
    )


def choose_port():
    for port in (8088, 18088, 28088):
        try:
            with socket.socket() as s:
                s.bind(("127.0.0.1", port))
                return str(port)
        except OSError:
            continue
    raise RuntimeError("No free Superset port")


def images():
    if ENV_FILE.exists():
        ENV.update(
            dict(line.split("=", 1) for line in ENV_FILE.read_text().splitlines())
        )
        require(re.fullmatch("ml11[a-f0-9]{10}", ENV["PROJECT"]), "Invalid project")
        capacity(2)
        return
    capacity(7)
    port = choose_port()
    for key, name in [
        ("PG_IMAGE", "postgres:17-alpine"),
        ("SS_IMAGE", "apache/superset:6.1.0"),
    ]:
        print("Checking local image and pulling if missing", name, flush=True)
        if not docker("image", "ls", "-q", name):
            docker("pull", name)
        digests = json.loads(
            docker("image", "inspect", "--format", "{{json .RepoDigests}}", name)
        )
        repository = name.split(":")[0]
        matches = [
            v
            for v in digests
            if v.split("@")[0].removeprefix("docker.io/").removeprefix("library/")
            == repository
        ]
        require(matches, "Missing official repository digest for " + name)
        ENV[key] = matches[0]
        capacity(3)
    ENV.update(PROJECT="ml11" + secrets.token_hex(5), SS_PORT=port)
    for key in (
        "PG_PASSWORD",
        "META_PASSWORD",
        "ADMIN_PASSWORD",
        "SS_SECRET",
        "READER_PASSWORD",
    ):
        ENV[key] = secrets.token_hex(32)
    with ENV_FILE.open("x", encoding="ascii") as f:
        for k, v in ENV.items():
            f.write(f"{k}={v}\n")


def rows_csv(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    orders, customers = {}, {}
    for r in rows:
        writer.writerow(
            [
                r["row_id"],
                orders.setdefault(r["order_id"], len(orders) + 1),
                customers.setdefault(r["customer_id"], len(customers) + 1),
                *(
                    r[k]
                    for k in (
                        "order_date",
                        "region",
                        "category",
                        "sub_category",
                        "segment",
                        "sales",
                        "profit",
                        "discount",
                        "quantity",
                    )
                ),
            ]
        )
    return out.getvalue().rstrip("\n")


def sql(text, user="studio"):
    return compose(
        "exec",
        "-T",
        "warehouse",
        "psql",
        "-X",
        "-qAt",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        user,
        "-d",
        "retail",
        data=text + "\n",
    )


def warehouse(rows, report):
    compose("up", "-d", "--wait", "--wait-timeout", "150", "warehouse")
    for role, secret in [("ssmeta", "META_PASSWORD"), ("analyst", "READER_PASSWORD")]:
        if sql(f"SELECT 1 FROM pg_roles WHERE rolname='{role}';") != "1":
            sql(f"CREATE ROLE {role} LOGIN PASSWORD '{ENV[secret]}';")
    if sql("SELECT 1 FROM pg_database WHERE datname='ssmeta';") != "1":
        sql("CREATE DATABASE ssmeta OWNER ssmeta;")
    sql(
        "REVOKE CONNECT ON DATABASE ssmeta FROM PUBLIC; GRANT CONNECT ON DATABASE ssmeta TO ssmeta; ALTER ROLE analyst SET default_transaction_read_only=on;"
    )
    sql((W / "sql/reporting.sql").read_text().replace("-- LOAD_ROWS", rows_csv(rows)))
    result = sql(
        "SELECT count(*), count(distinct order_key), count(distinct customer_key), sum(sales), sum(profit),sum(gross_loss) FROM retail_performance;",
        "analyst",
    )
    from decimal import Decimal

    for key, v in zip(
        ("lines", "orders", "customers", "sales", "profit", "gross_loss"),
        result.split("|"),
        strict=True,
    ):
        require(
            Decimal(v) == Decimal(report["totals"][key]), "PostgreSQL mismatch " + key
        )
    require(
        sql("SELECT has_table_privilege('analyst','public.order_lines','SELECT');")
        == "f",
        "Reader permissions",
    )


def deploy(status, report):
    require(PRIVATE.resolve() == PRIVATE, "Unexpected runtime link")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    require(ENV_FILE.resolve() == ENV_FILE, "Unexpected credential path")
    status["stage"] = "docker"
    status["engine"] = docker(
        "info", "--format", "{{.ServerVersion}} {{.OSType}}", timeout=30
    )
    require(status["engine"].endswith(" linux"), "Start Docker Desktop in Linux mode")
    status["compose"] = docker("compose", "version")
    status["storage"] = docker("system", "df", timeout=90)
    images()
    for key in (
        "META_PASSWORD",
        "READER_PASSWORD",
        "ADMIN_PASSWORD",
        "PG_PASSWORD",
        "SS_SECRET",
    ):
        require(re.fullmatch("[a-f0-9]{64}", ENV[key]), "Unexpected secret format")
    require(ENV["SS_PORT"] in ("8088", "18088", "28088"), "Unexpected port")
    status["images"] = [ENV["PG_IMAGE"], ENV["SS_IMAGE"]]
    compose("config", "--quiet")
    status["stage"] = "warehouse"
    print("Creating private reporting views and checking six totals ...", flush=True)
    warehouse(read_rows(W.parent / "data/processed/superstore_cleaned.csv"), report)
    status["postgres_checks"] = 6
    status["stage"] = "superset initialization"
    print(
        "Preparing Superset. The first build and migrations may take several minutes ...",
        flush=True,
    )
    capacity(2.5)
    if not compose("ps", "-q", "superset"):
        compose("build", "superset")

        def once(*args):
            return compose("run", "--rm", "--no-deps", "-T", "superset", *args)

        once("superset", "db", "upgrade")
        if sql("SELECT 1 FROM pg_database WHERE datname='ssmeta';") == "1":
            exists = compose(
                "exec",
                "-T",
                "warehouse",
                "psql",
                "-X",
                "-At",
                "-U",
                "studio",
                "-d",
                "ssmeta",
                "-c",
                "SELECT count(*) FROM ab_user WHERE username='studio';",
            )
            if exists == "0":
                once(
                    "sh",
                    "-ec",
                    'superset fab create-admin --username studio --firstname Metric --lastname Loom --email studio@example.invalid --password "$STUDIO_ADMIN"',
                )
        once("superset", "init")
        compose("up", "-d", "--no-deps", "superset")
    status["stage"] = "health and authentication"
    port = ENV["SS_PORT"]

    def login():
        require(
            compose("port", "superset", "8088") == f"127.0.0.1:{port}",
            "Check Superset port ownership",
        )
        return API(port, ENV["ADMIN_PASSWORD"])

    api = login()
    status["stage"] = "dashboard"
    print("Provisioning charts and checking filtered query results ...", flush=True)
    dash, charts = setup(api, ENV["READER_PASSWORD"], report)
    status["url"] = api.base + f"/superset/dashboard/{dash}/"
    status["checks"] = verify(api, dash, charts, report)
    status["stage"] = "restart verification"
    compose("restart", "superset")
    status["after_restart"] = verify(login(), dash, charts, report)
    status["stage"] = "API checks passed, browser review pending"
    print("Dashboard", status["url"])
    print(
        "Login studio. Use ADMIN_PASSWORD from .runtime/bi/studio.env. Do not share it."
    )


def main(status, previous):
    protected()
    try:
        folder = W / ".runtime/reports"
        for name in ("index.html", "story.json", "executive.pptx", "evidence.csv"):
            require(
                hashlib.sha256((folder / name).read_bytes()).hexdigest()
                == previous["reports"][name],
                "Changed output " + name,
            )
        report = json.loads((folder / "story.json").read_text(encoding="utf-8"))
        from .dashboard import METRICS

        require(len(METRICS) == 5 and len(report["insights"]) == 5, "Evidence count")
        status["report_files_verified"] = 4
        deploy(status, report)
    finally:
        protected()
