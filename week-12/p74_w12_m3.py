#!/usr/bin/env python3
"""P74 Week 12 M3: intelligent, bounded result caching over M2's DuckDB snapshot.

Requires the existing p74_w12_m2.py in this directory and its verified M2 evidence.
Standard library + already-installed DuckDB. No installation, network or Git writes.
Only fixed, parameterized analytical queries are accepted; NL-SQL security is M4.
"""
from __future__ import annotations

import argparse
from collections import OrderedDict
from contextlib import closing
from dataclasses import dataclass
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from typing import Callable

import p74_w12_m2 as m2

TTL = 120.0
CAPACITY = 32
PAYLOAD_BUDGET = 2 * 1024 * 1024
MODES = ("uncached", "cold_miss", "warm_hit")
PARAM_QUERY = "Q09_region_parameter"
QUERIES = {name: (m2.sql_for("SELECT * FROM order_items", text), 0)
           for name, text in m2.WORKLOAD.items()}
QUERIES[PARAM_QUERY] = (m2.sql_for("SELECT * FROM order_items",
    "SELECT region, SUM(sales), SUM(profit), COUNT(DISTINCT order_id) "
    "FROM orders WHERE region = ? GROUP BY region ORDER BY region"), 1)
STATS = ("hits", "misses", "expirations", "evictions", "oversize_skips", "invalidations")

Result = tuple[tuple, ...]


@dataclass(frozen=True)
class Key:
    version: str
    scope: str
    query: str
    parameters: tuple[str, ...]


@dataclass(frozen=True)
class Entry:
    rows: Result
    expires_at: float
    payload_bytes: int


class ResultCache:
    """LRU + absolute TTL. Entries store immutable result tuples.

    The byte budget bounds estimated serialized key/result bytes, not Python heap
    overhead. QueryService serializes access via its lock; do not share this
    low-level object directly across threads.
    """
    def __init__(self, max_entries=CAPACITY, ttl=TTL, max_bytes=PAYLOAD_BUDGET,
                 clock: Callable[[], float] = time.monotonic):
        if max_entries < 1 or max_bytes < 1 or not math.isfinite(ttl) or ttl <= 0:
            raise ValueError("Cache limits and TTL must be positive.")
        self.max_entries, self.ttl, self.max_bytes = max_entries, ttl, max_bytes
        self.clock = clock
        self.version = None
        self.items: OrderedDict[Key, Entry] = OrderedDict()
        self.bytes = 0
        self.metrics = dict.fromkeys(STATS, 0)

    def _drop(self, key):
        self.bytes -= self.items.pop(key).payload_bytes

    def clear(self):
        self.items.clear()
        self.bytes = 0

    def bind_version(self, version: str):
        if not isinstance(version, str) or not version:
            raise ValueError("Version must be nonempty.")
        if self.version != version:
            if self.version is not None:
                self.metrics["invalidations"] += 1
            self.clear()
            self.version = version

    def _assert_version(self, key):
        if key.version != self.version:
            raise ValueError("Cache key does not belong to the bound source version.")

    def get(self, key: Key):
        self._assert_version(key)
        entry = self.items.get(key)
        if entry is not None and self.clock() >= entry.expires_at:
            self._drop(key)
            self.metrics["expirations"] += 1
            entry = None
        if entry is None:
            self.metrics["misses"] += 1
            return None
        self.items.move_to_end(key)
        self.metrics["hits"] += 1
        return entry.rows

    def put(self, key: Key, rows: Result):
        self._assert_version(key)
        # Serialize solely to estimate a bounded payload size; no disk writes.
        amount = len(json.dumps([key.version, key.scope, key.query,
                                 key.parameters, rows], ensure_ascii=False,
                                allow_nan=False, separators=(",", ":")).encode("utf-8"))
        if key in self.items:
            self._drop(key)
        if amount > self.max_bytes:
            self.metrics["oversize_skips"] += 1
            return
        now = self.clock()
        for old_key, entry in list(self.items.items()):
            if now >= entry.expires_at:
                self._drop(old_key)
                self.metrics["expirations"] += 1
        while self.items and (len(self.items) >= self.max_entries or
                              self.bytes + amount > self.max_bytes):
            self._drop(next(iter(self.items)))
            self.metrics["evictions"] += 1
        self.items[key] = Entry(rows, now + self.ttl, amount)
        self.bytes += amount

    def stats(self):
        hits, misses = self.metrics["hits"], self.metrics["misses"]
        return {**self.metrics, "entries": len(self.items), "estimated_bytes": self.bytes,
                "hit_rate": hits / (hits + misses) if hits + misses else 0.0}


class SourceGuard:
    """Fail closed if the known source metadata or SQLite sidecars change.

    Hash the original file at bind and completion; per-request checks use file
    metadata, not full SHA-256. Active writers are unsupported. A changed
    source requires a fresh verified snapshot (not simply clearing cached rows).
    """
    def __init__(self, path: Path, expected_hash: str):
        self.path = path
        self.initial = self.signature()
        self.version = m2.sha256(path)
        if self.version != expected_hash or self.signature() != self.initial:
            raise RuntimeError("Source is not the verified snapshot; rerun M2.")

    def signature(self):
        m2.assert_quiescent(self.path)
        st = self.path.stat()
        return (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino, st.st_dev)

    def check(self):
        if self.signature() != self.initial:
            raise RuntimeError("Source changed; refusing cached and uncached queries. Rebuild the verified snapshot.")

    def verify_hash(self):
        self.check()
        if m2.sha256(self.path) != self.version:
            raise RuntimeError("Source hash changed; discard this benchmark evidence.")
        self.check()


class QueryService:
    """Reusable local query interface; no raw SQL or caller-defined cache keys.

    scope is a trusted server-side namespace, NOT authentication or authorization.
    This standalone version is for a single local analyst/data snapshot.
    """
    def __init__(self, conn, version, cache=None, guard=None):
        self.conn = conn
        self.version = version
        self.cache = cache if cache is not None else ResultCache()
        self.cache.bind_version(version)
        self.guard = guard or (lambda: None)
        self.lock = threading.RLock()

    def execute(self, query_id: str, params: tuple[str, ...] = (),
                *, scope: str = "local-analyst", cached: bool = True):
        with self.lock:
            if query_id not in QUERIES:
                raise ValueError("Only registered analytical query IDs are permitted.")
            sql, count = QUERIES[query_id]
            if (not isinstance(params, tuple) or len(params) != count or
                any(type(p) is not str or not p.strip() or len(p) > 128 for p in params)):
                raise ValueError("Invalid typed query parameters.")
            if not isinstance(scope, str) or not scope.strip() or len(scope) > 128:
                raise ValueError("Invalid cache scope.")
            self.guard()
            key = Key(self.version, scope, sql, params)
            if cached:
                rows = self.cache.get(key)
                if rows is not None:  # empty tuples are valid cached results
                    self.guard()
                    return rows, "hit"
            rows = tuple(tuple(row) for row in self.conn.execute(sql, params).fetchall())
            self.guard()
            if cached:
                self.cache.put(key, rows)
            return rows, "miss" if cached else "bypass"


def must(condition, description):
    if not condition:
        raise RuntimeError("Test failed: " + description)


def policy_tests():
    results = []
    now = [0.0]
    clock = lambda: now[0]
    cache = ResultCache(2, 5, 4096, clock)
    cache.bind_version("v1")
    k = lambda q, scope="scope": Key("v1", scope, q, ())
    a, b, c = k("a"), k("b"), k("c")
    payload = ((1, "value"),)

    must(cache.get(a) is None, "initial miss")
    cache.put(a, payload)
    must(cache.get(a) == payload, "hit returns identical immutable payload")
    results.append("cold miss / warm hit")
    cache.put(b, ())
    must(cache.get(b) == (), "empty result is cached")
    results.append("empty result cache hit")

    must(cache.get(a) == payload, "access updates LRU order")
    cache.put(c, payload)
    must(cache.get(b) is None and cache.get(a) == payload and cache.stats()["evictions"] == 1,
         "LRU eviction removes least recently used entry")
    results.append("LRU eviction and entry bound")

    now[0] = 5
    must(cache.get(a) is None and cache.stats()["expirations"] >= 1,
         "absolute TTL expires at boundary")
    results.append("deterministic TTL expiration")

    cache.put(k("a", "scope-1"), payload)
    must(cache.get(k("a", "scope-2")) is None, "scope cache isolation")
    results.append("scope namespace isolation")

    cache.bind_version("v2")
    must(cache.stats()["entries"] == 0 and cache.stats()["invalidations"] == 1,
         "version binding clears old entries")
    try:
        cache.get(a)
    except ValueError:
        pass
    else:
        raise RuntimeError("Test failed: old-version key accepted")
    must(cache.get(Key("v2", "scope", "a", ())) is None, "new-version miss")
    results.append("source-version invalidation / old key rejection")

    small = ResultCache(3, 10, 150, clock)
    small.bind_version("v1")
    small.put(a, (("x" * 1000,),))
    must(small.stats()["oversize_skips"] == 1 and small.stats()["entries"] == 0,
         "oversized payload not stored")
    small.put(a, (("x" * 60,),))
    small.put(b, (("y" * 60,),))
    must(small.stats()["estimated_bytes"] <= 150 and small.stats()["evictions"] == 1,
         "combined payload budget enforced with eviction")
    results.append("oversized result bypass / aggregate payload budget")

    with tempfile.TemporaryDirectory() as tmp:
        sample = Path(tmp) / "fixture.bin"
        sample.write_bytes(b"fixture")
        guard = SourceGuard(sample, m2.sha256(sample))
        guard.check()
        guard.verify_hash()
        sample.write_bytes(b"changed fixture")
        try:
            guard.check()
        except RuntimeError:
            pass
        else:
            raise RuntimeError("Test failed: changed source was accepted")
    results.append("source metadata change refuses stale snapshot")
    return results


def integration_tests(db, version, guard, regions):
    tests = []
    service = QueryService(db, version, guard=guard)
    cache = service.cache
    for query in m2.WORKLOAD:
        expected, _ = service.execute(query, cached=False)
        cold, state1 = service.execute(query)
        warm, state2 = service.execute(query)
        must(state1 == "miss" and state2 == "hit" and m2.same_results(expected, cold)
             and m2.same_results(expected, warm), query + " direct/cold/warm parity")
    tests.append("all eight analytical queries: uncached/cold/warm parity")

    a, b = (regions[0],), (regions[1],)
    first, status1 = service.execute(PARAM_QUERY, a)
    second, status2 = service.execute(PARAM_QUERY, b)
    repeated, status3 = service.execute(PARAM_QUERY, a)
    direct, _ = service.execute(PARAM_QUERY, b, cached=False)
    must((status1, status2, status3) == ("miss", "miss", "hit")
         and first != second and first == repeated and m2.same_results(second, direct),
         "parameter isolation / correct bound parameters")
    tests.append("parameterized query cache separation")

    other_scope, state = service.execute(PARAM_QUERY, a, scope="namespace-test")
    must(state == "miss" and first == other_scope, "other scope requires independent lookup")
    tests.append("query-service namespace isolation (not authorization)")

    for bad_query, params in [("not-registered", ()), (PARAM_QUERY, ()),
                              (PARAM_QUERY, (10,))]:
        try:
            service.execute(bad_query, params)
        except ValueError:
            continue
        raise RuntimeError("Invalid query or parameters accepted.")
    tests.append("unknown query IDs and wrong parameter types rejected")

    original_count = cache.stats()["entries"]
    # Simulate underlying failure with a minimal connection object (no SQL execution).
    class BrokenDB:
        def execute(self, *_):
            raise RuntimeError("fixture query failure")
    failed = QueryService(BrokenDB(), version)
    try:
        failed.execute("Q01_global_kpis")
    except RuntimeError:
        must(failed.cache.stats()["entries"] == 0, "error must not be cached")
    else:
        raise RuntimeError("Test failed: expected query failure")
    must(cache.stats()["entries"] == original_count, "failure test must not affect real cache")
    tests.append("query failures never populate cache")
    return tests


def timed(service, query, params, cached):
    start = time.perf_counter_ns()
    rows, status = service.execute(query, params, cached=cached)
    return (time.perf_counter_ns() - start) / 1_000_000, rows, status


def benchmark(db, version, guard, rounds, regions):
    direct = QueryService(db, version, guard=guard)
    cold = QueryService(db, version, guard=guard)
    warm = QueryService(db, version, guard=guard)
    services = dict(uncached=direct, cold_miss=cold, warm_hit=warm)
    cases = [(name, name, ()) for name in m2.WORKLOAD]
    cases += [(f"{PARAM_QUERY}_{i}", PARAM_QUERY, (value,))
              for i, value in enumerate(regions[:2], 1)]
    samples, summaries = [], []
    for label, query, params in cases:
        expected, _ = direct.execute(query, params, cached=False)
        must(bool(expected), "benchmark case returned no rows: " + label)
        for index in range(-2, rounds):
            # Prepare the warm case and clear the cold cache outside the timer.
            # Each pair is measured while all three modes use the same DB snapshot.
            seed, _ = warm.execute(query, params)
            must(m2.same_results(expected, seed), "warm seed parity")
            offset = index % len(MODES)
            for mode in MODES[offset:] + MODES[:offset]:
                service = services[mode]
                if mode == "cold_miss":
                    service.cache.clear()
                elapsed, rows, status = timed(service, query, params, mode != "uncached")
                correct = {"uncached": "bypass", "cold_miss": "miss", "warm_hit": "hit"}[mode]
                must(status == correct and m2.same_results(expected, rows), label + " " + mode)
                if index >= 0:
                    samples.append({"case": label, "mode": mode, "round": index + 1,
                                    "elapsed_ms": elapsed, "cache_status": status,
                                    "result_rows": len(rows), "parity": "PASS"})
        values = {mode: sorted(r["elapsed_ms"] for r in samples
                               if r["case"] == label and r["mode"] == mode) for mode in MODES}
        baseline = statistics.median(values["uncached"])
        for mode, v in values.items():
            md = statistics.median(v)
            summaries.append({"case": label, "mode": mode, "rounds": rounds,
                              "median_ms": md, "p95_ms": v[math.ceil(.95 * len(v)) - 1],
                              "min_ms": v[0], "max_ms": v[-1],
                              "speedup_vs_uncached": baseline / md if md else None,
                              "parity": "PASS"})
        print(label + " | parity PASS | " + " | ".join(
            f"{m}={statistics.median(values[m]):.4f} ms" for m in MODES), flush=True)
    measured = {mode: {"requests": 0, "hits": 0, "misses": 0, "bypasses": 0} for mode in MODES}
    for row in samples:
        stat = measured[row["mode"]]
        stat["requests"] += 1
        stat[{"hit": "hits", "miss": "misses", "bypass": "bypasses"}[row["cache_status"]]] += 1
    for s in measured.values():
        count = s["hits"] + s["misses"]
        s["hit_rate"] = s["hits"] / count if count else None
    must(measured["warm_hit"]["hits"] == len(cases) * rounds, "all measured warm requests hit")
    must(measured["cold_miss"]["misses"] == len(cases) * rounds, "all measured cold requests miss")
    must(measured["uncached"]["bypasses"] == len(cases) * rounds, "all direct requests bypass")
    return samples, summaries, measured


def tracker():
    lines = ["# Week 12 master tracker", "", "Week 11: deferred; unchanged.",
             "M0/M1: terminal execution evidence verified; production integration is not certified.",
             "M2: terminal verification accepted (8-query parity and source hash unchanged).", "",
             "| ID | Milestone | Status |", "|---|---|---|"]
    for key, name in m2.TRACKER:
        status = ("Execution evidence verified" if key in {"M0", "M1", "M2"} else
                  "Cache tests and benchmark generated; user verification pending" if key == "M3" else "Pending")
        lines.append(f"| {key} | {name} | {status} |")
    return "\n".join(lines) + "\n"


def render_report(e):
    rows = ["# P74 Week 12 M3 — Intelligent query caching", "",
            f"- Source: `{e['source']}` | SHA-256: `{e['source_sha256']}`",
            f"- DuckDB: {e['duckdb_version']} | threads: {e['threads']}",
            f"- Snapshot build: {e['build_ms']:.3f} ms (not included in query latency)",
            f"- TTL: {TTL:g} s | capacity: {CAPACITY} entries | serialized payload budget: {PAYLOAD_BUDGET} bytes",
            "- Exact registered SQL, typed bound parameters, snapshot version and trusted scope form the key.",
            "- In-memory LRU cache; absolute TTL; cold misses execute SQL and populate results.",
            "- Per-request file metadata guard refuses changed sources; full hash checked before/after the run.",
            "- No arbitrary SQL, shared-user authorization, external cache, persistent cache or production concurrency test.",
            "", "## Correctness tests", ""]
    rows.extend(f"- PASS: {item}" for item in e["tests"])
    rows += ["", "## Measured query latency", "",
             "| Case | Mode | Median ms | p95 ms | Speedup vs uncached | Parity |",
             "|---|---|---:|---:|---:|---|"]
    for s in e["summaries"]:
        rows.append(f"| {s['case']} | {s['mode']} | {s['median_ms']:.4f} | {s['p95_ms']:.4f} | "
                    f"{s['speedup_vs_uncached']:.3f}x | {s['parity']} |")
    rows += ["", "## Measured cache counters (excluding warm-ups and priming)", "",
             "| Mode | Requests | Hits | Misses | Bypasses | Hit rate |",
             "|---|---:|---:|---:|---:|---:|"]
    for mode, stat in e["measured_counters"].items():
        rate = "N/A" if stat["hit_rate"] is None else f"{stat['hit_rate']:.1%}"
        rows.append(f"| {mode} | {stat['requests']} | {stat['hits']} | {stat['misses']} | {stat['bypasses']} | {rate} |")
    rows += ["", "## Interpretation and limitations", "",
             "- The warm-cache mode is intentionally primed; 100% hits describe this controlled experiment, not real user traffic.",
             "- The cold-miss mode intentionally clears its cache outside timing; it includes SQL execution and cache insertion.",
             "- Each mode includes the source metadata guard. Timings exclude source loading, warm-ups and priming.",
             "- A ratio below 1 means the mode was slower than direct execution; no speedup is assumed.",
             "- The cache is process-local and stores immutable tuples; payload bytes estimate serialized contents, not total heap.",
             "- Rebuild and bind a newly verified snapshot when source data changes; do not merely refresh the TTL.",
             "- Scope namespaces prevent key collisions but do not authenticate callers; authorization and NL-SQL checks are M4.",
             "- Original SQLite source was not modified; no raw customer or order identifiers are exported.",
             "", "## Next milestone", "",
             "M4 — security and safe generated-SQL execution, before integration with unrestricted end-user input.", ""]
    return "\n".join(rows)


def write_bundle(root, e, samples):
    base = root / "week-12" / "capstone_review"
    if not m2.inside(root, base) or base.is_symlink() or base.parent.is_symlink():
        raise RuntimeError("Unsafe output directory.")
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="m3_", dir=base))
    (out / "cache_evidence.json").write_text(json.dumps(e, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (out / "cache_tests.json").write_text(json.dumps(
        [{"test": test, "status": "PASS"} for test in e["tests"]], indent=2) + "\n", encoding="utf-8")
    (out / "query_caching.md").write_text(render_report(e), encoding="utf-8")
    (out / "TRACKER.md").write_text(tracker(), encoding="utf-8")
    m2.write_csv(out / "cache_benchmark_samples.csv", samples)
    m2.write_csv(out / "cache_benchmark_summary.csv", e["summaries"])
    must(len([p for p in out.iterdir() if p.is_file() and p.stat().st_size]) == 6,
         "six nonempty artifacts")
    with (out / "cache_benchmark_samples.csv").open(encoding="utf-8", newline="") as f:
        must(len(list(csv.DictReader(f))) == len(samples), "CSV sample count")
    must(json.loads((out / "cache_evidence.json").read_text(encoding="utf-8"))["all_result_parity"],
         "persisted result parity")
    return out


def self_test():
    duckdb = m2.require_duckdb()
    tests = policy_tests()
    with closing(duckdb.connect(":memory:", config={"threads": "1"})) as db:
        db.execute("CREATE TABLE order_items (" + ", ".join(
            f"{m2.quote(k)} {v}" for k, v in m2.FIELDS.items()) + ")")
        db.executemany("INSERT INTO order_items VALUES (?,?,?,?,?,?,?,?,?)", [
            ("O1", "C1", "2024-01-01", "East", "Tech", "Phones", 100., 20., 1),
            ("O2", "C2", "2024-02-02", "West", "Furniture", "Chairs", 200., -10., 2),
            ("O1", "C1", "2024-01-01", "East", "Tech", "Phones", 50., 5., 1)])
        tests += integration_tests(db, "fixture-v1", lambda: None, ["East", "West"])
        samples, sums, counters = benchmark(db, "fixture-v1", lambda: None, 3, ["East", "West"])
        must(len(samples) == 90 and len(sums) == 30, "fixture benchmark counts")
        with tempfile.TemporaryDirectory() as tmp:
            e = {"source": "fixture", "source_sha256": "fixture-v1", "duckdb_version": duckdb.__version__,
                 "threads": 1, "build_ms": 0, "tests": tests, "summaries": sums,
                 "measured_counters": counters, "all_result_parity": True}
            write_bundle(Path(tmp), e, samples)
    print(f"SELF-TEST PASS: {len(tests)} policy/integration checks, 10 cases, 90 measured fixture executions, six artifacts.")


def load_m2(root, folder):
    folder = folder.resolve()
    if not m2.inside(root / "week-12" / "capstone_review", folder):
        raise RuntimeError("--m2 must point to a Week 12 M2 evidence folder.")
    required = ("benchmark_evidence.json", "benchmark_samples.csv", "benchmark_summary.csv",
                "duckdb_optimization.md", "query_plans.json", "TRACKER.md")
    must(all((folder / f).is_file() and (folder / f).stat().st_size for f in required),
         "M2 six-file evidence bundle")
    evidence_path = folder / required[0]
    evidence_hash = m2.sha256(evidence_path)
    e = json.loads(evidence_path.read_text(encoding="utf-8"))
    must(m2.sha256(evidence_path) == evidence_hash, "M2 evidence stable while reading")
    must(e["all_result_parity"] is True and e["source_bytes_unchanged"] is True
         and e["query_count"] == len(m2.WORKLOAD) and m2.matches(e["kpis"], m2.EXPECTED),
         "M2 verified baseline")
    must(e["head"] == m2.git(root, "rev-parse", "HEAD") and
         e["branch"] == m2.git(root, "rev-parse", "--abbrev-ref", "HEAD"),
         "M2 branch and HEAD unchanged")
    must(e["rounds"] >= 3, "M2 measured rounds")
    expected_modes = {"sqlite", "duckdb_1t", "duckdb_4t"}
    must({(s["query"], s["mode"]) for s in e["summaries"]} ==
         {(q, mode) for q in m2.WORKLOAD for mode in expected_modes}
         and len(e["summaries"]) == len(m2.WORKLOAD) * len(expected_modes)
         and all(s["parity"] == "PASS" and s["rounds"] == e["rounds"]
                 for s in e["summaries"]), "M2 benchmark summary grid")
    with (folder / "benchmark_samples.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    must(len(rows) == len(m2.WORKLOAD) * len(expected_modes) * e["rounds"],
         "M2 measured sample count")
    return e, evidence_path, evidence_hash


def run(args):
    root = args.repo.resolve()
    must(Path(m2.git(root, "rev-parse", "--show-toplevel")).resolve() == root,
         "repository root")
    parent, parent_path, parent_hash = load_m2(root, args.m2)
    duckdb = m2.require_duckdb()
    must(duckdb.__version__ == parent["duckdb_version"], "DuckDB version matches M2")
    path = m2.safe_repo_path(root, parent["source"])
    guard = SourceGuard(path, parent["source_sha256"])
    threads = 4  # selected from M2: 4t faster than SQLite on all 8 queries
    branch = parent["branch"]
    print(f"P74 WEEK 12 | M3 INTELLIGENT QUERY CACHING | {branch}", flush=True)
    print(f"DuckDB {duckdb.__version__} | threads={threads} | TTL={TTL:g}s | capacity={CAPACITY}", flush=True)
    print("M2 EVIDENCE GATE PASS", flush=True)
    tests = policy_tests()
    with closing(m2.open_sqlite(path)) as source:
        projection, _ = m2.projection(source)
        m2.check_values(source, projection)
        kpis = m2.get_kpis(source, projection)
        must(m2.matches(kpis, m2.EXPECTED), "all six KPI baseline values")
        must(m2.source_fingerprint(source, projection) == parent["source_projection_sha256"],
             "M2 analytical projection SHA-256")
        start = time.perf_counter_ns()
        with closing(m2.create_analytical_store(source, projection, threads)) as db:
            build_ms = (time.perf_counter_ns() - start) / 1_000_000
            guard.verify_hash()
            print(f"Snapshot built in {build_ms:.3f} ms | KPI BASELINE PASS", flush=True)
            # Cross-check regenerated DuckDB snapshot directly against SQLite for all M2 queries.
            for name, sql in m2.WORKLOAD.items():
                reference = source.execute(m2.sql_for(projection, sql)).fetchall()
                actual = db.execute(QUERIES[name][0]).fetchall()
                must(m2.same_results(reference, actual), name + " SQLite/DuckDB parity")
            tests.append("recreated DuckDB snapshot: eight-query SQLite parity")
            regions = [r[0] for r in db.execute(
                "SELECT DISTINCT region FROM order_items ORDER BY region LIMIT 2").fetchall()]
            must(len(regions) == 2, "two distinct regions for parameter cases")
            tests += integration_tests(db, guard.version, guard.check, regions)
            print(f"CACHE CORRECTNESS PASS: {len(tests)} tests", flush=True)
            samples, summaries, counters = benchmark(db, guard.version, guard.check, args.rounds, regions)
    guard.verify_hash()
    must(m2.sha256(parent_path) == parent_hash, "M2 evidence unchanged")
    e = {"generated_utc": datetime.now(timezone.utc).isoformat(),
         "branch": branch, "head": parent["head"], "m2_evidence": parent_path.relative_to(root).as_posix(),
         "m2_evidence_sha256": parent_hash,
         "source": parent["source"], "source_sha256": guard.version,
         "source_bytes_unchanged": True, "all_result_parity": True,
         "python": platform.python_version(), "duckdb_version": duckdb.__version__,
         "threads": threads, "rounds": args.rounds, "build_ms": build_ms,
         "kpis": kpis, "tests": tests, "query_case_count": 10,
         "sample_count": len(samples), "summaries": summaries, "measured_counters": counters,
         "policy": {"ttl_seconds": TTL, "capacity_entries": CAPACITY,
                    "estimated_payload_bytes": PAYLOAD_BUDGET, "replacement": "LRU",
                    "versioning": "source SHA-256 at build, metadata guard at request, final SHA-256"},
         "limitations": ["Controlled warm/cold experiment; not real traffic.",
                         "Process-local cache; not an authorization layer.",
                         "Changed source requires fresh verified snapshot.",
                         "No arbitrary SQL execution or concurrent writer support."]}
    out = write_bundle(root, e, samples)
    print(f"RESULT PARITY PASS: 10 cases | {len(samples)} measured executions")
    for mode, stat in counters.items():
        print(f"{mode}: {stat}")
    print("SOURCE SHA-256 UNCHANGED")
    print(f"Evidence directory: {out}")
    print("ARTIFACTS VERIFIED: 6 non-empty files")
    print("M3: CACHE TESTS AND BENCHMARK GENERATED — USER VERIFICATION PENDING")
    print("No staging, commit, push, source writes or changes to previous evidence.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd().parent)
    parser.add_argument("--m2", type=Path, default=Path("capstone_review/m2_5m7_pwlm"))
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if not 3 <= args.rounds <= 100:
        parser.error("--rounds must be 3–100")
    try:
        self_test() if args.self_test else run(args)
        return 0
    except Exception as exc:
        print(f"FAILED [{type(exc).__name__}]: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
