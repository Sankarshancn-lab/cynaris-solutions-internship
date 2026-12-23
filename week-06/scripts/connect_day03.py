"""P74: provision a private analytics database and validate Superset SQL Lab."""

import csv
import hashlib
import io
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

W = Path(__file__).resolve().parents[1]
D = W / "docker"
PRIVATE = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "CynarisP74"
BASE = D / "compose.yaml"
OVERLAY = D / "analytics.yaml"
ENV = PRIVATE / "superset.env"
PG = PRIVATE / "analytics.env"
SOURCE = W.parent / "database/internship.db"
API = "http://127.0.0.1:8088"
NAME = "P74 Superstore"
TABLE = "superstore"
TARGET = (9994, 5009, 793, 37873, 2297200.86, 286397.02, 458.61)
QUERY = """SELECT COUNT(*) AS line_count, COUNT(DISTINCT order_id) AS orders,
COUNT(DISTINCT customer_id) AS customers, SUM(quantity) AS units,
ROUND(SUM(sales),2) AS revenue, ROUND(SUM(profit),2) AS profit,
ROUND(SUM(sales)/NULLIF(COUNT(DISTINCT order_id),0),2) AS aov
FROM public.superstore"""
COMPOSE = """services:
  superset:
    image: cynaris-p74-superset:6.1.0-pg
    build:
      context: ./driver
      dockerfile: Dockerfile
  analytics:
    image: postgres:16.14-alpine
    environment:
      POSTGRES_DB: p74
      POSTGRES_USER: p74_owner
      POSTGRES_PASSWORD: ${P74_OWNER:?Missing private credential}
    volumes:
      - analytics_data:/var/lib/postgresql/data
    mem_limit: 512m
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U p74_owner -d p74"]
      interval: 3s
      timeout: 4s
      retries: 30
volumes:
  analytics_data:
"""
DOCKERFILE = """FROM apache/superset:6.1.0
USER root
RUN if command -v uv >/dev/null 2>&1; then \\
      uv pip install --no-cache --python /app/.venv/bin/python --only-binary :all: psycopg2-binary==2.9.11; \\
    else \\
      python -m pip --python /app/.venv/bin/python install --no-cache-dir --only-binary=:all: psycopg2-binary==2.9.11; \\
    fi
USER superset
RUN /app/.venv/bin/python -c "import psycopg2; print(psycopg2.__version__)"
"""
LOAD = r"""BEGIN;
CREATE TEMP TABLE incoming (
row_id integer PRIMARY KEY, order_id text NOT NULL, customer_id text NOT NULL,
order_date date NOT NULL, region text NOT NULL, segment text NOT NULL,
category text NOT NULL, sub_category text NOT NULL, product_name text NOT NULL,
sales numeric NOT NULL, profit numeric NOT NULL, quantity integer NOT NULL);
COPY incoming FROM STDIN WITH (FORMAT csv);
"""
FINISH = r"""\.
DO $$
BEGIN
IF (SELECT ROW(count(*),count(DISTINCT order_id),count(DISTINCT customer_id),
sum(quantity),round(sum(sales),2),round(sum(profit),2),
round(sum(sales)/nullif(count(DISTINCT order_id),0),2)) FROM incoming)
IS DISTINCT FROM ROW(9994::bigint,5009::bigint,793::bigint,37873::bigint,
2297200.86::numeric,286397.02::numeric,458.61::numeric)
THEN RAISE EXCEPTION 'KPI mismatch'; END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.superstore (LIKE incoming INCLUDING ALL);
DO $$
BEGIN
IF NOT EXISTS (SELECT 1 FROM public.superstore) THEN
  INSERT INTO public.superstore SELECT * FROM incoming;
ELSIF EXISTS (SELECT * FROM public.superstore EXCEPT SELECT * FROM incoming)
   OR EXISTS (SELECT * FROM incoming EXCEPT SELECT * FROM public.superstore) THEN
  RAISE EXCEPTION 'Existing Superstore data differs. Preserved.';
END IF;
END $$;
\getenv reader_password P74_READER
SELECT 'CREATE ROLE p74_reader LOGIN' WHERE NOT EXISTS
(SELECT 1 FROM pg_roles WHERE rolname='p74_reader') \gexec
ALTER ROLE p74_reader PASSWORD :'reader_password';
ALTER ROLE p74_reader SET default_transaction_read_only = on;
ALTER ROLE p74_reader SET statement_timeout = '30s';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE TEMPORARY ON DATABASE p74 FROM PUBLIC;
GRANT CONNECT ON DATABASE p74 TO p74_reader;
GRANT USAGE ON SCHEMA public TO p74_reader;
GRANT SELECT ON public.superstore TO p74_reader;
COMMIT;
"""


def need(ok, reason):
    if not ok:
        raise SystemExit(reason)


def keep(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        need(path.read_text("utf-8") == text, f"Existing file differs: {path}")
    else:
        with path.open("x", encoding="utf-8", newline="\n") as file:
            file.write(text)


def read_keys(path):
    return dict(
        line.split("=", 1) for line in path.read_text("utf-8").splitlines() if line
    )


def docker(*args, data=None, capture=False, extra=None):
    return subprocess.run(
        ["docker", *args],
        check=True,
        input=data,
        env={**os.environ, **(extra or {})},
        stdout=subprocess.PIPE if capture else None,
    ).stdout


def dc(*args, base_only=False, **kwargs):
    prefix = ["compose", "-p", "cynaris_w6", "--env-file", ENV, "-f", BASE]
    if not base_only:
        prefix += ["--env-file", PG, "-f", OVERLAY]
    return docker(*prefix, *args, **kwargs)


def extract():
    """Reconcile the authorized source, then replace identifiers with local codes."""
    baseline = W / "reports/evaluation/baseline_20261223T185825622877Z.jsonl"
    meta = json.loads(baseline.read_text("utf-8").splitlines()[0])
    need(
        hashlib.sha256(SOURCE.read_bytes()).hexdigest() == meta["sha256"][SOURCE.name],
        "Source differs from Day 1. No database changes made.",
    )
    with closing(sqlite3.connect(SOURCE.as_uri() + "?mode=ro", uri=True)) as db:
        values = db.execute(
            QUERY.replace("public.superstore", "order_items")
        ).fetchone()
        need(values == TARGET, f"Source KPI mismatch: {values}")
        output = io.StringIO()
        writer = csv.writer(output, lineterminator="\n")
        ids, buyers = {}, {}
        for rid, oid, cid, day, *rest in db.execute("""
            SELECT row_id, order_id, customer_id, order_date, region, segment,
            category, sub_category, product_name, sales, profit, quantity
            FROM order_items ORDER BY row_id
        """):
            writer.writerow(
                [
                    rid,
                    ids.setdefault(oid, len(ids) + 1),
                    buyers.setdefault(cid, len(buyers) + 1),
                    date.fromisoformat(day[:10]),
                    *rest,
                ]
            )
    return (LOAD + output.getvalue() + FINISH).encode("utf-8")


class Superset:
    """Use the loopback API and keep session credentials in memory."""

    def __init__(self, password):
        self.http = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
        self.headers = {"Content-Type": "application/json", "Referer": API + "/"}
        for _ in range(60):
            try:
                with self.http.open(API + "/health", timeout=3) as reply:
                    if reply.read().strip() == b"OK":
                        break
            except (OSError, URLError):
                pass
            time.sleep(2)
        else:
            raise RuntimeError("Superset health timeout")
        token = self.call(
            "security/login",
            {"username": "admin", "password": password, "provider": "db"},
        )["access_token"]
        self.headers["Authorization"] = "Bearer " + token
        self.headers["X-CSRFToken"] = self.call("security/csrf_token/")["result"]

    def call(self, endpoint, body=None):
        request = Request(
            API + "/api/v1/" + endpoint,
            data=json.dumps(body).encode() if body is not None else None,
            headers=self.headers,
        )
        try:
            with self.http.open(request, timeout=75) as response:
                return json.load(response)
        except HTTPError as exc:
            raise SystemExit(
                f"Superset API failed at {endpoint}: HTTP {exc.code}. "
                "Response withheld to protect credentials."
            ) from None

    def find(self, resource, predicate):
        records = self.call(resource + "/?q=(page_size:100)")
        need(records["count"] == len(records["result"]), "Review API pagination")
        found = [r["id"] for r in records["result"] if predicate(r)]
        need(len(found) < 2, "Ambiguous existing Superset resource")
        return found[0] if found else None


def register(client, secret):
    dbid = client.find("database", lambda x: x["database_name"] == NAME)
    if dbid is None:
        dbid = client.call(
            "database/",
            {
                "database_name": NAME,
                "expose_in_sqllab": True,
                "sqlalchemy_uri": f"postgresql+psycopg2://p74_reader:{secret}@analytics:5432/p74",
                "allow_dml": False,
                "allow_ctas": False,
                "allow_cvas": False,
            },
        )["id"]
    print("Database ID", dbid)
    result = client.call(
        "sqllab/execute/",
        {
            "database_id": dbid,
            "schema": "public",
            "sql": QUERY,
            "runAsync": False,
            "queryLimit": 10,
            "tab": "P74 verification",
            "client_id": secrets.token_hex(5),
        },
    )
    rows = result.get("data", [])
    need(len(rows) == 1, "SQL Lab returned no single result. Review query history.")
    metrics = {k.lower(): v for k, v in rows[0].items()}
    keys = ["line_count", "orders", "customers", "units", "revenue", "profit", "aov"]
    for k, expected in zip(keys, TARGET, strict=True):
        need(Decimal(str(metrics[k])) == Decimal(str(expected)), "Mismatch: " + k)
        print("[SQL LAB PASS]", k, metrics[k])

    def same_table(row):
        db = row.get("database") or {}
        return (
            row.get("table_name") == TABLE
            and row.get("schema") == "public"
            and (db.get("id") == dbid or db.get("database_name") == NAME)
        )

    dataset = client.find("dataset", same_table)
    if dataset is None:
        dataset = client.call(
            "dataset/",
            {
                "database": dbid,
                "schema": "public",
                "table_name": TABLE,
            },
        )["id"]
    columns = client.call(f"dataset/{dataset}")["result"]["columns"]
    need(
        {"order_date", "sales", "region", "category", "profit", "quantity"}
        <= {c["column_name"] for c in columns},
        "Dataset columns incomplete",
    )
    return {
        "database_id": dbid,
        "dataset_id": dataset,
        "metrics": metrics,
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "verified_at": datetime.now().astimezone().isoformat(),
    }


def main():
    need(BASE.is_file() and ENV.is_file(), "Missing Day 3 base setup")
    need(
        "superset.app:create_app()" in BASE.read_text("utf-8"),
        "Check repaired Compose file",
    )
    need(sys.version_info >= (3, 11), "Use Python 3.11 or newer")
    print("Checking source and live Superset login", flush=True)
    data = extract()
    password = read_keys(ENV)["P74_ADMIN"]
    Superset(password)
    if not PG.exists():
        volumes = docker("volume", "ls", "-q", capture=True).decode().splitlines()
        need(
            "cynaris_w6_analytics_data" not in volumes, "Restore original analytics.env"
        )
        keep(
            PG,
            f"P74_OWNER={secrets.token_hex(24)}\nP74_READER={secrets.token_hex(24)}\n",
        )
    reader = read_keys(PG)["P74_READER"]
    keep(OVERLAY, COMPOSE)
    keep(D / "driver/Dockerfile", DOCKERFILE)
    keep(W / "sql/day03_kpis.sql", QUERY + ";\n")
    dc("config", "--quiet")
    need(
        dc("ps", "-q", "superset", capture=True).strip(),
        "Expected running Week 6 Superset",
    )
    if not list(PRIVATE.glob("metadata_before_analytics_*.db")):
        print("Creating a private SQLite metadata backup")
        code = (
            "import sqlite3; a=sqlite3.connect('file:/app/superset_home/superset.db?"
            "mode=ro',uri=True); b=sqlite3.connect('/tmp/p74_metadata.db'); "
            "a.backup(b); b.close(); a.close()"
        )
        dc("exec", "-T", "superset", "python", "-c", code)
        copy = dc("exec", "-T", "superset", "cat", "/tmp/p74_metadata.db", capture=True)
        need(copy.startswith(b"SQLite format 3"), "Check metadata backup")
        backup = PRIVATE / f"metadata_before_analytics_{int(time.time())}.db"
        backup.write_bytes(copy)
        dc("exec", "-T", "superset", "rm", "/tmp/p74_metadata.db")
    print("Building driver layer before replacing the web service", flush=True)
    dc("build", "superset")
    dc("up", "-d", "--wait", "--wait-timeout", "120", "analytics")
    dc(
        "exec",
        "-T",
        "-e",
        "P74_READER",
        "analytics",
        "psql",
        "-X",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "p74_owner",
        "-d",
        "p74",
        data=data,
        extra={"P74_READER": reader},
    )
    print("Analytics transaction committed. Starting Superset.", flush=True)
    try:
        dc("up", "-d", "--no-deps", "--pull", "never", "superset")
        client = Superset(password)
    except (RuntimeError, SystemExit, subprocess.CalledProcessError, OSError, KeyError):
        print("Restoring the original web image")
        dc("up", "-d", "--no-deps", "--pull", "never", "superset", base_only=True)
        raise
    print("PASS: Superset login with driver image")
    evidence = register(client, reader)
    report = W / "reports/evaluation/day03_sql_lab.json"
    report.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    dc("ps")
    print("PASS: dataset", evidence["dataset_id"], "| Evidence:", report)


if __name__ == "__main__":
    main()
