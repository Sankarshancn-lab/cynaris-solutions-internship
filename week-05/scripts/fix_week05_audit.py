"""One-time repair. Run from the internship repository root with Python 3.11."""

import ast
import shutil
import tempfile
from pathlib import Path

HELPER = '''
def matching_retry(path: Path, audit_path: Path, summary: dict, audit: list) -> bool:
    """Accept direct links or a strictly reconciled legacy Q08 retry."""
    review = read(path)
    retry_path = path.with_name("retry_audit.json")
    if review.get("status") != "PASS" or not retry_path.exists():
        return False
    recorded = review.get("baseline_audit_sha256")
    if recorded == digest(audit_path):
        return True
    if recorded != digest(retry_path):
        return False
    rows = read(retry_path)
    if len(rows) != 1 or rows[0].get("query_id") != "Q08":
        return False
    row = rows[0]
    if not (
        review.get("model") == summary["model"]
        and review.get("source_sha256") == summary["source_sha256"]
        and review.get("first_pass") == "9/10"
        and review.get("notebook") == "PASS"
        and review.get("resolved") == 10
        and review.get("sandbox", {}).get("network") == "none"
        and row.get("status") == "PASS"
        and review.get("original_q08") == audit[7]["actual"]
        and row.get("expected") == review.get("expected")
        and math.isclose(row["expected"], audit[7]["expected"], rel_tol=0, abs_tol=1e-7)
        and row.get("actual") == review.get("actual")
    ):
        return False
    print("Legacy retry reconciled by source, model, Q08 values and retry hash.")
    return True


'''


def replace_node(text, node, replacement):
    lines = text.splitlines(keepends=True)
    first = lines[node.lineno - 1][: node.col_offset]
    last = lines[node.end_lineno - 1][node.end_col_offset :]
    return (
        "".join(lines[: node.lineno - 1])
        + first
        + replacement
        + last
        + "".join(lines[node.end_lineno :])
    )


def fix_retry(text):
    if "original_audit_hash =" in text:
        return text
    tree = ast.parse(text)
    (target,) = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and ast.unparse(n) == "mod.fingerprint(mod.AUDIT_FILE)"
    ]
    text = replace_node(text, target, "original_audit_hash")
    (assignment,) = [
        n
        for n in ast.walk(ast.parse(text))
        if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "mod.AUDIT_FILE"
    ]
    lines = text.splitlines(keepends=True)
    lines.insert(
        assignment.lineno - 1,
        "    original_audit_hash = mod.fingerprint(mod.AUDIT_FILE)\n",
    )
    return "".join(lines)


def fix_eda(text):
    if "def matching_retry(" in text:
        return text
    tree = ast.parse(text)
    (close,) = [n for n in tree.body if getattr(n, "name", "") == "close_day1"]
    (selection,) = [
        n
        for n in ast.walk(close)
        if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "folder"
    ]
    text = replace_node(
        text,
        selection,
        """folder = next(
        (p.parent for p in sorted((REPORTS/"q08").glob("*/review.json"), reverse=True)
         if matching_retry(p,audit_path,summary,audit)), None)""",
    )
    text = text.replace("def close_day1(", HELPER + "def close_day1(", 1)
    tree = ast.parse(text)
    (func,) = [n for n in tree.body if getattr(n, "name", "") == "main"]
    calls = func.body
    (first,) = [n for n in calls if ast.unparse(n) == "close_day1(df)"]
    text = replace_node(
        text,
        first,
        """if "--day2-only" not in sys.argv:
        close_day1(df)""",
    )
    (func,) = [n for n in ast.parse(text).body if getattr(n, "name", "") == "main"]
    lines = text.splitlines(keepends=True)
    (start,) = [
        n.lineno - 1
        for n in func.body
        if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "notes"
    ]
    (end,) = [
        n.lineno - 1
        for n in func.body
        if isinstance(n, ast.Expr)
        and "sweetviz_preview.png" in ast.unparse(n)
        and ast.unparse(n).startswith("capture(")
    ]
    assert start < end
    lines[start:end] = ['    if "--day2-only" not in sys.argv:\n'] + [
        "    " + s for s in lines[start:end]
    ]
    text = "".join(lines)
    (status,) = [
        n
        for n in ast.walk(ast.parse(text))
        if isinstance(n, ast.keyword)
        and n.arg == "status"
        and isinstance(n.value, ast.Constant)
        and n.value.value == "Validated with assisted retry"
    ]
    return replace_node(
        text,
        status,
        """status="Validated with assisted retry",
            current_baseline_sha256=digest(audit_path),
            retry_sha256=digest(folder/"retry_audit.json"),
            evidence_link=("direct" if review["baseline_audit_sha256"] == digest(audit_path)
                           else "legacy reconstruction; original baseline hash unavailable")""",
    )


def main():
    scripts = Path.cwd() / "week-05" / "scripts"
    changes = {}
    for name, repair in [("retry_w5d1.py", fix_retry), ("week05_eda.py", fix_eda)]:
        path = scripts / name
        source = path.read_text(encoding="utf-8-sig")
        result = repair(source)
        compile(result, name, "exec")
        if source != result:
            changes[path] = result
    if not changes:
        print("Repair already applied.")
        return
    backup = Path(tempfile.mkdtemp(prefix="week05_backup_"))
    for path in changes:
        shutil.copy2(path, backup / path.name)
    print("Backup:", backup)
    for path, result in changes.items():
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=scripts, delete=False
        ) as tmp:
            tmp.write(result)
        Path(tmp.name).replace(path)
        print("Updated", path.name)
    print("Original audit files preserved.")


if __name__ == "__main__":
    main()
