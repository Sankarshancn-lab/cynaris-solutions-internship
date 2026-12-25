#!/usr/bin/env python3
"""P74 Week 12 M5 — evidence-linked documentation and demo preparation.
Standard library only. Reads the M1–M4 evidence chain and source hash, never
executes business queries, changes previous artifacts, installs dependencies,
stages files, commits, or claims M6 integration is complete.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote

EXPECTED = {"rows": 9994, "revenue": 2297200.8603, "profit": 286397.0217,
            "orders": 5009, "customers": 793, "quantity": 37873}
QUERY_IDS = ("Q01_global_kpis", "Q02_region_sales", "Q03_category_profit",
             "Q04_subcategory_sales", "Q05_region_category", "Q06_monthly_sales",
             "Q07_loss_analysis", "Q08_order_value")
CACHE_IDS = QUERY_IDS + ("Q09_region_parameter_1", "Q09_region_parameter_2")
M2_MODES = ("sqlite", "duckdb_1t", "duckdb_4t")
M3_MODES = ("uncached", "cold_miss", "warm_hit")
FILES = {
    "M1": ("architecture_evidence.json", "architecture_review.md", "README.md", "TRACKER.md"),
    "M2": ("benchmark_evidence.json", "benchmark_samples.csv", "benchmark_summary.csv",
           "duckdb_optimization.md", "query_plans.json", "TRACKER.md"),
    "M3": ("cache_evidence.json", "cache_benchmark_samples.csv", "cache_benchmark_summary.csv",
           "cache_tests.json", "query_caching.md", "TRACKER.md"),
    "M4": ("security_evidence.json", "security_tests.json", "security_audit.jsonl",
           "config_scan.json", "security_review.md", "TRACKER.md"),
}
TRACKER = [
    ("M0", "Repository and dependency audit"), ("M1", "Production architecture review"),
    ("M2", "DuckDB performance optimization"), ("M3", "Query caching and performance benchmarking"),
    ("M4", "Security audit and remediation"), ("M5", "Documentation and demo preparation"),
    ("M6", "Full platform integration"), ("M7", "Final testing and quality assurance"),
    ("M8", "GitHub submission and weekly report"),
]
OUTPUTS = ("README.md", "ARCHITECTURE.md", "PERFORMANCE.md", "SECURITY_AND_RISKS.md",
           "DEMO_RUNBOOK.md", "SCREENSHOT_CHECKLIST.md", "WEEKLY_REPORT_DRAFT.md",
           "TRACKER.md", "documentation_evidence.json", "evidence_manifest.csv")
MAX_EVIDENCE_BYTES = 20 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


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


def checked_path(root, path, *, directory=False):
    path = Path(path)
    require(inside(root, path), "Path lies outside intended repository directory.")
    resolved = path.resolve()
    require(not path.is_symlink() and not any(p.is_symlink() for p in path.parents if inside(root, p)),
            "Symlink paths are not accepted.")
    require(resolved.is_dir() if directory else resolved.is_file(), "Required path is missing.")
    return resolved


def hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_source(root, rel):
    require(isinstance(rel, str) and not Path(rel).is_absolute(), "Invalid source path.")
    path = checked_path(root, root / rel)
    require(path.stat().st_size <= 512 * 1024 * 1024, "Source exceeds safety size limit.")
    require(not any(Path(str(path) + x).exists() for x in ("-wal", "-shm", "-journal")),
            "Source has active SQLite sidecars; close writers before verification.")
    return path


def read_json(path):
    require(0 < path.stat().st_size <= MAX_EVIDENCE_BYTES, "Evidence JSON size invalid.")
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path):
    require(0 < path.stat().st_size <= MAX_EVIDENCE_BYTES, "Evidence CSV size invalid.")
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def same(a, b, tolerance=1e-9):
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(
        a, b, rel_tol=tolerance, abs_tol=tolerance)


def kpis_match(kpis):
    return set(kpis) == set(EXPECTED) and all(
        same(kpis[k], v, 1e-9) if isinstance(v, float) else kpis[k] == v
        for k, v in EXPECTED.items())


def path_link(root, rel):
    return quote(os.path.relpath(root / rel, root / "week-12" / "capstone_review" / "m5_PLACEHOLDER")
                 .replace("\\", "/"), safe="/.")


def evidence_folder(base, path, milestone):
    folder = checked_path(base, path, directory=True)
    require(folder.name.startswith(milestone.lower() + "_"), f"{milestone} evidence folder name invalid.")
    result = {}
    for name in FILES[milestone]:
        p = checked_path(base, folder / name)
        require(0 < p.stat().st_size <= MAX_EVIDENCE_BYTES, f"{milestone} artifact missing/invalid: {name}")
        result[name] = p
    return folder, result


def benchmark_gate(e, files, milestone):
    is_m2 = milestone == "M2"
    ids, modes = (QUERY_IDS, M2_MODES) if is_m2 else (CACHE_IDS, M3_MODES)
    key = "query" if is_m2 else "case"
    samples = read_csv(files["benchmark_samples.csv" if is_m2 else "cache_benchmark_samples.csv"])
    summary_csv = read_csv(files["benchmark_summary.csv" if is_m2 else "cache_benchmark_summary.csv"])
    rounds = e["rounds"]
    require(type(rounds) is int and 3 <= rounds <= 100, f"{milestone} round count invalid.")
    expected = {(q, mode, r) for q in ids for mode in modes for r in range(1, rounds + 1)}
    actual = {(r[key], r["mode"], int(r["round"])) for r in samples}
    require(actual == expected and len(samples) == len(expected), f"{milestone} timed sample grid mismatch.")
    if not is_m2:
        require(all(r["parity"] == "PASS" and r["cache_status"] ==
                    {"uncached": "bypass", "cold_miss": "miss", "warm_hit": "hit"}[r["mode"]]
                    for r in samples), "M3 sample parity/cache status failed.")
    grid = {(q, mode) for q in ids for mode in modes}
    summaries = e["summaries"]
    require({(r[key], r["mode"]) for r in summaries} == grid and len(summaries) == len(grid),
            f"{milestone} summary grid mismatch.")
    csv_rows = {(r[key], r["mode"]): r for r in summary_csv}
    require(set(csv_rows) == grid and len(summary_csv) == len(grid), f"{milestone} summary CSV grid mismatch.")
    medians = {}
    for q, mode in grid:
        vals = sorted(float(r["elapsed_ms"]) for r in samples if r[key] == q and r["mode"] == mode)
        require(all(math.isfinite(x) and x > 0 for x in vals), f"{milestone} invalid measured latency.")
        medians[q, mode] = statistics.median(vals)
        s = next(r for r in summaries if r[key] == q and r["mode"] == mode)
        c = csv_rows[q, mode]
        require(s["parity"] == c["parity"] == "PASS" and s["rounds"] == rounds
                and int(c["rounds"]) == rounds, f"{milestone} parity/rounds failed.")
        for field, value in {"median_ms": statistics.median(vals),
                             "p95_ms": vals[math.ceil(.95 * len(vals)) - 1],
                             "min_ms": vals[0], "max_ms": vals[-1]}.items():
            require(same(s[field], value) and same(float(c[field]), value),
                    f"{milestone} {field} disagrees with samples.")
    base, speed_field = ("sqlite", "speedup_vs_sqlite") if is_m2 else ("uncached", "speedup_vs_uncached")
    for row in summaries:
        q, mode = row[key], row["mode"]
        ratio = medians[q, base] / medians[q, mode]
        require(same(row[speed_field], ratio) and same(float(csv_rows[q, mode][speed_field]), ratio),
                f"{milestone} speedup disagrees with measured medians.")
    return len(samples)


def test_report(rows, expected, n):
    require(len(rows) == n and all(r["status"] == "PASS" for r in rows), "Test report has failure/missing tests.")
    names = [r["test"] for r in rows]
    require(len(set(names)) == n and names == expected, "Test report differs from evidence.")


def verify_chain(root, m4_folder):
    require(Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root,
            "--repo must be the Git repository root.")
    base = checked_path(root, root / "week-12" / "capstone_review", directory=True)
    dirs, files, ev = {}, {}, {}
    dirs["M4"], files["M4"] = evidence_folder(base, m4_folder, "M4")
    ev["M4"] = read_json(files["M4"][FILES["M4"][0]])
    for child, parent, link, hash_key in (
        ("M4", "M3", "m3_evidence", "m3_evidence_sha256"),
        ("M3", "M2", "m2_evidence", "m2_evidence_sha256"),
        ("M2", "M1", "m1_path", "m1_evidence_sha256"),
    ):
        target = root / ev[child][link]
        folder = target if parent == "M1" else target.parent
        dirs[parent], files[parent] = evidence_folder(base, folder, parent)
        first = files[parent][FILES[parent][0]]
        require(parent == "M1" or target.resolve() == first, f"{parent} evidence link invalid.")
        require(hash_file(first) == ev[child][hash_key], f"{parent} evidence SHA-256 mismatch.")
        ev[parent] = read_json(first)

    head = git(root, "rev-parse", "HEAD")
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    require(ev["M1"]["git"]["head"] == head and ev["M1"]["git"]["branch"] == branch,
            "M1 baseline differs from current Git branch/HEAD.")
    for key in ("M2", "M3", "M4"):
        item = ev[key]
        require(item["head"] == head and item["branch"] == branch, f"{key} baseline changed.")
        require(item["source_bytes_unchanged"] is True and kpis_match(item["kpis"]), f"{key} source/KPI gate failed.")
        require(item["source"] == ev["M2"]["source"] and item["source_sha256"] == ev["M2"]["source_sha256"],
                f"{key} source identity mismatch.")
        require(item["duckdb_version"] == ev["M2"]["duckdb_version"], f"{key} DuckDB version differs.")
    source = safe_source(root, ev["M2"]["source"])
    require(hash_file(source) == ev["M2"]["source_sha256"], "Current database hash differs from M2; rerun evidence chain.")

    a, b, c = ev["M2"], ev["M3"], ev["M4"]
    require(a["all_result_parity"] is True and a["query_count"] == 8, "M2 result parity failed.")
    require(b["all_result_parity"] is True and b["query_case_count"] == 10, "M3 result parity failed.")
    m2_count = benchmark_gate(a, files["M2"], "M2")
    m3_count = benchmark_gate(b, files["M3"], "M3")
    require(b["sample_count"] == m3_count, "M3 sample count differs.")
    test_report(read_json(files["M3"]["cache_tests.json"]), b["tests"], 14)
    count = b["rounds"] * 10
    counters = b["measured_counters"]
    for mode, expected_key in (("uncached", "bypasses"), ("cold_miss", "misses"), ("warm_hit", "hits")):
        values = counters[mode]
        require(values["requests"] == count and values[expected_key] == count
                and sum(values[k] for k in ("hits", "misses", "bypasses")) == count,
                "M3 measured counter mismatch.")

    require(c["all_security_tests_pass"] is True, "M4 security tests failed.")
    test_report(read_json(files["M4"]["security_tests.json"]), [r["test"] for r in c["tests"]], 50)
    settings = c["engine_settings"]
    require(settings["access_mode"] == "read_only" and settings["enable_external_access"] is False
            and settings["lock_configuration"] is True and settings["autoload_known_extensions"] is False
            and settings["autoinstall_known_extensions"] is False and settings["temp_directory"] == "",
            "M4 engine hardening evidence failed.")
    events = [json.loads(line) for line in files["M4"]["security_audit.jsonl"].read_text(encoding="utf-8").splitlines() if line]
    require(len(events) == c["audit_count"] and
            sum(x["decision"] == "allow" for x in events) == c["audit_allow"] and
            sum(x["decision"] == "deny" for x in events) == c["audit_deny"] and
            c["audit_allow"] + c["audit_deny"] == len(events), "M4 audit count mismatch.")
    require(all(set(x) == {"event_id", "utc", "decision", "reason", "elapsed_ms", "result_rows"}
                for x in events), "M4 audit schema unexpected; avoid exporting raw logs.")
    scan = read_json(files["M4"]["config_scan.json"])
    require(scan == c["scan"], "M4 configuration scan differs.")
    findings = scan["findings"]
    for finding in findings:
        require(set(finding) == {"path", "line", "kind", "status"} and finding["status"] == "review_required"
                and finding["kind"] in {"potential_embedded_secret", "potential_config_secret", "tracked_sensitive_config_filename"}
                and isinstance(finding["path"], str) and "\n" not in finding["path"]
                and "\r" not in finding["path"] and not Path(finding["path"]).is_absolute()
                and inside(root, root / finding["path"])
                and (finding["line"] is None or type(finding["line"]) is int and finding["line"] > 0),
                "Unexpected redacted finding schema.")

    inventory = []
    for label in ("M1", "M2", "M3", "M4"):
        for name, p in files[label].items():
            inventory.append({"milestone": label, "path": p.relative_to(root).as_posix(),
                              "bytes": p.stat().st_size, "sha256": hash_file(p)})
    require(hash_file(source) == a["source_sha256"], "Source changed during documentation verification.")
    return {"head": head, "branch": branch, "source": source, "dirs": dirs, "events": ev,
            "inventory": inventory, "m2_count": m2_count, "m3_count": m3_count, "findings": findings}


def performance(ctx):
    a, b = ctx["events"]["M2"], ctx["events"]["M3"]
    d = [x["speedup_vs_sqlite"] for x in a["summaries"] if x["mode"] == "duckdb_4t"]
    w = [x["speedup_vs_uncached"] for x in b["summaries"] if x["mode"] == "warm_hit"]
    return {"duckdb_mean_speedup": statistics.mean(d), "duckdb_max_speedup": max(d),
            "warm_mean_speedup": statistics.mean(w), "warm_max_speedup": max(w),
            "duckdb_build_ms": a["build_ms"], "m2_executions": ctx["m2_count"],
            "m3_executions": ctx["m3_count"]}


def fmt_num(number):
    return f"{number:,.2f}" if isinstance(number, float) else f"{number:,}"


def md_cell(value):
    # Only redacted metadata; escape Markdown delimiters and newlines.
    return str(value).replace("|", "&#124;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", " ").replace("\r", " ")


def docs(ctx, root, folder):
    a, b, c = ctx["events"]["M2"], ctx["events"]["M3"], ctx["events"]["M4"]
    arch = ctx["events"]["M1"]
    perf = performance(ctx)
    n = len(ctx["findings"])
    f = "configuration finding" if n == 1 else "configuration findings"
    line = f"{n} potential {f} awaiting human review; not confirmed credential exposure."
    def link(label, filename):
        p = ctx["dirs"][label] / filename
        return quote(os.path.relpath(p, folder).replace("\\", "/"), safe="/.")
    def ref(label, filename):
        return f"[{filename}]({link(label, filename)})"
    # Paths are intentionally relative so the documentation remains portable.
    readme = f"""# MetricLoom — AI Data Analyst Platform | Week 12

**Status:** verified component-level evidence M0–M4; M5 documentation and demo preparation. M6 integrated application and M7 final QA pending. Not a production-certified or deployed system.

## Business objective

Enable retail business analysts to retrieve reliable sales KPIs, explore business trends, and eventually ask natural-language questions without depending on manual SQL for every request. Reuse the internship platform rather than duplicate Weeks 1–11.

## Scope and baseline

- Dataset: Superstore order-line data from `{a['source']}`; SHA-256 verified against M2–M4.
- Branch: `{ctx['branch']}`; baseline commit: `{ctx['head']}`.
- Python: {a['python']}; SQLite: {a['sqlite_version']}; DuckDB: {a['duckdb_version']}; SQLGlot: {c['sqlglot_version']}.
- Week 11 reporting remains deferred and incomplete.
- Security: {line}

## Verified KPIs

| Metric | Value |
|---|---:|
"""
    for key, value in a["kpis"].items():
        readme += f"| {key.replace('_',' ').title()} | {fmt_num(value)} |\n"
    readme += f"""
## Reproducible component-level workflow

Use the existing Windows repository and its virtual environment. No new installation is performed by M5. The M1 inventory lists candidate imports and package versions; it does not prove earlier application routes work.

```cmd
cd /d C:\\Users\\Asus\\cynaris-solutions-internship\\week-12
call ..\\.venv\\Scripts\\activate.bat
python --version
python -m pip show duckdb sqlglot
python -B p74_w12_m5.py --self-test
python -B p74_w12_m5.py --repo .. --m4 {ctx['dirs']['M4'].relative_to(root/'week-12').as_posix()} --demo
```

## Code structure

| File | Responsibility |
|---|---|
| p74_w12_m1.py | Repository inventory and architecture review |
| p74_w12_m2.py | SQLite/DuckDB parity and performance comparison |
| p74_w12_m3.py | Bounded cache, expiration, invalidation and benchmarks |
| p74_w12_m4.py | Restricted SQL gateway, engine settings, security audit |
| p74_w12_m5.py | Evidence validation, documentation and demo briefing |

## Documentation

- [Architecture and integration plan](ARCHITECTURE.md)
- [Performance and actual measurements](PERFORMANCE.md)
- [Security controls and open risks](SECURITY_AND_RISKS.md)
- [Demo runbook](DEMO_RUNBOOK.md)
- [Screenshot checklist](SCREENSHOT_CHECKLIST.md)
- [Weekly report draft](WEEKLY_REPORT_DRAFT.md)
- [Milestone tracker](TRACKER.md)
- [Evidence manifest](evidence_manifest.csv)

Do not present the planned Vanna/Streamlit integration, forecasting or stakeholder reporting as verified Week 12 features until M6/M7 evidence exists. Do not stage or push until the configuration finding is reviewed and unrelated working-tree files are excluded.
"""
    architecture = f"""# Architecture and integration plan

## Verified component architecture (separate executed milestones)

```mermaid
flowchart LR
    A["Superstore SQLite source"] --> B["M2: ephemeral DuckDB snapshot"]
    B --> C["M2: 8-query parity and timings"]
    B --> D["M3: registered analytical query service"]
    D --> E["M3: LRU / TTL cache"]
    A --> F["M4: disposable read-only DuckDB snapshot"]
    F --> G["M4: restricted SQL service"]
    G --> H["M4: redacted audit log"]
    C --> I["M5: evidence-linked reports"]
    E --> I
    H --> I
```

M2/M3 use an ephemeral in-memory analytical projection; M4 builds a separate temporary file and reopens it read-only. They are not yet a single integrated runtime.

## Proposed M6 integration boundary (not yet implemented)

```mermaid
flowchart TD
    U["Local analyst"] --> UI["Streamlit dashboard"]
    UI --> R["Registered KPI / analytics queries"]
    UI --> NL["Natural language assistant candidate"]
    NL --> V["Restricted SQL validation"]
    V --> S["Read-only query gateway"]
    R --> S
    S --> DB["Verified DuckDB analytical snapshot"]
    S --> L["Redacted audit events"]
    R --> K["Approved registered-result cache"]
    K --> S
    S --> UI
```

Cache placement and validation must be implemented so a cache hit never bypasses authorization, source-version checks or the query policy. Shared-user authorization has not been implemented; retain local single-analyst scope.

## M1 candidate evidence

| Candidate component | Source files with static import evidence | Tracked candidates |
|---|---:|---:|
"""
    for component, entries in arch["components"].items():
        architecture += f"| {md_cell(component)} | {len(entries)} | {sum(x['tracked'] for x in entries)} |\n"
    architecture += f"""
These are static candidate counts, not working-service tests. Use {ref('M1','architecture_evidence.json')} to select actual entrypoints. Vanna, Ollama, ChromaDB, earlier Streamlit dashboard features and ML modules need integration smoke tests.

## Data contract

- Order-line fact table; row count is not order count.
- Validate sales and profit sums, quantity sum, distinct order and customer counts.
- AOV uses total revenue divided by distinct orders.
- Avoid summing distinct-order counts across groups when an order can span groups.
- Named, parameterized registered queries are separate from generated SQL.
- Rebuild a verified snapshot when the original database changes.

## M6 acceptance criteria

- Use a verified source and one clearly documented safe query boundary.
- All business KPIs reconcile to the baseline.
- Route any generated SQL through M4 before execution; reject unsupported queries.
- Demonstrate approved caching, source-change refusal and safe rejection.
- Verify the actual application entrypoint, charts and end-to-end UI behavior.
- Independently test any forecasting or natural language functionality selected for integration.
"""
    performance_doc = f"""# Performance evidence

Measured on the user's local internship environment. M2 and M3 are separate experiments; do not multiply their speedup ratios.

## M2 — SQLite versus DuckDB

- {ctx['m2_count']} measured executions; {a['rounds']} rounds/query/mode; {a['warmup_rounds']} warm-ups.
- Snapshot build: {a['build_ms']:.2f} ms, excluded from query timing.
- Arithmetic mean of eight per-query 4-thread speedup ratios: **{perf['duckdb_mean_speedup']:.2f}x**; maximum: **{perf['duckdb_max_speedup']:.2f}x**.
- Full results matched across engines; source bytes unchanged.

| Query | SQLite median (ms) | DuckDB 1t median (ms) | DuckDB 4t median (ms) | 4t speedup | 4t p95 (ms) |
|---|---:|---:|---:|---:|---:|
"""
    aa = {(x["query"], x["mode"]): x for x in a["summaries"]}
    for q in QUERY_IDS:
        x, y, z = [aa[q, m] for m in M2_MODES]
        performance_doc += f"| {q} | {x['median_ms']:.4f} | {y['median_ms']:.4f} | {z['median_ms']:.4f} | {z['speedup_vs_sqlite']:.3f}x | {z['p95_ms']:.4f} |\n"
    performance_doc += f"""
## M3 — Query caching

- {ctx['m3_count']} timed executions; {b['rounds']} rounds/case/mode; 10 cases.
- Arithmetic mean of ten warm-hit versus uncached ratios: **{perf['warm_mean_speedup']:.2f}x**; maximum: **{perf['warm_max_speedup']:.2f}x**.
- LRU entries: {b['policy']['capacity_entries']}; TTL: {b['policy']['ttl_seconds']}s; estimated serialized budget: {b['policy']['estimated_payload_bytes']:,} bytes.
- All {len(b['tests'])} correctness tests passed, including TTL, LRU, source version, parameter and scope isolation.

| Case | Uncached median (ms) | Cold miss median (ms) | Warm hit median (ms) | Warm speedup | Warm p95 (ms) |
|---|---:|---:|---:|---:|---:|
"""
    bb = {(x["case"], x["mode"]): x for x in b["summaries"]}
    for q in CACHE_IDS:
        x, y, z = [bb[q, m] for m in M3_MODES]
        performance_doc += f"| {q} | {x['median_ms']:.4f} | {y['median_ms']:.4f} | {z['median_ms']:.4f} | {z['speedup_vs_uncached']:.3f}x | {z['p95_ms']:.4f} |\n"
    performance_doc += "\n| Mode | Requests | Hits | Misses | Bypasses |\n|---|---:|---:|---:|---:|\n"
    for mode, s in b["measured_counters"].items():
        performance_doc += f"| {mode} | {s['requests']} | {s['hits']} | {s['misses']} | {s['bypasses']} |\n"
    performance_doc += f"""
## Interpretation

The warm benchmark intentionally primes the cache and the cold benchmark intentionally clears it. These controlled rates do not predict real-world traffic. Snapshot build time, warm-up and cache priming are excluded from timings. Results are local, in-process, and not a concurrency or network latency benchmark. A ratio below 1 means slower than baseline.

M5 recalculated medians, p95, min/max and speedups from the CSV samples, checked summary CSV/JSON consistency and validated the test/counter evidence. It did not re-execute SQL.

Evidence: {ref('M2','benchmark_summary.csv')}, {ref('M2','benchmark_samples.csv')}, {ref('M3','cache_benchmark_summary.csv')}, {ref('M3','cache_benchmark_samples.csv')}.
"""
    security = f"""# Security controls and open risks

**M4 executed successfully:** {len(c['tests'])} security tests passed; {c['audit_count']} audit events ({c['audit_allow']} allowed, {c['audit_deny']} denied). Source SHA-256 unchanged.

| Engine control | Verified setting |
|---|---|
| Access mode | {c['engine_settings']['access_mode']} |
| External access | {c['engine_settings']['enable_external_access']} |
| Lock configuration | {c['engine_settings']['lock_configuration']} |
| Auto-install extensions | {c['engine_settings']['autoinstall_known_extensions']} |
| Auto-load extensions | {c['engine_settings']['autoload_known_extensions']} |
| Threads | {c['engine_settings']['threads']} |
| Memory setting | {c['engine_settings']['memory_limit']} |

SQL validation uses a restrictive single-SELECT AST policy, positional parameters, explicit table/column restrictions, output limits and redacted audit metadata. The interrupt test used a simulated engine and is best effort, not hard process isolation.

## Open configuration review

The heuristic scan examined {c['scan']['counts']['scanned']} tracked candidate source/config files with {c['scan']['counts']['unparsed']} unparsed. {line}
"""
    security += "\n| Redacted path | Line | Finding type | Status |\n|---|---:|---|---|\n"
    if n:
        for item in ctx["findings"]:
            security += f"| {md_cell(item['path'])} | {item['line'] if item['line'] is not None else '—'} | {md_cell(item['kind'])} | Review required |\n"
    else:
        security += "| None in this scoped scan | — | — | No finding; not a clean bill of security |\n"
    security += f"""
**Action:** inspect the indicated locations locally in your editor. Do not copy secret values into chat, screenshots, logs or Git. If a real credential is exposed, revoke/rotate it, replace hard-coded values with environment-based configuration and review where it may have been committed; if a false positive, document why. Re-run and review an appropriate scan before submission. Do not automatically modify older files. A finding blocks unqualified security or release claims until resolved.

## Residual risk register

| Risk | Owner action | Gate |
|---|---|---|
| Configuration finding review | Human-confirm false positive or remediate and revalidate | M7/M8 release |
| Old app routes may bypass gateway | Integrate M4 with final app; verify direct and rejected queries | M6/M7 |
| No real multi-user authorization | Single local analyst only; do not deploy to untrusted users | Scope limitation |
| Best-effort resource control | No hard process sandbox; test bounded workload | M7 / deployment decision |
| Static secret scan incomplete | Tracked subset only; review untracked files/history/dependencies before sharing | M7/M8 |
| Dirty worktree and divergent remote | Inspect branches and stage only reviewed Week 12 files | M8 |
| Week 11 incomplete | Check internship portal prerequisites separately | M8 |

Evidence: {ref('M4','security_tests.json')}, {ref('M4','config_scan.json')}, {ref('M4','security_review.md')}.
"""
    m4_arg = ctx["dirs"]["M4"].relative_to(root/"week-12").as_posix()
    demo = f"""# Demo runbook — component evidence now, integrated demo in M6

## Preparation

1. Activate the existing Python venv; close any application writing the SQLite source.
2. Verify source hash and M1–M4 evidence using the M5 briefing command below.
3. Open README, architecture, performance and security reports. Keep the configuration findings private.
4. Do not show claims of production deployment, business impact measured in money, or a completed AI UI without evidence.

## 5–7 minute current component-level demonstration

| Time | Show | What to explain |
|---|---|---|
| 0:00–0:45 | README and verified KPIs | Business problem, order-line dataset and distinct-order KPI |
| 0:45–1:30 | Architecture diagram | M2/M3 snapshot and separate M4 read-only gateway; M6 planned |
| 1:30–2:30 | M2 performance table | 8 queries, result parity, actual measured speedup, snapshot build excluded |
| 2:30–3:30 | M3 cache report | Cold misses, warm hits, LRU, TTL; controlled hit rate |
| 3:30–4:45 | M4 test report | Allowed versus denied requests, read-only settings, one or more open findings if present |
| 4:45–5:30 | M5 briefing and tracker | Confirm evidence and next integration gates |

```cmd
cd /d C:\\Users\\Asus\\cynaris-solutions-internship\\week-12
call ..\\.venv\\Scripts\\activate.bat
python -B p74_w12_m5.py --repo .. --m4 {m4_arg} --demo
```

The briefing is a live evidence verification, not live execution of all business queries. For an optional actual policy regression demonstration run:

```cmd
python -B p74_w12_m4.py --self-test
```

That self-test uses temporary fixture data; call it a fixture test, not the Superstore benchmark.

## Questions to demonstrate after M6 integration

- What is total sales revenue and profit? (verified baseline in README)
- Which region contributes most revenue? (verify the result from the integrated query)
- Which category is most profitable? (verify the result from the integrated query)
- How do monthly sales change? (verify the returned trend/chart)
- Which region has loss-making transactions? (verify the returned aggregates)

Only the baseline KPI values have been explicitly reported here; do not invent ranked answers. Demonstrate an invalid/unsafe query being rejected through the integrated gateway, and a repeated registered request obtaining a cache hit. Record actual screenshots only after successful execution.

## M6/M7 final demo checklist (not yet completed)

- [ ] Actual launch command and reproducible setup verified.
- [ ] Dashboard renders the correct KPI values and at least one business visualization.
- [ ] Approved natural language flow tested if included; failures handled without arbitrary SQL fallback.
- [ ] Repeated registered request has result parity and cache evidence.
- [ ] Disallowed request rejected without DB mutation.
- [ ] Optional forecasting/EDA modules independently checked if presented.
- [ ] Configuration review resolved; release evidence reviewed.
"""
    screenshots = """# Screenshot checklist — capture genuine evidence

Use Windows Snipping Tool or Win+Shift+S. Save clear terminal/application screenshots; crop usernames, private paths or credentials when unnecessary. Do not stage screenshots containing secrets, raw customer identifiers, personal data, or misleading claims.

| Suggested filename | Evidence | Status |
|---|---|---|
| W12D1_01_architecture_review.png | Actual M1 terminal output / architecture document | Pending capture |
| W12D2_01_duckdb_benchmarks.png | M2 real benchmark results | Pending capture |
| W12D2_02_cache_benchmarks.png | M3 real latency and parity results | Pending capture |
| W12D3_01_security_test_results.png | M4 actual security test pass counts, no config values | Pending capture |
| W12D4_01_documentation_bundle.png | M5 actual output tree and verification | Pending capture |
| W12D4_02_demo_briefing.png | M5 actual terminal briefing | Pending capture |
| W12D5_01_integrated_dashboard.png | Verified M6/M7 app UI | Blocked until integration |
| W12D5_02_safe_query_demo.png | Verified integrated allow/deny test | Blocked until integration |

No screenshots are generated or claimed by this script. Suggested local destination: week-12/screenshots/ after reviewing existing directories. File naming is a plan, not evidence of completion.
"""
    weekly = f"""# Weekly internship report — working draft (not ready for final submission)

## What I learned

I reviewed the existing analytics architecture, created an ephemeral DuckDB analytical projection, measured SQLite/DuckDB query latency, implemented bounded LRU/TTL caching and tested a restricted read-only SQL gateway. I then prepared evidence-linked documentation and a component-level demonstration runbook.

## Implementations completed at component level

- M1: static repository and architecture inventory; earlier integration remains to be verified.
- M2: eight-query parity across SQLite and DuckDB, {ctx['m2_count']} timed executions; mean four-thread speedup {perf['duckdb_mean_speedup']:.2f}x.
- M3: ten benchmark cases, {ctx['m3_count']} measured executions, 14 correctness tests; mean controlled warm-hit speedup {perf['warm_mean_speedup']:.2f}x.
- M4: 50 security tests, {c['audit_deny']} denied audit requests, engine hardening and unchanged source bytes.
- M5: documentation bundle and demo briefing generated; user verification pending.

## Challenges and limitations

Snapshot construction took {a['build_ms']/1000:.2f} seconds in M2. Reuse the snapshot for repeated analytics rather than rebuild per query. Warm cache latency does not represent real traffic. M4 scoped tests do not certify production security. {line} Week 11 remains unfinished.

## Pending work before portal submission

M6 platform integration and M7 final QA, actual screenshots, configuration review, scoped GitHub commit/push and portal prerequisites. Add the verified working application launch instructions and real demo results before submitting.
"""
    track = ["# Week 12 master tracker", "", f"M4 scoped tests verified. {line}", "",
             "| ID | Work | Status |", "|---|---|---|"]
    for key, title in TRACKER:
        status = ("Execution evidence verified" if key in {"M0", "M1", "M2", "M3"} else
                  "Tests verified; configuration review open" if key == "M4" else
                  "Documentation generated; user review pending" if key == "M5" else "Pending")
        track.append(f"| {key} | {title} | {status} |")
    track += ["", "Week 11 deferred, not complete. No release, push or portal submission claimed."]
    return {"README.md": readme, "ARCHITECTURE.md": architecture, "PERFORMANCE.md": performance_doc,
            "SECURITY_AND_RISKS.md": security, "DEMO_RUNBOOK.md": demo,
            "SCREENSHOT_CHECKLIST.md": screenshots, "WEEKLY_REPORT_DRAFT.md": weekly,
            "TRACKER.md": "\n".join(track) + "\n"}


def recheck_inputs(ctx, root):
    for row in ctx["inventory"]:
        p = checked_path(root, root / row["path"])
        require(p.stat().st_size == row["bytes"] and hash_file(p) == row["sha256"],
                "Previous evidence changed; discard this M5 bundle.")
    source = safe_source(root, ctx["events"]["M2"]["source"])
    require(hash_file(source) == ctx["events"]["M2"]["source_sha256"], "Source changed; discard M5.")


def write_bundle(root, ctx):
    base = checked_path(root, root / "week-12" / "capstone_review", directory=True)
    out = Path(tempfile.mkdtemp(prefix="m5_", dir=base))
    pages = docs(ctx, root, out)
    for name, content in pages.items():
        (out / name).write_text(content, encoding="utf-8")
    with (out / "evidence_manifest.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("milestone", "path", "bytes", "sha256"))
        writer.writeheader()
        writer.writerows(ctx["inventory"])
    # Check all generated relative Markdown links, including prior milestone evidence.
    link_count = 0
    for page in pages:
        content = (out / page).read_text(encoding="utf-8")
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", content):
            p = out / unquote(target)
            require(inside(root, p) and p.is_file(), f"Broken documentation link in {page}.")
            link_count += 1
    recheck_inputs(ctx, root)
    evidence = {"generated_utc": datetime.now(timezone.utc).isoformat(), "branch": ctx["branch"],
                "head": ctx["head"], "source": ctx["events"]["M2"]["source"],
                "source_sha256": ctx["events"]["M2"]["source_sha256"], "source_bytes_unchanged": True,
                "kpis": ctx["events"]["M2"]["kpis"], "prior_evidence_files": len(ctx["inventory"]),
                "prior_evidence_unchanged": True, "evidence_chain_verified": True, "performance": performance(ctx),
                "m3_tests": len(ctx["events"]["M3"]["tests"]), "m4_tests": len(ctx["events"]["M4"]["tests"]),
                "configuration_findings_open": len(ctx["findings"]), "relative_links_verified": link_count,
                "document_count": len(pages), "artifact_count": len(OUTPUTS),
                "screenshots_captured": 0, "integration_complete": False, "release_ready": False,
                "status": "documentation_generated_user_verification_pending"}
    (out / "documentation_evidence.json").write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    require({p.name for p in out.iterdir() if p.is_file() and p.stat().st_size} == set(OUTPUTS),
            "M5 output incomplete.")
    require(len(read_csv(out / "evidence_manifest.csv")) == len(ctx["inventory"]), "Manifest row count mismatch.")
    return out, evidence


def demo_print(ctx):
    a, b, c = (ctx["events"][k] for k in ("M2", "M3", "M4"))
    p = performance(ctx)
    print("METRICLOOM | VERIFIED COMPONENT EVIDENCE BRIEFING")
    for key, value in a["kpis"].items():
        print(f"  {key}: {fmt_num(value)}")
    print(f"M2: {a['query_count']} queries | {p['m2_executions']} timed executions | mean 4t speedup {p['duckdb_mean_speedup']:.2f}x")
    print(f"M3: {len(b['tests'])} tests | {p['m3_executions']} timed executions | mean controlled warm speedup {p['warm_mean_speedup']:.2f}x")
    print(f"M4: {len(c['tests'])} security tests | {c['audit_allow']} allowed / {c['audit_deny']} denied audit events")
    print(f"Open configuration findings: {len(ctx['findings'])} (redacted metadata only; review locally)")
    for item in ctx["findings"]:
        print("  Review:", json.dumps(item, ensure_ascii=False))
    print("M6 integration / M7 final QA / M8 submission: PENDING")
    print("Briefing verifies saved evidence and source hash, not live integrated application execution.")


def write_fixture_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fixture_benchmark(folder, is_m2):
    ids, modes = (QUERY_IDS, M2_MODES) if is_m2 else (CACHE_IDS, M3_MODES)
    key, ratio_key = ("query", "speedup_vs_sqlite") if is_m2 else ("case", "speedup_vs_uncached")
    samples, summaries = [], []
    for q in ids:
        for i, mode in enumerate(modes):
            val = [12., 6., 3.][i]
            for r in range(1, 4):
                row = {key: q, "mode": mode, "round": r, "elapsed_ms": val, "result_rows": 1}
                if not is_m2:
                    row.update(parity="PASS", cache_status=["bypass", "miss", "hit"][i])
                samples.append(row)
            summaries.append({key: q, "mode": mode, "rounds": 3, "median_ms": val, "p95_ms": val,
                              "min_ms": val, "max_ms": val, ratio_key: 12 / val, "parity": "PASS"})
    prefix = "benchmark" if is_m2 else "cache_benchmark"
    write_fixture_csv(folder / (prefix + "_samples.csv"), samples)
    write_fixture_csv(folder / (prefix + "_summary.csv"), summaries)
    return summaries


def self_test():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "--allow-empty", "-qm", "fixture")
        head, branch = git(root, "rev-parse", "HEAD"), git(root, "rev-parse", "--abbrev-ref", "HEAD")
        source = root / "database" / "fixture.db"
        source.parent.mkdir()
        source.write_bytes(b"synthetic source bytes for documentation test")
        base = root / "week-12" / "capstone_review"
        folders = {}
        for label, names in FILES.items():
            folder = base / (label.lower() + "_fixture")
            folder.mkdir(parents=True)
            folders[label] = folder
            for name in names:
                (folder / name).write_text("fixture", encoding="utf-8")
        def save(label, obj):
            p = folders[label] / FILES[label][0]
            p.write_text(json.dumps(obj), encoding="utf-8")
            return p
        m1 = save("M1", {"git": {"head": head, "branch": branch},
                         "components": {"Static fixture": [{"tracked": True}]}})
        common = {"head": head, "branch": branch, "source": "database/fixture.db",
                  "source_sha256": hash_file(source), "source_bytes_unchanged": True,
                  "kpis": EXPECTED, "duckdb_version": "2.0.1"}
        m2 = save("M2", {**common, "m1_path": folders["M1"].relative_to(root).as_posix(),
                         "m1_evidence_sha256": hash_file(m1), "all_result_parity": True, "query_count": 8,
                         "rounds": 3, "warmup_rounds": 2, "python": "3.11.9", "sqlite_version": "3.45.1",
                         "build_ms": 12000, "summaries": fixture_benchmark(folders["M2"], True)})
        tests = [f"fixture cache test {i}" for i in range(14)]
        (folders["M3"] / "cache_tests.json").write_text(json.dumps([{"test": x, "status": "PASS"} for x in tests]))
        counters = {mode: {"requests": 30, "hits": 30 if mode == "warm_hit" else 0,
                           "misses": 30 if mode == "cold_miss" else 0,
                           "bypasses": 30 if mode == "uncached" else 0} for mode in M3_MODES}
        m3 = save("M3", {**common, "m2_evidence": m2.relative_to(root).as_posix(),
                         "m2_evidence_sha256": hash_file(m2), "all_result_parity": True,
                         "query_case_count": 10, "sample_count": 90, "rounds": 3, "tests": tests,
                         "summaries": fixture_benchmark(folders["M3"], False), "measured_counters": counters,
                         "policy": {"capacity_entries": 32, "ttl_seconds": 120.0, "estimated_payload_bytes": 2097152}})
        scan = {"counts": {"scanned": 303, "unparsed": 0}, "findings": [
            {"path": "week-06/fixture.py", "line": 7, "kind": "potential_embedded_secret", "status": "review_required"}]}
        (folders["M4"] / "config_scan.json").write_text(json.dumps(scan), encoding="utf-8")
        rows = [{"test": "fixture security test " + str(i), "status": "PASS"} for i in range(50)]
        (folders["M4"] / "security_tests.json").write_text(json.dumps(rows), encoding="utf-8")
        events = [{"event_id": str(i), "utc": "fixture", "decision": "allow" if i < 11 else "deny",
                   "reason": "fixture", "elapsed_ms": 1, "result_rows": None} for i in range(45)]
        (folders["M4"] / "security_audit.jsonl").write_text("".join(json.dumps(e)+"\n" for e in events))
        save("M4", {**common, "m3_evidence": m3.relative_to(root).as_posix(), "m3_evidence_sha256": hash_file(m3),
                    "sqlglot_version": "30.40.0", "all_security_tests_pass": True, "tests": rows,
                    "scan": scan, "audit_count": 45, "audit_allow": 11, "audit_deny": 34,
                    "engine_settings": {"access_mode": "read_only", "enable_external_access": False,
                                        "lock_configuration": True, "autoload_known_extensions": False,
                                        "autoinstall_known_extensions": False, "temp_directory": "",
                                        "threads": 2, "memory_limit": "244.1 MiB"}})
        ctx = verify_chain(root, folders["M4"])
        out, e = write_bundle(root, ctx)
        require(e["prior_evidence_files"] == 22 and e["configuration_findings_open"] == 1
                and e["artifact_count"] == 10 and not e["release_ready"], "Fixture output assertion failed.")
        require("Review required" in (out / "SECURITY_AND_RISKS.md").read_text(encoding="utf-8"), "Open risk lost.")
        # Tampered predecessor is rejected; no need to regenerate earlier files.
        original = m2.read_bytes()
        m2.write_bytes(original + b" ")
        try:
            verify_chain(root, folders["M4"])
        except RuntimeError as exc:
            require("SHA-256 mismatch" in str(exc), "Wrong tamper error.")
        else:
            raise RuntimeError("Tampered evidence was accepted.")
        m2.write_bytes(original)
        samples = folders["M2"] / "benchmark_samples.csv"
        old = samples.read_text()
        samples.write_text(old.replace(",12.0,", ",999.0,", 1))
        try:
            verify_chain(root, folders["M4"])
        except RuntimeError as exc:
            require("disagrees" in str(exc), "Wrong sample tamper error.")
        else:
            raise RuntimeError("Tampered timing sample was accepted.")
        samples.write_text(old)
        source.write_bytes(b"changed source")
        try:
            verify_chain(root, folders["M4"])
        except RuntimeError as exc:
            require("database hash differs" in str(exc), "Wrong source tamper error.")
        else:
            raise RuntimeError("Changed source accepted.")
    print("SELF-TEST PASS: synthetic evidence chain, benchmark recalculation, redacted open finding, 10 outputs, links, predecessor/sample/source tamper rejection.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd().parent)
    parser.add_argument("--m4", type=Path, default=Path("capstone_review/m4_ns1gr_mq"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
            return 0
        root = args.repo.resolve()
        ctx = verify_chain(root, args.m4.resolve())
        print("M1–M4 EVIDENCE CHAIN PASS | source SHA-256 verified", flush=True)
        print("BENCHMARK RECALCULATION PASS | summary CSV/JSON parity", flush=True)
        demo_print(ctx)
        if args.demo:
            recheck_inputs(ctx, root)
            return 0
        out, e = write_bundle(root, ctx)
        print(f"PRIOR EVIDENCE VERIFIED: {e['prior_evidence_files']} files unchanged")
        print(f"LINKS VERIFIED: {e['relative_links_verified']}")
        print(f"ARTIFACTS VERIFIED: {e['artifact_count']} non-empty files")
        print(f"Evidence directory: {out}")
        print("M5: DOCUMENTATION GENERATED — USER VERIFICATION PENDING")
        print("No Git changes or source writes; M6 integration and release readiness pending.")
        return 0
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"FAILED [{type(exc).__name__}]: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
