#!/usr/bin/env python3
"""P74 Week 12 M4 — scoped security audit and remediated read-only SQL gateway.
Requires p74_w12_m2.py, verified M3 evidence, DuckDB and SQLGlot.
Builds a disposable read-only analytical snapshot; never alters earlier work.
The SQL gateway is a restrictive local prototype, not a multi-user sandbox.
"""
from __future__ import annotations

import argparse
import ast
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import threading
import time
import uuid

import p74_w12_m2 as m2
import p74_w12_m3 as m3

try:
    import sqlglot
    from sqlglot import exp
    from sqlglot.errors import ErrorLevel
except ImportError as exc:
    raise SystemExit("SQLGlot missing. Activate the project venv and check python -m pip show sqlglot.") from exc

MAX_SQL = 4096
MAX_NODES = 140
MAX_ROWS = 200
MAX_OUTPUT_BYTES = 128 * 1024
MAX_PARAMS = 12
TIMEOUT_SECONDS = 3.0
SAFE_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
SAFE_AST = {
    "Select", "From", "Table", "Identifier", "Column", "Alias",
    "Sum", "Count", "Distinct", "Avg", "Min", "Max", "Substring",
    "Where", "Group", "Order", "Ordered", "Limit", "Literal",
    "Placeholder", "EQ", "NEQ", "GT", "GTE", "LT", "LTE", "And",
    "Or", "Not", "Paren", "Div", "Add", "Sub", "Mul", "Neg",
    "Is", "Null", "Boolean", "Having", "Star",
}
ALLOWED_SELECT_ARGS = {"expressions", "from_", "where", "group", "order", "limit", "having", "distinct"}
PRIVATE_IDS = {"order_id", "customer_id"}
CONFIG = {"threads": "2", "memory_limit": "256MB", "enable_external_access": "false",
          "autoinstall_known_extensions": "false", "autoload_known_extensions": "false",
          "lock_configuration": "true", "temp_directory": ""}


class PolicyError(Exception):
    """Fixed public reason code; never includes SQL, literal data or engine errors."""


def reject(code):
    raise PolicyError(code)


def present_args(node):
    return {k for k, v in node.args.items() if v is not None and v is not False and v != []}


def valid_parameter(value):
    if value is None or type(value) is bool:
        return True
    if type(value) is str:
        return len(value) <= 128 and "\x00" not in value
    if type(value) is int:
        return abs(value) <= 10**12
    if type(value) is float:
        return math.isfinite(value) and abs(value) <= 10**12
    return False


def validate_sql(sql, params=()):
    """Parse then regenerate a narrowly allowed single SELECT. Fail closed.

    No CTEs, subqueries, joins, arbitrary functions, external reads, qualified
    identifiers, raw order/customer IDs, star projections or wildcard functions.
    Bound placeholders are preferred for dynamic filter values.
    """
    if not isinstance(sql, str) or not sql.strip() or len(sql) > MAX_SQL or "\x00" in sql:
        reject("SQL_SIZE_OR_TYPE")
    if not isinstance(params, tuple) or len(params) > MAX_PARAMS or not all(map(valid_parameter, params)):
        reject("PARAMETER_POLICY")
    try:
        parsed = sqlglot.parse(sql, read="duckdb", error_level=ErrorLevel.RAISE)
    except Exception:
        reject("PARSE_ERROR")
    if len(parsed) != 1 or not isinstance(parsed[0], exp.Select):
        reject("SINGLE_SELECT_ONLY")
    tree = parsed[0]
    nodes = list(tree.walk())
    if len(nodes) > MAX_NODES:
        reject("AST_COMPLEXITY")
    if any(n.comments for n in nodes):
        reject("COMMENTS_NOT_ALLOWED")
    if any(type(n).__name__ not in SAFE_AST for n in nodes):
        reject("AST_NODE_NOT_ALLOWED")
    if present_args(tree) - ALLOWED_SELECT_ARGS:
        reject("SELECT_CLAUSE_NOT_ALLOWED")
    tables = list(tree.find_all(exp.Table))
    if (len(tables) != 1 or tables[0].name.lower() != "order_items"
            or present_args(tables[0]) != {"this"} or not isinstance(tables[0].this, exp.Identifier)):
        reject("TABLE_NOT_ALLOWED")
    frm = tree.args.get("from_")
    if not isinstance(frm, exp.From) or frm.this is not tables[0] or present_args(frm) != {"this"}:
        reject("FROM_NOT_ALLOWED")
    if not tree.expressions or len(tree.expressions) > 16:
        reject("PROJECTION_LIMIT")
    aliases = set()
    for alias in tree.find_all(exp.Alias):
        name = alias.alias.lower()
        if not SAFE_IDENT.fullmatch(name) or name in m2.FIELDS or name in aliases:
            reject("ALIAS_NOT_ALLOWED")
        if alias.parent is not tree:
            reject("ALIAS_NOT_ALLOWED")
        aliases.add(name)
    for node in nodes:
        if isinstance(node, exp.Identifier):
            if not SAFE_IDENT.fullmatch(node.name):
                reject("IDENTIFIER_NOT_ALLOWED")
        elif isinstance(node, exp.Column):
            name = node.name.lower()
            if present_args(node) != {"this"} or not isinstance(node.this, exp.Identifier):
                reject("COLUMN_QUALIFIER_NOT_ALLOWED")
            if name not in m2.FIELDS:
                if name not in aliases or node.find_ancestor(exp.Order) is None:
                    reject("COLUMN_NOT_ALLOWED")
            if name in PRIVATE_IDS:
                if not (isinstance(node.parent, exp.Distinct) and
                        isinstance(node.parent.parent, exp.Count) and
                        len(node.parent.expressions) == 1):
                    reject("RAW_IDENTIFIER_NOT_ALLOWED")
        elif isinstance(node, exp.Star):
            if not isinstance(node.parent, exp.Count) or present_args(node):
                reject("STAR_NOT_ALLOWED")
        elif isinstance(node, exp.Distinct):
            # SELECT DISTINCT on non-identifier business columns, or COUNT(DISTINCT col).
            if not isinstance(node.parent, (exp.Select, exp.Count)):
                reject("DISTINCT_NOT_ALLOWED")
            if isinstance(node.parent, exp.Count) and (len(node.expressions) != 1 or
                                                       not isinstance(node.expressions[0], exp.Column)):
                reject("DISTINCT_NOT_ALLOWED")
        elif isinstance(node, exp.Literal):
            if node.is_string:
                if not valid_parameter(node.this):
                    reject("LITERAL_LIMIT")
            else:
                try:
                    if not valid_parameter(float(node.this)):
                        reject("LITERAL_LIMIT")
                except (ValueError, OverflowError):
                    reject("LITERAL_LIMIT")
        elif isinstance(node, exp.Placeholder):
            if present_args(node):
                reject("POSITIONAL_PARAMETERS_ONLY")
        elif isinstance(node, exp.Substring):
            # Restrict to conventional bounded substring operations.
            for key in ("start", "length"):
                item = node.args.get(key)
                if not isinstance(item, exp.Literal) or not item.is_int or not 1 <= int(item.this) <= 128:
                    reject("SUBSTRING_LIMIT")
            if not isinstance(node.this, exp.Column):
                reject("SUBSTRING_NOT_ALLOWED")
    if sum(isinstance(n, exp.Placeholder) for n in nodes) != len(params):
        reject("PARAMETER_COUNT")
    limit = tree.args.get("limit")
    if limit is not None:
        value = limit.expression
        if not isinstance(value, exp.Literal) or not value.is_int or not 1 <= int(value.this) <= MAX_ROWS:
            reject("ROW_LIMIT")
    else:
        # Fetch at most 201 rows so overflow can be rejected instead of silently truncated.
        tree = tree.limit(MAX_ROWS + 1)
    try:
        canonical = tree.sql(dialect="duckdb", comments=False, unsupported_level=ErrorLevel.RAISE)
    except Exception:
        reject("RENDER_ERROR")
    return canonical


class AuditLog:
    """Bounded, redacted run-local events; no raw SQL, parameters or exception text."""
    def __init__(self, capacity=1000):
        self.capacity = capacity
        self.events = []
        self.lock = threading.RLock()

    def add(self, decision, reason, elapsed_ms, rows=None):
        with self.lock:
            if len(self.events) >= self.capacity:
                reject("AUDIT_CAPACITY")
            self.events.append({"event_id": uuid.uuid4().hex, "utc": datetime.now(timezone.utc).isoformat(),
                                "decision": decision, "reason": reason,
                                "elapsed_ms": round(elapsed_ms, 4), "result_rows": rows})


class SecureQueryService:
    """Local single-analyst gateway. No raw SQL is executed without validation.

    Read-only DuckDB and locked configuration provide defense in depth.
    Timeout uses best-effort interrupt, not a hard OS process deadline.
    """
    def __init__(self, conn, source_guard=None, audit=None, timeout=TIMEOUT_SECONDS):
        self.conn = conn
        self.guard = source_guard or (lambda: None)
        self.audit = audit if audit is not None else AuditLog()
        self.timeout = timeout
        self.lock = threading.RLock()

    def execute(self, sql, params=()):
        with self.lock:
            start = time.perf_counter_ns()
            timer = None
            fired = threading.Event()
            def interrupt():
                fired.set()
                try:
                    self.conn.interrupt()
                except Exception:
                    pass
            try:
                canonical = validate_sql(sql, params)
                try:
                    self.guard()
                except Exception:
                    reject("STALE_SOURCE")
                timer = threading.Timer(self.timeout, interrupt)
                timer.daemon = True
                timer.start()
                try:
                    rows = self.conn.execute(canonical, params).fetchmany(MAX_ROWS + 1)
                except Exception:
                    reject("TIMEOUT" if fired.is_set() else "ENGINE_REJECTED")
                finally:
                    timer.cancel()
                    timer.join()
                    timer = None
                if fired.is_set():
                    reject("TIMEOUT")
                try:
                    self.guard()
                except Exception:
                    reject("STALE_SOURCE")
                if len(rows) > MAX_ROWS:
                    reject("RESULT_ROW_LIMIT")
                try:
                    size = len(json.dumps(rows, ensure_ascii=False, allow_nan=False,
                                          separators=(",", ":")).encode("utf-8"))
                except (TypeError, ValueError):
                    reject("RESULT_TYPE")
                if size > MAX_OUTPUT_BYTES:
                    reject("RESULT_BYTE_LIMIT")
                elapsed = (time.perf_counter_ns() - start) / 1e6
                self.audit.add("allow", "VALIDATED_SELECT", elapsed, len(rows))
                return tuple(tuple(r) for r in rows)
            except PolicyError as exc:
                elapsed = (time.perf_counter_ns() - start) / 1e6
                self.audit.add("deny", str(exc), elapsed)
                raise
            finally:
                if timer is not None:
                    timer.cancel()
                    timer.join()


@contextmanager
def readonly_snapshot(source, projection):
    """Create ephemeral DB under a private temp directory; reopen read-only."""
    duckdb = m2.require_duckdb()
    with tempfile.TemporaryDirectory(prefix="p74_m4_") as tmp:
        dbpath = Path(tmp) / "analytics.duckdb"
        with closing(duckdb.connect(str(dbpath), config={"threads": "1", "memory_limit": "256MB",
                    "enable_external_access": "false", "autoinstall_known_extensions": "false",
                    "autoload_known_extensions": "false"})) as builder:
            builder.execute("BEGIN TRANSACTION")
            builder.execute("CREATE TABLE order_items (" + ", ".join(
                f"{m2.quote(k)} {v}" for k, v in m2.FIELDS.items()) + ")")
            cursor = source.execute(projection)
            marks = ",".join("?" for _ in m2.FIELDS)
            while batch := cursor.fetchmany(1000):
                builder.executemany(f"INSERT INTO order_items VALUES ({marks})", batch)
            builder.execute("COMMIT")
        # Actual read-only file connection, not just application-level validation.
        with closing(duckdb.connect(str(dbpath), read_only=True, config=CONFIG)) as conn:
            settings = conn.execute("""SELECT current_setting('access_mode'),
                current_setting('enable_external_access'), current_setting('lock_configuration'),
                current_setting('autoinstall_known_extensions'), current_setting('autoload_known_extensions'),
                current_setting('temp_directory'), current_setting('threads'), current_setting('memory_limit')""").fetchone()
            must(settings[:6] == ("read_only", False, True, False, False, ""),
                 "enforced read-only/external-access/configuration settings")
            yield conn, dict(zip(("access_mode", "enable_external_access", "lock_configuration",
                                  "autoinstall_known_extensions", "autoload_known_extensions",
                                  "temp_directory", "threads", "memory_limit"), settings)), Path(tmp)


def must(condition, name):
    if not condition:
        raise RuntimeError("Test failed: " + name)


def record(tests, name, category):
    tests.append({"test": name, "category": category, "status": "PASS"})


# Harmless local regression strings; rejected before database execution.
DENY_CASES = [
    ("non_select_delete", "DELETE FROM order_items", ()),
    ("non_select_update", "UPDATE order_items SET sales=0", ()),
    ("non_select_create", "CREATE TABLE fixture_probe (id INT)", ()),
    ("multiple_statements", "SELECT COUNT(*) FROM order_items; SELECT 1", ()),
    ("cross_table", "SELECT COUNT(*) FROM other_table", ()),
    ("schema_qualified", "SELECT COUNT(*) FROM main.order_items", ()),
    ("wildcard_projection", "SELECT * FROM order_items", ()),
    ("raw_order_id", "SELECT order_id FROM order_items", ()),
    ("raw_customer_id", "SELECT customer_id FROM order_items", ()),
    ("identifier_filter", "SELECT COUNT(*) FROM order_items WHERE customer_id='sample'", ()),
    ("join", "SELECT COUNT(*) FROM order_items JOIN order_items AS b ON 1=1", ()),
    ("cte", "WITH t AS (SELECT COUNT(*) FROM order_items) SELECT * FROM t", ()),
    ("subquery", "SELECT COUNT(*) FROM (SELECT region FROM order_items) AS t", ()),
    ("set_operation", "SELECT region FROM order_items UNION SELECT region FROM order_items", ()),
    ("external_table_function", "SELECT * FROM read_csv_auto('fixture.csv')", ()),
    ("unapproved_function", "SELECT LENGTH(region) FROM order_items", ()),
    ("configuration_command", "SET threads=1", ()),
    ("attach_command", "ATTACH 'fixture.duckdb' AS fixture", ()),
    ("copy_command", "COPY order_items TO 'fixture.csv'", ()),
    ("pragma_command", "PRAGMA database_list", ()),
    ("overlarge_limit", "SELECT region FROM order_items LIMIT 9999", ()),
    ("nonliteral_limit", "SELECT region FROM order_items LIMIT ?", (1,)),
    ("offset", "SELECT region FROM order_items LIMIT 10 OFFSET 1", ()),
    ("wrong_parameter_count", "SELECT region FROM order_items WHERE region=?", ()),
    ("oversize_parameter", "SELECT region FROM order_items WHERE region=?", ("x" * 129,)),
    ("invalid_parameter_type", "SELECT region FROM order_items WHERE region=?", (["x"],)),
    ("comment", "SELECT COUNT(*) FROM order_items /* fixture */", ()),
    ("malformed", "SELECT FROM", ()),
    ("oversize_sql", "SELECT " + "x" * MAX_SQL, ()),
    ("complexity", "SELECT COUNT(*) FROM order_items WHERE " + " OR ".join(["sales=1"] * 60), ()),
]


def policy_tests(service, source, projection, sample_region, tmp):
    tests = []
    # Reference workload: existing SQL remains fixed; M4 accepts single SELECTs directly.
    for name, text in m2.WORKLOAD.items():
        expected = source.execute(m2.sql_for(projection, text)).fetchall()
        actual = service.execute(text.replace("FROM orders", "FROM order_items"))
        must(m2.same_results(expected, actual), name + " M4/SQLite parity")
        record(tests, name + " safe-query parity", "positive")
    query = "SELECT region, SUM(sales) FROM order_items WHERE region=? GROUP BY region"
    expected = source.execute(m2.sql_for(projection,
        "SELECT region, SUM(sales) FROM orders WHERE region=? GROUP BY region"),
        (sample_region,)).fetchall()
    must(m2.same_results(expected, service.execute(query, (sample_region,))), "bound filter parity")
    record(tests, "parameterized region filter", "positive")
    harmless = "fixture' OR 'x'='x"
    must(service.execute(query, (harmless,)) == (), "bound injection-like text treated literally")
    record(tests, "injection-like value treated as data", "positive")
    must(len(service.execute("SELECT region FROM order_items LIMIT 2")) == 2, "explicit row limit")
    record(tests, "bounded explicit limit", "positive")
    for name, sql, params in DENY_CASES:
        try:
            service.execute(sql, params)
        except PolicyError as exc:
            must(str(exc) not in {"ENGINE_REJECTED", "TIMEOUT", "RESULT_ROW_LIMIT", "STALE_SOURCE"},
                 name + " rejected by policy before execution")
            record(tests, name, "policy_denial")
        else:
            raise RuntimeError("Denied case was allowed: " + name)
    # Result cap uses actual data when possible; fixture fallback is tested separately.
    n = source.execute(f"SELECT COUNT(*) FROM ({projection}) AS orders").fetchone()[0]
    if n > MAX_ROWS:
        try:
            service.execute("SELECT region FROM order_items")
        except PolicyError as exc:
            must(str(exc) == "RESULT_ROW_LIMIT", "overlarge result denied")
        else:
            raise RuntimeError("Result row limit not enforced.")
        record(tests, "actual oversized result blocked", "resource")
    # Defense-in-depth tests use runtime read-only connection and harmless temp fixture.
    fixture = tmp / "fixture.csv"
    fixture.write_text("sample\n1\n", encoding="utf-8")
    direct_cases = [
        ("engine_read_only", "CREATE TABLE fixture_probe (id INT)", ()),
        ("engine_external_read", "SELECT * FROM read_csv_auto(?)", (str(fixture),)),
        ("engine_locked_configuration", "SET enable_external_access=true", ()),
    ]
    for name, sql, params in direct_cases:
        try:
            service.conn.execute(sql, params).fetchall()
        except Exception:
            record(tests, name, "engine_control")
        else:
            raise RuntimeError("Engine control did not reject: " + name)
    must(service.conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0] == n,
         "snapshot rows unchanged after negative tests")
    record(tests, "snapshot row count unchanged", "engine_control")
    # Deterministic timeout test using an interruptible mock; no expensive attack queries.
    class SlowFixture:
        def __init__(self):
            self.interrupted = threading.Event()
        def execute(self, *_):
            if not self.interrupted.wait(1):
                raise RuntimeError("fixture timeout failed")
            raise RuntimeError("fixture interrupted")
        def interrupt(self):
            self.interrupted.set()
    slow = SlowFixture()
    try:
        SecureQueryService(slow, timeout=.02, audit=service.audit).execute("SELECT COUNT(*) FROM order_items")
    except PolicyError as exc:
        must(str(exc) == "TIMEOUT" and slow.interrupted.is_set(), "interrupt timer triggered")
    else:
        raise RuntimeError("Timeout test failed.")
    record(tests, "timeout interrupt (simulated engine)", "resource")
    class BigFixture:
        def execute(self, *_):
            return self
        def fetchmany(self, _):
            return [("x" * (MAX_OUTPUT_BYTES + 1),)]
        def interrupt(self):
            pass
    try:
        SecureQueryService(BigFixture(), audit=service.audit).execute("SELECT region FROM order_items")
    except PolicyError as exc:
        must(str(exc) == "RESULT_BYTE_LIMIT", "output byte cap")
    else:
        raise RuntimeError("Output byte limit test failed.")
    record(tests, "serialized result byte cap (simulated result)", "resource")
    def stale():
        raise RuntimeError("fixture changed")
    try:
        SecureQueryService(service.conn, source_guard=stale, audit=service.audit).execute("SELECT COUNT(*) FROM order_items")
    except PolicyError as exc:
        must(str(exc) == "STALE_SOURCE", "stale guard blocked query")
    else:
        raise RuntimeError("Stale source accepted.")
    record(tests, "stale source guard", "resource")
    audit_text = json.dumps(service.audit.events)
    must(harmless not in audit_text and "SELECT " not in audit_text and "fixture.csv" not in audit_text
         and all(set(e) == {"event_id", "utc", "decision", "reason", "elapsed_ms", "result_rows"}
                 for e in service.audit.events), "redacted audit event schema")
    record(tests, "redacted security logs", "audit")
    return tests


SECRET_KEY = re.compile(r"(?i)(?:^|_)(?:api_key|secret|secret_key|password|passwd|token|access_token|private_key)(?:$|_)")
TEXT_SECRET = re.compile(r"(?i)^\s*['\"]?([a-z_][a-z0-9_]*)['\"]?\s*[:=]\s*['\"]?([^\s#,'\"]{6,})")
SKIP_NAMES = {".git", ".venv", "venv", "node_modules", "mlruns", "mlartifacts", "reports", "exports", "screenshots"}


def suspicious(value):
    return isinstance(value, str) and len(value.strip()) >= 6 and not re.search(
        r"(?i)(placeholder|example|changeme|dummy|fixture|your[_-]|\$\{|<[^>]+>|^\*+$)", value)


def scan_python(path):
    findings = []
    try:
        tree = ast.parse(path.read_bytes(), filename=path.name)
    except (OSError, ValueError, SyntaxError, UnicodeError):
        return [], "unparsed"
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            targets = n.targets
            value = n.value
        elif isinstance(n, ast.AnnAssign):
            targets, value = [n.target], n.value
        else:
            targets, value = [], None
        if isinstance(value, ast.Constant) and suspicious(value.value):
            for t in targets:
                name = t.id if isinstance(t, ast.Name) else t.attr if isinstance(t, ast.Attribute) else ""
                if SECRET_KEY.search(name):
                    findings.append((n.lineno, "potential_embedded_secret"))
        if isinstance(n, ast.Dict):
            for k, value in zip(n.keys, n.values):
                if (isinstance(k, ast.Constant) and isinstance(k.value, str) and SECRET_KEY.search(k.value)
                    and isinstance(value, ast.Constant) and suspicious(value.value)):
                    findings.append((n.lineno, "potential_embedded_secret"))
        if isinstance(n, ast.Call):
            for kw in n.keywords:
                if (kw.arg and SECRET_KEY.search(kw.arg) and isinstance(kw.value, ast.Constant)
                    and suspicious(kw.value.value)):
                    findings.append((kw.value.lineno, "potential_embedded_secret"))
    return sorted(set(findings)), "scanned"


def audit_config(root):
    """Heuristic scan of tracked, bounded project files; never export values."""
    files = m2.git(root, "-c", "core.quotepath=false", "ls-files", "-z").split("\x00")
    findings = []
    counts = {"tracked_candidates": 0, "scanned": 0, "skipped": 0, "unparsed": 0}
    for rel in files:
        if not rel:
            continue
        p = Path(rel)
        top = p.parts[0].lower()
        # Include tracked Weeks 1–10, docs/shared, and root config; defer Week 11.
        if top.startswith("week-11") or top.startswith("week-12") or any(x in SKIP_NAMES for x in p.parts):
            continue
        if not (re.match(r"week-0[1-9](?:-|$)|week-10(?:-|$)", top)
                or top in {"shared", "docs"} or len(p.parts) == 1):
            continue
        suffix = p.suffix.lower()
        name = p.name.lower()
        if not (suffix in {".py", ".toml", ".yaml", ".yml", ".ini", ".cfg", ".json", ".pem", ".key"}
                or name == ".env" or name.startswith(".env.")):
            continue
        counts["tracked_candidates"] += 1
        if name == ".env" or (name.startswith(".env.") and not name.endswith((".example", ".sample", ".template"))) or suffix in {".pem", ".key"}:
            findings.append({"path": rel, "line": None, "kind": "tracked_sensitive_config_filename", "status": "review_required"})
            counts["skipped"] += 1
            continue
        target = root / p
        if not m2.inside(root, target) or target.is_symlink() or not target.is_file() or target.stat().st_size > 512_000:
            counts["skipped"] += 1
            continue
        if suffix == ".py":
            rows, state = scan_python(target)
            counts[state] += 1
        else:
            try:
                rows = [(i, "potential_config_secret") for i, line in enumerate(
                    target.read_text(encoding="utf-8").splitlines(), 1)
                        if (hit := TEXT_SECRET.search(line)) and SECRET_KEY.search(hit.group(1)) and suspicious(hit.group(2))]
                counts["scanned"] += 1
            except (OSError, UnicodeError):
                counts["unparsed"] += 1
                continue
        findings.extend({"path": rel, "line": line, "kind": kind, "status": "review_required"}
                        for line, kind in rows)
    return {"counts": counts, "findings": findings,
            "scope": "Tracked, bounded source/config in Weeks 1–10, shared, docs and root. Heuristic only; history, dependencies and untracked files excluded."}


def load_m3(root, folder):
    folder = folder.resolve()
    must(m2.inside(root / "week-12" / "capstone_review", folder), "M3 directory inside Week 12")
    required = ("cache_evidence.json", "cache_tests.json", "cache_benchmark_samples.csv",
                "cache_benchmark_summary.csv", "query_caching.md", "TRACKER.md")
    must(all((folder / f).is_file() and (folder / f).stat().st_size for f in required), "M3 six-file bundle")
    path = folder / required[0]
    digest = m2.sha256(path)
    e = json.loads(path.read_text(encoding="utf-8"))
    must(e["all_result_parity"] is True and e["source_bytes_unchanged"] is True
         and len(e["tests"]) == 14 and e["query_case_count"] == 10
         and m2.matches(e["kpis"], m2.EXPECTED), "M3 integrity and correctness")
    count = e["query_case_count"] * e["rounds"]
    c = e["measured_counters"]
    must(e["sample_count"] == count * 3 and c["warm_hit"]["hits"] == count
         and c["cold_miss"]["misses"] == count and c["uncached"]["bypasses"] == count,
         "M3 expected benchmark counters")
    tests = json.loads((folder / "cache_tests.json").read_text(encoding="utf-8"))
    must(len(tests) == 14 and all(r["status"] == "PASS" for r in tests)
         and [r["test"] for r in tests] == e["tests"], "M3 test report parity")
    with (folder / "cache_benchmark_samples.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    must(len(rows) == e["sample_count"] and all(r["parity"] == "PASS" for r in rows),
         "M3 sample evidence")
    must(e["head"] == m2.git(root, "rev-parse", "HEAD") and
         e["branch"] == m2.git(root, "rev-parse", "--abbrev-ref", "HEAD"), "M3 branch and HEAD")
    must(m2.sha256(path) == digest, "M3 evidence stable")
    return e, path, digest


def render_tracker():
    lines = ["# Week 12 master tracker", "", "Week 11: deferred; preserved.", "",
             "| ID | Milestone | Status |", "|---|---|---|"]
    for key, title in m2.TRACKER:
        status = ("Execution evidence verified" if key in {"M0", "M1", "M2", "M3"} else
                  "Security controls and tests generated; user verification pending" if key == "M4" else "Pending")
        lines.append(f"| {key} | {title} | {status} |")
    return "\n".join(lines) + "\n"


def report(e):
    lines = ["# P74 Week 12 M4 — Security audit and remediation", "",
             f"- Source: `{e['source']}` | source bytes unchanged: {e['source_bytes_unchanged']}",
             f"- DuckDB: {e['duckdb_version']} | SQLGlot: {e['sqlglot_version']}",
             f"- Security tests: {len(e['tests'])} passing.",
             "- Target: local single-analyst SQL service, not deployment or multi-tenant certification.",
             "", "## Controls implemented", "",
             "| Risk | Remediation |", "|---|---|",
             "| Destructive SQL, multiple statements, arbitrary functions | Strict AST allowlist + regenerated single SELECT |",
             "| External file/network access | DuckDB external access and extension auto-loading disabled; configuration locked |",
             "| Source mutation | Disposable DuckDB file reopened read-only; source SHA-256 verified |",
             "| SQL injection through filters | Positional bound parameters; typed and bounded input |",
             "| Raw order/customer identifiers | Direct identifier projection/filter denied; count-distinct only |",
             "| Large results and heavy SQL | SQL/AST/output size limits; capped result rows; memory and thread settings; interrupt timer |",
             "| Sensitive logs | Fixed decision codes and metadata, no SQL, argument values or engine error text |",
             "| Stale data | M3 source guard before and after queries |",
             "", "## Regression evidence", ""]
    lines.extend("- PASS: " + test["test"] for test in e["tests"])
    lines.extend(["", "## Configuration scan (heuristic)", "",
                  f"- Files scanned: {e['scan']['counts']['scanned']}; unparsed: {e['scan']['counts']['unparsed']}",
                  f"- Potential sensitive configuration findings: {len(e['scan']['findings'])}. Review required; not confirmed credential exposure.",
                  "- Values are never exported. Historical/untracked files, dependencies and deployed services were not audited.",
                  "", "## Residual risks and required integration work", "",
                  "- No network-facing authentication, RBAC, row-level authorization or multi-user isolation has been implemented here.",
                  "- Aggregate access does not guarantee anonymity; this is a local analyst policy.",
                  "- Generated SQL must always enter through SecureQueryService; older app paths are not automatically remediated.",
                  "- The cache from M3 remains for registered queries; integrate validation before any generated-SQL execution or caching.",
                  "- DuckDB settings and best-effort interrupt are not an OS sandbox or hard CPU/memory deadline.",
                  "- SQLGlot grammar is deliberately restrictive; unsupported requests must fail closed or use registered queries.",
                  "- Review any redacted configuration findings before staging, rotate confirmed exposed credentials, and avoid committing secret files.",
                  "- Production threat modeling, external dependencies/CVE review, deployment and authorization tests remain out of scope.",
                  "", "## Reference", "",
                  "DuckDB security documentation: https://duckdb.org/docs/current/operations_manual/securing_duckdb/overview",
                  "", "## Next step", "",
                  "M5 documentation and demo preparation; M6 integration and M7 end-to-end verification.", ""])
    return "\n".join(lines)


def write_bundle(root, evidence, events):
    base = root / "week-12" / "capstone_review"
    must(m2.inside(root, base) and not base.is_symlink() and not base.parent.is_symlink(), "safe output")
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="m4_", dir=base))
    (out / "security_evidence.json").write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (out / "security_tests.json").write_text(json.dumps(evidence["tests"], indent=2) + "\n", encoding="utf-8")
    (out / "security_audit.jsonl").write_text("".join(json.dumps(e, allow_nan=False) + "\n" for e in events), encoding="utf-8")
    (out / "config_scan.json").write_text(json.dumps(evidence["scan"], indent=2) + "\n", encoding="utf-8")
    (out / "security_review.md").write_text(report(evidence), encoding="utf-8")
    (out / "TRACKER.md").write_text(render_tracker(), encoding="utf-8")
    must(len([p for p in out.iterdir() if p.is_file() and p.stat().st_size]) == 6, "six nonempty artifacts")
    must(len((out / "security_audit.jsonl").read_text(encoding="utf-8").splitlines()) == len(events),
         "audit event count persisted")
    must(all(t["status"] == "PASS" for t in json.loads((out / "security_tests.json").read_text(encoding="utf-8"))),
         "persisted test status")
    return out


def self_test():
    import sqlite3
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        path = root / "fixture.db"
        with closing(sqlite3.connect(path)) as src:
            src.execute("CREATE TABLE order_items (order_id TEXT, customer_id TEXT, order_date TEXT, region TEXT, category TEXT, sub_category TEXT, sales REAL, profit REAL, quantity INTEGER)")
            src.executemany("INSERT INTO order_items VALUES (?,?,?,?,?,?,?,?,?)", [
                (f"O{i}", f"C{i}", "2024-01-01", "East" if i%2 else "West", "Tech", "Phones",
                 100., -10. if i%2 else 20., 1) for i in range(250)])
            src.commit()
        before = m2.sha256(path)
        guard = m3.SourceGuard(path, before)
        with closing(m2.open_sqlite(path)) as src:
            projection, _ = m2.projection(src)
            with readonly_snapshot(src, projection) as (db, settings, directory):
                service = SecureQueryService(db, guard.check)
                tests = policy_tests(service, src, projection, "East", directory)
        guard.verify_hash()
        # Verify the scanner reports location, never the fake credential value.
        fake = root / "fixture.py"
        fake.write_text("api_key = 'abcDEF123456'\n", encoding="utf-8")
        rows, status = scan_python(fake)
        must(status == "scanned" and rows == [(1, "potential_embedded_secret")] and "abcDEF123456" not in str(rows),
             "credential scanner redaction")
        record(tests, "configuration scanner redaction (synthetic)", "audit")
        scan = {"counts": {"scanned": 1, "unparsed": 0}, "findings": [], "scope": "fixture"}
        evidence = {"source": "fixture.db", "source_bytes_unchanged": True, "duckdb_version": m2.require_duckdb().__version__,
                    "sqlglot_version": sqlglot.__version__, "tests": tests, "scan": scan}
        write_bundle(root, evidence, service.audit.events)
    print(f"SELF-TEST PASS: {len(tests)} security checks; actual read-only DuckDB controls, policy denials, source preservation and six artifacts.")


def run(args):
    root = args.repo.resolve()
    must(Path(m2.git(root, "rev-parse", "--show-toplevel")).resolve() == root, "repository root")
    prior, prior_path, prior_hash = load_m3(root, args.m3)
    duckdb = m2.require_duckdb()
    must(duckdb.__version__ == prior["duckdb_version"], "DuckDB version matches M3")
    path = m2.safe_repo_path(root, prior["source"])
    guard = m3.SourceGuard(path, prior["source_sha256"])
    print(f"P74 WEEK 12 | M4 SECURITY AUDIT | DuckDB {duckdb.__version__} | SQLGlot {sqlglot.__version__}", flush=True)
    print("M3 EVIDENCE GATE PASS", flush=True)
    with closing(m2.open_sqlite(path)) as src:
        projection, _ = m2.projection(src)
        m2.check_values(src, projection)
        kpis = m2.get_kpis(src, projection)
        must(m2.matches(kpis, m2.EXPECTED), "KPI baseline")
        print("KPI BASELINE PASS | building disposable read-only snapshot", flush=True)
        start = time.perf_counter_ns()
        with readonly_snapshot(src, projection) as (db, settings, tmp):
            build_ms = (time.perf_counter_ns() - start) / 1e6
            guard.verify_hash()
            print("ENGINE HARDENING PASS:", json.dumps(settings), flush=True)
            region = db.execute("SELECT region FROM order_items ORDER BY region LIMIT 1").fetchone()[0]
            service = SecureQueryService(db, guard.check)
            tests = policy_tests(service, src, projection, region, tmp)
            for t in tests:
                print("PASS:", t["test"], flush=True)
    guard.verify_hash()
    must(m2.sha256(prior_path) == prior_hash, "M3 evidence unchanged")
    scan = audit_config(root)
    e = {"generated_utc": datetime.now(timezone.utc).isoformat(), "head": prior["head"], "branch": prior["branch"],
         "m3_evidence": prior_path.relative_to(root).as_posix(), "m3_evidence_sha256": prior_hash,
         "source": prior["source"], "source_sha256": guard.version, "source_bytes_unchanged": True,
         "duckdb_version": duckdb.__version__, "sqlglot_version": sqlglot.__version__,
         "engine_settings": settings, "snapshot_build_ms": build_ms, "kpis": kpis,
         "tests": tests, "all_security_tests_pass": True, "scan": scan,
         "audit_count": len(service.audit.events), "audit_allow": sum(x["decision"] == "allow" for x in service.audit.events),
         "audit_deny": sum(x["decision"] == "deny" for x in service.audit.events),
         "limits": {"max_sql_chars": MAX_SQL, "max_ast_nodes": MAX_NODES, "max_output_rows": MAX_ROWS,
                    "max_output_bytes": MAX_OUTPUT_BYTES, "interrupt_seconds": TIMEOUT_SECONDS},
         "residual_risks": ["Local single-user only; authorization and OS isolation not implemented.",
                            "Earlier application routes not automatically changed; integrate gateway at M6.",
                            "Timeout tested with simulated engine; runtime interrupt is best effort.",
                            "Heuristic tracked-file secret scan only, review findings manually."]}
    out = write_bundle(root, e, service.audit.events)
    print(f"SECURITY TESTS PASS: {len(tests)}")
    print(f"AUDIT EVENTS: {e['audit_count']} | allow={e['audit_allow']} | deny={e['audit_deny']}")
    print(f"CONFIG SCAN: {scan['counts']} | potential findings={len(scan['findings'])} (review required)")
    print("SOURCE SHA-256 UNCHANGED")
    print(f"Evidence directory: {out}")
    print("ARTIFACTS VERIFIED: 6 non-empty files")
    print("M4: SECURITY CONTROLS AND TESTS GENERATED — USER VERIFICATION PENDING")
    print("No staging, commit, push, source writes or changes to previous evidence.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd().parent)
    parser.add_argument("--m3", type=Path, default=Path("capstone_review/m3_by81gsju"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        self_test() if args.self_test else run(args)
        return 0
    except PolicyError as exc:
        print(f"FAILED [policy]: {exc}")
        return 1
    except Exception as exc:
        # Expected operational problems have fixed, non-sensitive diagnostic strings.
        print(f"FAILED [{type(exc).__name__}]: {exc if isinstance(exc, (RuntimeError, FileNotFoundError)) else 'see input and prerequisite checks'}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
