#!/usr/bin/env python3
"""P74 Week 12 M2 -- read-only SQLite-to-DuckDB analytical optimization.
Run from week-12 with --repo .. --m1 capstone_review/m1_fjvaw3a_.
No package installation, network calls, Git changes, source DB writes,
query caching, or changes to previous milestones. DuckDB 2.0.1 tested.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import re
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

EXPECTED = {
    "rows": 9994, "revenue": 2297200.8603, "profit": 286397.0217,
    "orders": 5009, "customers": 793, "quantity": 37873,
}
FIELDS = {
    "order_id": "VARCHAR", "customer_id": "VARCHAR",
    "order_date": "VARCHAR", "region": "VARCHAR", "category": "VARCHAR",
    "sub_category": "VARCHAR", "sales": "DOUBLE", "profit": "DOUBLE",
    "quantity": "BIGINT",
}
ALIASES = {"sub_category": {"subcategory", "sub_category"},
           "sales": {"sales", "revenue"}}
WORKLOAD = {
    "Q01_global_kpis": """SELECT COUNT(*), SUM(sales), SUM(profit),
        COUNT(DISTINCT order_id), COUNT(DISTINCT customer_id), SUM(quantity)
        FROM orders""",
    "Q02_region_sales": """SELECT region, SUM(sales), SUM(profit), COUNT(DISTINCT order_id)
        FROM orders GROUP BY region ORDER BY region""",
    "Q03_category_profit": """SELECT category, SUM(sales), SUM(profit), SUM(quantity)
        FROM orders GROUP BY category ORDER BY category""",
    "Q04_subcategory_sales": """SELECT category, sub_category, SUM(sales), SUM(profit)
        FROM orders GROUP BY category, sub_category ORDER BY category, sub_category""",
    "Q05_region_category": """SELECT region, category, SUM(sales), SUM(profit), SUM(quantity)
        FROM orders GROUP BY region, category ORDER BY region, category""",
    "Q06_monthly_sales": """SELECT SUBSTR(order_date, 1, 7) AS month_key,
        SUM(sales), SUM(profit), COUNT(DISTINCT order_id)
        FROM orders GROUP BY SUBSTR(order_date, 1, 7)
        ORDER BY month_key""",
    "Q07_loss_analysis": """SELECT region, COUNT(*), SUM(profit), SUM(sales)
        FROM orders WHERE profit < 0 GROUP BY region ORDER BY region""",
    "Q08_order_value": """SELECT region, SUM(sales) / COUNT(DISTINCT order_id) AS aov,
        COUNT(DISTINCT customer_id) FROM orders GROUP BY region ORDER BY region""",
}
TRACKER = [
    ("M0", "Repository and dependency audit"),
    ("M1", "Production architecture review"),
    ("M2", "DuckDB performance optimization"),
    ("M3", "Query caching and performance benchmark"),
    ("M4", "Security audit and remediation"),
    ("M5", "Documentation and demo preparation"),
    ("M6", "Full platform integration"),
    ("M7", "Quality assurance"),
    ("M8", "GitHub submission and weekly report"),
]

def require_duckdb():
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("DuckDB missing in active venv. Confirm with python -m pip show duckdb before installing the previously used version.") from exc
    return duckdb

def git(root, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    p = subprocess.run(["git", "-C", str(root), *args], check=True,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=30, env=env)
    return p.stdout.strip()

def inside(base, path):
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except (OSError, ValueError):
        return False

def safe_repo_path(root, rel):
    path = root / rel
    if not inside(root, path) or path.is_symlink():
        raise RuntimeError("Unsafe path outside repository or symlink.")
    return path.resolve()

def quote(name):
    return '"' + name.replace('"', '""') + '"'

def norm(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def assert_quiescent(path):
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise RuntimeError("SQLite source has an active/journal sidecar; close writing apps and retry.")
    if path.stat().st_size > 512 * 1024 * 1024:
        raise RuntimeError("Source exceeds 512 MiB safety limit for this laptop benchmark.")

def open_sqlite(path):
    assert_quiescent(path)
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)
    conn.execute("PRAGMA query_only=ON")
    conn.execute("BEGIN")
    return conn

def projection(conn):
    row = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND lower(name)='order_items'").fetchone()
    if not row:
        raise RuntimeError("Missing order_items table.")
    table = row[0]
    columns = [r[1] for r in conn.execute(f"PRAGMA table_info({quote(table)})")]
    selected = {}
    for field in FIELDS:
        accepted = {norm(x) for x in ALIASES.get(field, {field})}
        matches = [c for c in columns if norm(c) in accepted]
        if len(matches) != 1:
            raise RuntimeError(f"Required field {field}: {len(matches)} matching columns.")
        selected[field] = matches[0]
    parts = []
    for key, c in selected.items():
        dtype = {"VARCHAR": "TEXT", "DOUBLE": "REAL", "BIGINT": "INTEGER"}[FIELDS[key]]
        parts.append(f"CAST({quote(c)} AS {dtype}) AS {quote(key)}")
    return f"SELECT {', '.join(parts)} FROM {quote(table)}", selected

def sql_for(proj, query):
    return f"WITH orders AS ({proj}) {query}"

def matches(actual, expected):
    return all(
        math.isclose(float(actual[k]), float(v), rel_tol=0.0, abs_tol=0.01)
        if isinstance(v, float) else actual[k] == v
        for k, v in expected.items()
    )

def get_kpis(conn, proj):
    values = conn.execute(sql_for(proj, WORKLOAD["Q01_global_kpis"])).fetchone()
    return dict(zip(EXPECTED, values))

def source_fingerprint(conn, proj):
    # Equivalent projected datasets get equal fingerprints even if row storage differs.
    h = hashlib.sha256()
    cur = conn.execute(f"SELECT * FROM ({proj}) AS normalized ORDER BY " +
                       ", ".join(quote(c) for c in FIELDS))
    while batch := cur.fetchmany(1000):
        for row in batch:
            h.update((json.dumps(row, ensure_ascii=False, separators=(",", ":"),
                                 allow_nan=False) + "\n").encode("utf-8"))
    return h.hexdigest()

def check_values(conn, proj):
    nulls = conn.execute(f"SELECT COUNT(*) FROM ({proj}) AS orders WHERE " +
                         " OR ".join(f"{quote(c)} IS NULL" for c in FIELDS)).fetchone()[0]
    if nulls:
        raise RuntimeError(f"Required analytical fields have nulls in {nulls} rows.")
    bad_dates = conn.execute(f"""SELECT COUNT(*) FROM ({proj}) AS orders
        WHERE LENGTH(order_date) < 10 OR SUBSTR(order_date,5,1) != '-'
        OR SUBSTR(order_date,8,1) != '-'
        OR date(SUBSTR(order_date,1,10)) IS NULL
        OR date(SUBSTR(order_date,1,10), '+0 days') != SUBSTR(order_date,1,10)""").fetchone()[0]
    if bad_dates:
        raise RuntimeError(f"{bad_dates} order dates are not valid ISO dates. Do not reinterpret dates silently.")

def select_source(root, evidence, explicit=None, expected=EXPECTED):
    paths = ([explicit] if explicit else
             [d["path"] for d in evidence.get("databases", [])
              if d.get("kind") in {".db", ".sqlite", ".sqlite3"}])
    results, qualified = [], []
    for rel in sorted(set(paths), key=str):
        try:
            p = safe_repo_path(root, rel)
            if not p.is_file():
                raise RuntimeError("File missing.")
            if p.relative_to(root).parts[0].lower() in {"week-11", "week-12"}:
                raise RuntimeError("Deferred Week 11 and Week 12 outputs are excluded as sources.")
            assert_quiescent(p)
            with closing(open_sqlite(p)) as conn:
                proj, columns = projection(conn)
                kpis = get_kpis(conn, proj)
                entry = {"path": str(p.relative_to(root).as_posix()), "kpis": kpis}
                if not matches(kpis, expected):
                    entry["status"] = "baseline_mismatch"
                else:
                    check_values(conn, proj)
                    entry.update(status="qualified", projection_sha256=source_fingerprint(conn, proj))
                    qualified.append((p, entry))
                results.append(entry)
            assert_quiescent(p)
        except (OSError, RuntimeError, sqlite3.Error, ValueError, TypeError) as exc:
            results.append({"path": str(rel), "status": "rejected", "reason": str(exc)})
    for item in results:
        print(f"Source candidate: {item['path']} -> {item['status']}", flush=True)
        if item["status"] != "qualified":
            print(f"  Detail: {item.get('reason', item.get('kpis'))}", flush=True)
    if not qualified:
        raise RuntimeError("No SQLite candidate matches the known Superstore KPI baseline. Check M1 database inventory and --source; do not continue with unmatched data.")
    if len({item["projection_sha256"] for _, item in qualified}) > 1:
        raise RuntimeError("Multiple non-equivalent qualified sources. Select the intended --source explicitly.")
    chosen, chosen_entry = sorted(qualified, key=lambda v: (len(v[0].parts), v[0].as_posix().lower()))[0]
    return chosen, chosen_entry, results

def create_analytical_store(sqlite_conn, proj, threads=1):
    """Build a local ephemeral DuckDB projection. Reusable by M3/M6."""
    duckdb = require_duckdb()
    db = duckdb.connect(":memory:", config={"threads": str(threads),
                                           "memory_limit": "512MB"})
    try:
        db.execute("CREATE TABLE order_items (" + ", ".join(
            f"{quote(key)} {dtype}" for key, dtype in FIELDS.items()) + ")")
        cursor = sqlite_conn.execute(proj)
        placeholders = ",".join("?" for _ in FIELDS)
        while batch := cursor.fetchmany(1000):
            db.executemany(f"INSERT INTO order_items VALUES ({placeholders})", batch)
        db.execute("ANALYZE order_items")
        return db
    except Exception:
        db.close()
        raise

def same_results(left, right):
    if len(left) != len(right):
        return False
    for a, b in zip(left, right):
        if len(a) != len(b):
            return False
        for x, y in zip(a, b):
            if isinstance(x, int) and isinstance(y, int):
                if x != y:
                    return False
            elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
                if not math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-6):
                    return False
            elif x != y:
                return False
    return True

def timed(conn, statement):
    start = time.perf_counter_ns()
    rows = conn.execute(statement).fetchall()
    return (time.perf_counter_ns() - start) / 1_000_000, rows

def benchmark(sqlite_conn, proj, db, rounds, multi_threads):
    modes = ["sqlite", "duckdb_1t"] + ([f"duckdb_{multi_threads}t"] if multi_threads > 1 else [])
    samples, summaries, plans = [], [], {}
    for name, query in WORKLOAD.items():
        sqlite_sql = sql_for(proj, query)
        duck_sql = sql_for("SELECT * FROM order_items", query)
        reference = sqlite_conn.execute(sqlite_sql).fetchall()
        if not reference:
            raise RuntimeError(f"{name}: empty benchmark result.")
        plans[name] = {
            "sqlite": sqlite_conn.execute("EXPLAIN QUERY PLAN " + sqlite_sql).fetchall(),
            "duckdb": db.execute("EXPLAIN " + duck_sql).fetchall(),
        }
        for index in range(-2, rounds):
            # Rotate mode order to reduce systematic order effects.
            offset = index % len(modes)
            for mode in modes[offset:] + modes[:offset]:
                if mode == "sqlite":
                    elapsed, rows = timed(sqlite_conn, sqlite_sql)
                else:
                    threads = 1 if mode == "duckdb_1t" else multi_threads
                    db.execute(f"SET threads={threads}")
                    elapsed, rows = timed(db, duck_sql)
                if not same_results(reference, rows):
                    raise RuntimeError(f"Parity failure: {name} / {mode}")
                if index >= 0:
                    samples.append({"query": name, "mode": mode, "round": index + 1,
                                    "elapsed_ms": elapsed, "result_rows": len(rows)})
        series = {mode: sorted(r["elapsed_ms"] for r in samples
                               if r["query"] == name and r["mode"] == mode) for mode in modes}
        base = statistics.median(series["sqlite"])
        for mode, values in series.items():
            median = statistics.median(values)
            summaries.append({"query": name, "mode": mode, "rounds": rounds,
                              "median_ms": median, "p95_ms": values[math.ceil(.95 * len(values)) - 1],
                              "min_ms": values[0], "max_ms": values[-1],
                              "speedup_vs_sqlite": base / median if median > 0 else None,
                              "result_rows": len(reference), "parity": "PASS"})
        print(f"{name}: parity PASS | " + " | ".join(
            f"{mode}={statistics.median(v):.3f} ms" for mode, v in series.items()), flush=True)
    return samples, summaries, plans

def write_csv(path, rows):
    if not rows:
        raise RuntimeError("No CSV rows.")
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def tracker_text():
    out = ["# Week 12 master tracker", "", "Week 11: deferred; untouched.",
           "M0/M1: execution evidence accepted from reported terminal output; full architecture contents await review.",
           "", "| Milestone | Work | Status |", "|---|---|---|"]
    for key, title in TRACKER:
        state = ("Execution evidence verified" if key in {"M0", "M1"} else
                 "Benchmark generated; user verification pending" if key == "M2" else "Pending")
        out.append(f"| {key} | {title} | {state} |")
    return "\n".join(out) + "\n"

def report_text(e):
    lines = ["# P74 Week 12 | M2 DuckDB Performance Optimization", "",
             f"- Source: `{e['source']}`",
             f"- Source SHA-256: `{e['source_sha256']}`",
             f"- SQLite {e['sqlite_version']} | DuckDB {e['duckdb_version']}",
             f"- Python {e['python']} | {e['rounds']} measured rounds / query / mode",
             f"- Snapshot loading and ANALYZE: {e['build_ms']:.3f} ms (excluded from query latency)",
             "- Same curated analytical projection and full-result fetch for both engines.",
             "- Two unmeasured warm-ups; alternating mode order; p95 uses nearest rank.",
             "- Warm in-process benchmarks, not disk-cold latency or production load tests.",
             "- No application-level query cache; that is M3.",
             "", "## Known business KPIs", "", "| KPI | Verified value |", "|---|---:|"]
    for key, value in e["kpis"].items():
        lines.append(f"| {key} | {value:,.4f} |" if isinstance(value, float) else f"| {key} | {value:,} |")
    lines += ["", "## Measured query performance", "",
              "| Query | Mode | Median ms | p95 ms | SQLite / mode | Parity |",
              "|---|---|---:|---:|---:|---|"]
    for row in e["summaries"]:
        lines.append(f"| {row['query']} | {row['mode']} | {row['median_ms']:.4f} | "
                     f"{row['p95_ms']:.4f} | {row['speedup_vs_sqlite']:.3f}x | {row['parity']} |")
    lines += ["", "## Interpretation", "",
              "A ratio above 1.0 means this DuckDB configuration was faster than SQLite for that query; below 1.0 means slower.",
              "Select configurations based on measured workloads, not a guaranteed speedup.",
              "The analytical projection is rebuilt in memory from the verified source, not an existing persistent DuckDB database.",
              "Snapshot build time matters for infrequent requests; reuse the connection safely within a later service.",
              "Results do not establish production concurrency, persistent-database performance or general performance at larger scales.",
              "No original databases or earlier milestone files were modified. No raw customer/order identifiers are exported.",
              "", "## Next step", "",
              "M3: add bounded result caching with source-version-aware keys and verify cache invalidation.",
              "M4: validate SQL safety before accepting arbitrary generated SQL.", ""]
    return "\n".join(lines)

def write_bundle(root, evidence, samples, plans):
    base = root / "week-12" / "capstone_review"
    if not inside(root, base) or base.is_symlink() or base.parent.is_symlink():
        raise RuntimeError("Unsafe evidence directory.")
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="m2_", dir=base))
    (out / "benchmark_evidence.json").write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (out / "query_plans.json").write_text(json.dumps(plans, indent=2) + "\n", encoding="utf-8")
    (out / "duckdb_optimization.md").write_text(report_text(evidence), encoding="utf-8")
    (out / "TRACKER.md").write_text(tracker_text(), encoding="utf-8")
    write_csv(out / "benchmark_samples.csv", samples)
    write_csv(out / "benchmark_summary.csv", evidence["summaries"])
    expected = {"benchmark_evidence.json", "query_plans.json", "duckdb_optimization.md",
                "TRACKER.md", "benchmark_samples.csv", "benchmark_summary.csv"}
    if {p.name for p in out.iterdir() if p.is_file() and p.stat().st_size} != expected:
        raise RuntimeError("Evidence bundle incomplete.")
    # Verify CSV row counts and persisted JSON.
    with (out / "benchmark_samples.csv").open(encoding="utf-8", newline="") as f:
        if len(list(csv.DictReader(f))) != len(samples):
            raise RuntimeError("CSV verification failed.")
    if json.loads((out / "benchmark_evidence.json").read_text(encoding="utf-8"))["kpis"] != evidence["kpis"]:
        raise RuntimeError("JSON verification failed.")
    return out

def self_test():
    duckdb = require_duckdb()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        (root / "database").mkdir()
        path = root / "database" / "fixture.db"
        with closing(sqlite3.connect(path)) as conn:
            conn.execute("""CREATE TABLE order_items (
                "Order ID" TEXT, "Customer ID" TEXT, "Order Date" TEXT,
                region TEXT, category TEXT, "Sub-Category" TEXT,
                sales REAL, profit REAL, quantity INTEGER)""")
            conn.executemany("INSERT INTO order_items VALUES (?,?,?,?,?,?,?,?,?)", [
                ("O1", "C1", "2024-01-01", "East", "Tech", "Phones", 100, 20, 1),
                ("O2", "C2", "2024-02-02", "West", "Furniture", "Chairs", 200, -10, 2),
                ("O1", "C1", "2024-01-01", "East", "Tech", "Phones", 50, 5, 1),
            ])
            conn.commit()
        before = sha256(path)
        expected = dict(rows=3, revenue=350., profit=15., orders=2, customers=2, quantity=4)
        info = {"databases": [{"path": "database/fixture.db", "kind": ".db"}]}
        chosen, entry, results = select_source(root, info, expected=expected)
        assert chosen == path and entry["status"] == "qualified"
        with closing(open_sqlite(path)) as conn:
            proj, _ = projection(conn)
            assert matches(get_kpis(conn, proj), expected)
            assert not matches(get_kpis(conn, proj), dict(expected, rows=99))
            with closing(create_analytical_store(conn, proj)) as db:
                samples, summaries, plans = benchmark(conn, proj, db, 3, 2)
                assert len(samples) == 8 * 3 * 3 and len(summaries) == 24
                assert all(s["parity"] == "PASS" for s in summaries)
                assert not same_results([(1, 2.0)], [(2, 2.0)])
                assert not same_results([(1,)], [(1,), (2,)])
                ev = {"source": "database/fixture.db", "source_sha256": before,
                      "sqlite_version": sqlite3.sqlite_version, "duckdb_version": duckdb.__version__,
                      "python": platform.python_version(), "rounds": 3, "build_ms": 1.0,
                      "kpis": expected, "summaries": summaries}
                output = write_bundle(root, ev, samples, plans)
                assert len(list(output.iterdir())) == 6
        assert sha256(path) == before
    print("SELF-TEST PASS: candidate selection, KPI gate, read-only preservation, DuckDB loading, 8-query parity, 3 modes, output validation.")

def run(args):
    duckdb = require_duckdb()
    root = args.repo.resolve()
    if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise RuntimeError("--repo must identify the repository root.")
    m1 = args.m1.resolve()
    if not inside(root / "week-12" / "capstone_review", m1):
        raise RuntimeError("--m1 must identify a Week 12 M1 evidence directory.")
    required = ["architecture_evidence.json", "architecture_review.md", "TRACKER.md", "README.md"]
    if not all((m1 / f).is_file() and (m1 / f).stat().st_size for f in required):
        raise RuntimeError("M1 artifact bundle is incomplete.")
    arch = json.loads((m1 / required[0]).read_text(encoding="utf-8"))
    head = git(root, "rev-parse", "HEAD")
    if arch["git"]["head"] != head:
        raise RuntimeError("HEAD differs from M1. Rerun M1 on the intended baseline before benchmarking.")
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if arch["git"]["branch"] != branch:
        raise RuntimeError("Branch differs from M1. Confirm intended branch and rerun M1.")
    print(f"P74 WEEK 12 | M2 DUCKDB OPTIMIZATION | {branch}\nDuckDB {duckdb.__version__}", flush=True)
    path, selected, candidates = select_source(root, arch, args.source)
    before = sha256(path)
    multi = min(4, os.cpu_count() or 1)
    with closing(open_sqlite(path)) as conn:
        proj, columns = projection(conn)
        kpis = get_kpis(conn, proj)
        check_values(conn, proj)
        if not matches(kpis, EXPECTED):
            raise RuntimeError("Selected source no longer matches baseline.")
        if source_fingerprint(conn, proj) != selected["projection_sha256"]:
            raise RuntimeError("Source projection changed during selection.")
        print(f"Selected source: {path.relative_to(root).as_posix()}", flush=True)
        print("KPI BASELINE PASS:", json.dumps(kpis), flush=True)
        start = time.perf_counter_ns()
        with closing(create_analytical_store(conn, proj)) as db:
            build_ms = (time.perf_counter_ns() - start) / 1_000_000
            print(f"DuckDB in-memory build: {build_ms:.3f} ms", flush=True)
            samples, summaries, plans = benchmark(conn, proj, db, args.rounds, multi)
    assert_quiescent(path)
    if sha256(path) != before:
        raise RuntimeError("Source bytes changed during benchmark; do not use this evidence.")
    evidence = {
        "generated_utc": datetime.now(timezone.utc).isoformat(), "branch": branch, "head": head,
        "m1_path": m1.relative_to(root).as_posix(), "m1_evidence_sha256": sha256(m1 / required[0]),
        "source": path.relative_to(root).as_posix(), "source_sha256": before,
        "source_projection_sha256": selected["projection_sha256"], "source_candidates": candidates,
        "columns": columns, "source_bytes_unchanged": True, "sqlite_version": sqlite3.sqlite_version,
        "duckdb_version": duckdb.__version__, "python": platform.python_version(),
        "platform": platform.platform(), "logical_cpus": os.cpu_count(),
        "rounds": args.rounds, "warmup_rounds": 2, "duckdb_memory_limit": "512MB",
        "build_ms": build_ms, "kpis": kpis, "summaries": summaries,
        "query_count": len(WORKLOAD), "all_result_parity": True,
        "cache": "not implemented (M3)", "snapshot": "ephemeral in-memory analytical projection",
    }
    out = write_bundle(root, evidence, samples, plans)
    print(f"RESULT PARITY PASS: {len(WORKLOAD)} queries | {len(samples)} timed executions")
    print("SOURCE SHA-256 UNCHANGED")
    print(f"Evidence directory: {out}")
    print("ARTIFACTS VERIFIED: 6 non-empty files")
    print("M2: BENCHMARK GENERATED — USER VERIFICATION PENDING")
    print("No staging, commit, push, source writes or application caching performed.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd().parent)
    parser.add_argument("--m1", type=Path, default=Path("capstone_review/m1_fjvaw3a_"))
    parser.add_argument("--source", help="Optional repository-relative SQLite source, only if M1 candidates are ambiguous or missing")
    parser.add_argument("--rounds", type=int, default=15)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if not 3 <= args.rounds <= 100:
        parser.error("--rounds must be between 3 and 100")
    try:
        self_test() if args.self_test else run(args)
        return 0
    except Exception as exc:
        print(f"FAILED [{type(exc).__name__}]: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
