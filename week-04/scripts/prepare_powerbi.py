"""Create and inspect an independent Week 4 Power BI project."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SOURCE = ROOT / "week-03-data-visualization-dashboards" / "powerbi"

DESTINATION = ROOT / "week-04" / "powerbi"

PROJECT_ITEMS = [
    "Superstore.pbip",
    "Superstore.Report",
    "Superstore.SemanticModel",
]

IGNORED = {".pbi", ".git", "__pycache__"}


def file_hash(path: Path) -> str:
    """Calculate a SHA-256 file fingerprint."""

    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def fingerprint_project(directory: Path) -> dict[str, str]:
    """Fingerprint Power BI project files, excluding local caches."""

    fingerprints = {}

    for item in PROJECT_ITEMS:
        path = directory / item

        if not path.exists():
            raise FileNotFoundError(path)

        files = [path] if path.is_file() else sorted(path.rglob("*"))

        for file in files:
            relative = file.relative_to(directory)

            if IGNORED.intersection(relative.parts):
                continue

            if file.is_file():
                fingerprints[relative.as_posix()] = file_hash(file)

    return fingerprints


def copy_project() -> int:
    """Copy Week 3 without modifying its original files."""

    DESTINATION.mkdir(
        parents=True,
        exist_ok=True,
    )

    before = fingerprint_project(SOURCE)

    existing = [
        DESTINATION / item for item in PROJECT_ITEMS if (DESTINATION / item).exists()
    ]

    if existing:
        if len(existing) != len(PROJECT_ITEMS):
            raise RuntimeError(
                "Partial Week 4 project already exists. Review before proceeding."
            )

        if fingerprint_project(DESTINATION) != before:
            raise RuntimeError(
                "Week 4 project contains modifications. "
                "Existing work will not be overwritten."
            )

        print("[PASS] Existing identical copy preserved.")

    else:
        for item in PROJECT_ITEMS:
            source = SOURCE / item
            target = DESTINATION / item

            if source.is_dir():
                shutil.copytree(
                    source,
                    target,
                    ignore=shutil.ignore_patterns(*IGNORED),
                )
            else:
                shutil.copy2(source, target)

            print(f"[PASS] Copied: {item}")

    after = fingerprint_project(SOURCE)
    copied = fingerprint_project(DESTINATION)

    if before != after:
        raise RuntimeError("Week 3 source files changed.")

    if before != copied:
        raise RuntimeError("Project copy reconciliation failed.")

    print("[PASS] Original Week 3 project preserved.")
    print(f"[PASS] Verified copied files: {len(copied)}")

    return len(copied)


def inspect_report() -> list[dict]:
    """Inspect copied report pages and visual types."""

    print("\n" + "=" * 70)
    print("POWER BI REPORT INVENTORY")
    print("=" * 70)

    report = DESTINATION / "Superstore.Report"

    reference = report / "definition.pbir"

    if reference.exists():
        print("\nSemantic model reference:")

        print(reference.read_text(encoding="utf-8-sig"))

    pages = []

    for page_file in sorted(report.rglob("page.json")):
        page = json.loads(page_file.read_text(encoding="utf-8-sig"))

        name = page.get(
            "displayName",
            page_file.parent.name,
        )

        types = Counter()

        for visual_file in page_file.parent.rglob("visual.json"):
            visual = json.loads(visual_file.read_text(encoding="utf-8-sig"))

            visual_type = visual.get("visual", {}).get(
                "visualType",
                "unknown",
            )

            types[visual_type] += 1

        record = {
            "page": name,
            "folder": page_file.parent.name,
            "visual_count": sum(types.values()),
            "visual_types": dict(types),
        }

        pages.append(record)

        print(json.dumps(record, indent=4))

    return pages


def inspect_model() -> None:
    """Inspect semantic model data sources and security roles."""

    print("\n" + "=" * 70)
    print("SEMANTIC MODEL AND DATA SOURCE INVENTORY")
    print("=" * 70)

    model = DESTINATION / "Superstore.SemanticModel"

    indicators = [
        "file.contents",
        "folder.files",
        "csv.document",
        "excel.workbook",
        "web.contents",
        "source =",
        "expression ",
    ]

    for path in sorted(model.rglob("*.tmdl")):
        if IGNORED.intersection(path.parts):
            continue

        text = path.read_text(encoding="utf-8-sig")

        if path.parent.name == "tables":
            print(f"\nTABLE: {path.stem}")

        for line in text.splitlines():
            if any(key in line.lower() for key in indicators):
                print(line.strip())

        if path.parent.name == "roles":
            print(f"\nSECURITY ROLE: {path.stem}")
            print(text)


def main() -> None:
    """Prepare the independent Week 4 dashboard."""

    print("=" * 70)
    print("WEEK 4 POWER BI PROJECT PREPARATION")
    print("=" * 70)

    copied_files = copy_project()

    pages = inspect_report()

    inspect_model()

    report = {
        "project_copy": "PASS",
        "week_03_preservation": "PASS",
        "verified_files": copied_files,
        "pages": pages,
        "page_count": len(pages),
        "visual_count": sum(page["visual_count"] for page in pages),
        "desktop_validation": "PENDING",
        "statistical_integration": "PENDING",
    }

    report_path = ROOT / "week-04" / "reports" / "powerbi_preparation.json"

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\n" + "=" * 70)
    print("POWER BI PROJECT PREPARATION - PASS")
    print("=" * 70)


if __name__ == "__main__":
    main()
