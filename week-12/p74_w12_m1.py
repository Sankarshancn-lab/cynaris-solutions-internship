#!/usr/bin/env python3
"""P74 Week 12 M1: safe repository preflight + production architecture review.
Python 3.11+, standard library only. No package installation, network access,
source execution, Git staging, commits, branch changes, or existing-file edits.
"""
from __future__ import annotations

import argparse
import ast
import importlib.metadata as metadata
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

PACKAGES = (
    "pandas", "numpy", "duckdb", "polars", "vanna", "chromadb", "ollama",
    "sqlglot", "streamlit", "plotly", "mlflow", "statsmodels", "prophet",
    "scikit-learn", "fastapi", "apache-superset", "python-pptx", "pytest", "ruff",
)
SIGNALS = {
    "Data ingestion / processing": {"pandas", "polars", "csv"},
    "Analytical database": {"duckdb", "sqlite3"},
    "NL-to-SQL / retrieval": {"vanna", "chromadb", "ollama"},
    "SQL validation": {"sqlglot"},
    "Dashboard / presentation": {"streamlit", "plotly", "superset", "pptx"},
    "API": {"fastapi", "flask"},
    "ML tracking": {"mlflow"},
    "Forecasting / anomaly detection": {"statsmodels", "prophet", "sklearn"},
    "Tests": {"pytest", "unittest"},
}
WEEKS = re.compile(r"^week-(0[1-9]|1[0-2])(?:-|$)", re.I)
SECRET = re.compile(r"(^|[._-])(secret[s]?|credential[s]?|password[s]?|token[s]?|private[_-]?key)([._-]|$)", re.I)
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache",
             "node_modules", "mlruns", "mlartifacts", "chroma", "site-packages",
             "reports", "exports", "screenshots", "capstone_review", "build", "dist"}
DB_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".duckdb"}
TRACKER = [
    ("M0", "Repository and Week 11 dependency preflight"),
    ("M1", "Production architecture review"),
    ("M2", "DuckDB performance optimization and query caching"),
    ("M3", "Security audit and remediation"),
    ("M4", "Final documentation and demo preparation"),
    ("M5", "Full platform integration and demonstration"),
    ("M6", "Quality assurance and evidence verification"),
    ("M7", "Scoped GitHub submission"),
    ("M8", "Internship portal weekly report"),
]

def git(root: Path, *args: str) -> str:
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          encoding="utf-8", errors="replace", timeout=30, env=env)
    if proc.returncode:
        raise RuntimeError(f"Git {args[0]} failed ({proc.returncode}).")
    return proc.stdout.rstrip("\n")

def safe_name(path: Path) -> bool:
    return not any(p.lower() == ".env" or p.lower().startswith(".env.")
                   or SECRET.search(p) or p.lower() in SKIP_DIRS
                   for p in path.parts)

def inside(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False

def week_num(rel: Path) -> int | None:
    match = WEEKS.match(rel.parts[0]) if rel.parts else None
    return int(match.group(1)) if match else None

def discover(root: Path):
    """Only inspect expected project roots; never follow symlinks."""
    bases = [p for p in sorted(root.iterdir()) if p.is_dir() and not p.is_symlink()
             and inside(root, p) and (WEEKS.match(p.name)
             or p.name in {"shared", "data", "database", "docs"})]
    paths = []
    for base in bases:
        for parent, dirs, names in os.walk(base, followlinks=False):
            folder = Path(parent)
            dirs[:] = sorted(d for d in dirs if safe_name(Path(d))
                             and not (folder / d).is_symlink()
                             and inside(root, folder / d))
            for name in sorted(names):
                p = folder / name
                if p.is_symlink() or not inside(root, p):
                    continue
                if safe_name(p.relative_to(root)) and p.is_file():
                    paths.append(p)
    return paths

def source_imports(path: Path) -> set[str]:
    if path.stat().st_size > 512_000:
        raise ValueError("source exceeds scan size limit")
    tree = ast.parse(path.read_bytes(), filename=path.name)
    result = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            result.update(n.name.partition(".")[0] for n in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            result.add(node.module.partition(".")[0])
    return result

def sqlite_probe(path: Path):
    # URI mode=ro prevents creation or writes. No rows or credentials are exported.
    try:
        with path.open("rb") as f:
            if f.read(16) != b"SQLite format 3\x00":
                return {"status": "not_sqlite"}
        # Skip databases with sidecars: read-only WAL access can require shared memory.
        if any(Path(str(path) + ext).exists() for ext in ("-wal", "-shm", "-journal")):
            return {"status": "deferred_active_or_unclean_database"}
        conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1",
                               uri=True, timeout=2)
        try:
            conn.execute("PRAGMA query_only=ON")
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            # Only report counts and whether the known business table exists.
            return {"status": "schema_read_ok", "table_count": len(tables),
                    "order_items_present": "order_items" in tables}
        finally:
            conn.close()
    except (OSError, sqlite3.Error) as exc:
        return {"status": "probe_failed", "error_type": type(exc).__name__}

def snapshot(root: Path):
    actual = Path(git(root, "rev-parse", "--show-toplevel")).resolve()
    if actual != root:
        raise RuntimeError("--repo must be the Git repository root.")
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    head = git(root, "rev-parse", "HEAD")
    status = git(root, "status", "--porcelain=v1", "--untracked-files=all")
    # Only counts are exported from status; untracked names might contain secrets.
    counts = Counter()
    for line in status.splitlines():
        counts["untracked" if line.startswith("??") else "tracked_changes"] += 1
    week11 = git(root, "status", "--porcelain=v1", "--untracked-files=all", "--", "week-11")
    upstream = None
    try:
        upstream = git(root, "rev-parse", "--abbrev-ref", "@{upstream}")
        local_ahead, local_behind = map(int, git(
            root, "rev-list", "--left-right", "--count", "HEAD...@{upstream}").split())
    except RuntimeError:
        local_ahead = local_behind = None
    return {"branch": branch, "head": head, "dirty_counts": dict(counts),
            "week11_pending_entries": len(week11.splitlines()),
            "cached_upstream": upstream, "cached_ahead": local_ahead,
            "cached_behind": local_behind,
            "note": "Local Git snapshot only; remote freshness not verified."}

def inspect(root: Path):
    before = snapshot(root)
    paths = discover(root)
    try:
        tracked = set(git(root, "-c", "core.quotepath=false", "ls-files", "-z").split("\x00"))
    except RuntimeError:
        tracked = set()
    weeks = {f"{i:02d}": {"files": 0, "python": 0, "tracked_files": 0}
             for i in range(1, 13)}
    components = {key: [] for key in SIGNALS}
    source_issues = []
    databases = []
    for path in paths:
        rel = path.relative_to(root)
        name = rel.as_posix()
        n = week_num(rel)
        if n:
            bucket = weeks[f"{n:02d}"]
            bucket["files"] += 1
            bucket["tracked_files"] += int(name in tracked)
            bucket["python"] += int(path.suffix.lower() == ".py")
        # Deferred Week 11 is inventoried by count only; do not depend on it.
        if n in (11, 12):
            continue
        if path.suffix.lower() == ".py":
            try:
                imports = source_imports(path)
                for component, targets in SIGNALS.items():
                    if imports & targets:
                        components[component].append({"path": name,
                            "tracked": name in tracked,
                            "imports": sorted(imports & targets)})
            except (OSError, SyntaxError, ValueError, UnicodeError) as exc:
                source_issues.append({"path": name, "type": type(exc).__name__})
        elif path.suffix.lower() in DB_SUFFIXES:
            row = {"path": name, "kind": path.suffix.lower(),
                   "size_bytes": path.stat().st_size}
            row["probe"] = ({"status": "deferred_to_m2"} if path.suffix.lower() == ".duckdb"
                            else sqlite_probe(path))
            databases.append(row)
    versions = {}
    for package in PACKAGES:
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
    return {"generated_utc": datetime.now(timezone.utc).isoformat(),
            "python": sys.version.split()[0], "git": before,
            "weeks": weeks, "components": components, "databases": databases,
            "source_scan_issues": source_issues, "package_versions": versions,
            "limitations": ["Static imports indicate candidate components, not working integration.",
                            "Week 11 is deferred and excluded from component scans.",
                            "Week 12 existing content is inventoried, not changed.",
                            "No source files executed or database records exported.",
                            "DuckDB runtime, security and performance tests are later milestones."]}

def render_report(evidence: dict) -> str:
    g = evidence["git"]
    lines = ["# P74 — Week 12 Day 1 | Production Architecture Review", "",
             "## Scope and baseline", "",
             f"- Branch: `{g['branch']}`", f"- Commit: `{g['head']}`",
             f"- Working-tree status counts: {g['dirty_counts']}",
             f"- Week 11 pending entries: {g['week11_pending_entries']}",
             "- Week 11 stakeholder reporting is deferred; it is not declared complete.",
             "- Local baseline only; upstream freshness and portal submission prerequisites are unverified.",
             "", "## Repository inventory", "",
             "| Week | Files inspected | Python files | Tracked files |", "|---|---:|---:|---:|"]
    for week, row in evidence["weeks"].items():
        lines.append(f"| {week} | {row['files']} | {row['python']} | {row['tracked_files']} |")
    lines.extend(["", "## Existing component evidence", "",
                  "Evidence is inferred from static imports in Weeks 1–10 and shared project roots.",
                  "An import is not proof that a service is working.", "",
                  "| Candidate component | Source files | Tracked source files | Status |",
                  "|---|---:|---:|---|"])
    for component, rows in evidence["components"].items():
        status = "Static evidence found" if rows else "Not located"
        lines.append(f"| {component} | {len(rows)} | {sum(x['tracked'] for x in rows)} | {status} |")
    lines.extend(["", "## Proposed target architecture (not a verified deployment)", "",
        "~~~mermaid", "flowchart TD", '  U["Business analyst"] --> UI["Streamlit analytics UI"]',
        '  UI --> S["Service / query orchestration"]', '  S --> NL["Vanna + local LLM + retrieval"]',
        '  NL --> V["SQL validation & read-only enforcement"]',
        '  S --> V', '  V --> C["Version-aware query cache"]',
        '  C -->|Miss| DB["DuckDB analytical store"]',
        '  DB --> C', '  C --> S', '  D["Validated business dataset"] --> DB',
        '  S --> A["Charts, KPIs, forecasts and reports"]', '  A --> UI',
        '  S --> O["Audit logs and health checks"]', "~~~", "",
        "## Proposed boundaries and integration decisions", "",
        "- Select one verified data source and preserve KPI definitions.",
        "- Reuse committed modules where tests confirm suitability.",
        "- Keep the analytical engine read-only for generated queries.",
        "- Cache only validated query results; include source identity, query and parameters in keys.",
        "- Never cache or log credentials; isolate cached results by access scope if roles are added.",
        "- Treat Week 11 Superset, Metabase and PPTX reporting as optional until the capstone rubric requires them.",
        "- Keep the unfinished Week 11 directory and unrelated working-tree changes untouched.",
        "", "## Database inventory", "",
        "| Type | Size (bytes) | Probe |", "|---|---:|---|"])
    for db in evidence["databases"]:
        lines.append(f"| {db['kind']} | {db['size_bytes']} | {db['probe']['status']} |")
    if not evidence["databases"]:
        lines.append("| — | — | No candidate located |")
    lines.extend(["", "## Risks and next actions", "",
        "| Risk / unknown | Action | Milestone |",
        "|---|---|---|",
        "| Dirty worktree and stale remote knowledge | Verify branch and stage only Week 12 files | M0/M7 |",
        "| Static discovery does not prove integration | Select actual entrypoints and run smoke tests | M2/M5 |",
        "| Database or schema mismatch | Reconcile source and validate business totals | M2 |",
        "| Stale cache / unauthorized data | Test invalidation, read-only constraints and access boundaries | M2/M3 |",
        "| Unsafe model-generated SQL | Validate parsed statements before execution and test rejection | M3 |",
        "| Week 11 outputs not verified | Defer unless required for full demo; document gap | M4/M5 |",
        "| Deployment not proven | Run end-to-end local demonstration and record evidence | M5/M6 |",
        "", "## Acceptance criteria and limitations", "",
        "- Review component paths in architecture_evidence.json and confirm the intended app and database.",
        "- Capture actual execution evidence; this report does not certify production readiness.",
        "- Resolve portal prerequisites separately if submission requires all earlier weeks.",
        "- No Git operations that alter repository state were performed.",
        f"- Source scan issues: {len(evidence['source_scan_issues'])}; see evidence JSON.",
        "", "## Remaining milestones", "",
        "M2 optimization → M3 security → M4 documentation → M5 demo → M6 QA → M7 submission → M8 portal.", ""])
    return "\n".join(lines)

def render_tracker() -> str:
    lines = ["# Week 12 Capstone Tracker", "",
             "Week 11: Deferred, incomplete; preserved.", "",
             "| ID | Milestone | Status |", "|---|---|---|"]
    for key, label in TRACKER:
        state = ("Evidence generated — user verification pending" if key in {"M0", "M1"}
                 else "Pending")
        lines.append(f"| {key} | {label} | {state} |")
    return "\n".join(lines) + "\n"

def write_run(root: Path, evidence: dict) -> Path:
    base = root / "week-12" / "capstone_review"
    if not inside(root, base) or any(p.is_symlink() for p in (base.parent, base)):
        raise RuntimeError("Refusing to write outside the repository or through a symlink.")
    base.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="m1_", dir=base))
    (run / "architecture_evidence.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (run / "architecture_review.md").write_text(render_report(evidence), encoding="utf-8")
    (run / "TRACKER.md").write_text(render_tracker(), encoding="utf-8")
    (run / "README.md").write_text(
        "# M1 evidence bundle\n\n"
        "Review architecture_review.md and architecture_evidence.json. "
        "TRACKER.md records preliminary status. Save a real terminal screenshot "
        "and confirm actual entrypoints before proceeding. Do not stage unrelated files.\n",
        encoding="utf-8")
    for filename in ("architecture_evidence.json", "architecture_review.md", "TRACKER.md", "README.md"):
        if not (run / filename).is_file() or not (run / filename).stat().st_size:
            raise RuntimeError(f"Artifact missing: {filename}")
    return run

def self_test() -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / "week-06").mkdir()
        (root / "week-11").mkdir()
        (root / "week-12").mkdir()
        src = root / "week-06" / "app.py"
        src.write_text("import duckdb\nimport streamlit\nraise RuntimeError('not executed')\n", encoding="utf-8")
        deferred = root / "week-11" / "unfinished.py"
        deferred.write_text("import pptx\n", encoding="utf-8")
        (root / "week-06" / ".env").write_text("SECRET=fixture", encoding="utf-8")
        db = root / "week-06" / "fixture.db"
        with sqlite3.connect(db) as conn:
            conn.execute("CREATE TABLE order_items (id INTEGER)")
        conn.close()
        git(root, "add", "week-06/app.py")
        git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-qm", "fixture")
        baseline = src.read_bytes(), deferred.read_bytes(), db.read_bytes()
        evidence = inspect(root)
        assert evidence["weeks"]["11"]["python"] == 1
        assert evidence["components"]["Analytical database"][0]["tracked"]
        assert all("pptx" not in row["imports"]
                   for rows in evidence["components"].values() for row in rows)
        assert evidence["databases"][0]["probe"]["order_items_present"]
        assert "SECRET=fixture" not in json.dumps(evidence)
        run = write_run(root, evidence)
        assert json.loads((run / "architecture_evidence.json").read_text(encoding="utf-8"))["git"]["head"]
        assert baseline == (src.read_bytes(), deferred.read_bytes(), db.read_bytes())
        assert write_run(root, evidence) != run
        assert "Deferred" in (run / "TRACKER.md").read_text(encoding="utf-8")
    print("SELF-TEST PASS: static discovery, read-only SQLite, Week 11 exclusion, preservation, artifacts and rerun safety.")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
            return 0
        root = args.repo.resolve()
        print("P74 WEEK 12 | M0 PREFLIGHT + M1 ARCHITECTURE REVIEW", flush=True)
        evidence = inspect(root)
        run = write_run(root, evidence)
        print(f"Branch: {evidence['git']['branch']}")
        print(f"HEAD: {evidence['git']['head']}")
        print(f"Week 11 pending entries: {evidence['git']['week11_pending_entries']} (preserved)")
        for name, rows in evidence["components"].items():
            print(f"  {name}: {len(rows)} candidate source file(s)")
        print(f"Database candidates: {len(evidence['databases'])}")
        print(f"Source scan issues: {len(evidence['source_scan_issues'])}")
        print(f"Evidence directory: {run}")
        print("ARTIFACTS VERIFIED: 4 non-empty files")
        print("M0/M1: EVIDENCE GENERATED — USER REVIEW PENDING")
        print("No staging, commit, push, installation or source execution performed.")
        return 0
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
