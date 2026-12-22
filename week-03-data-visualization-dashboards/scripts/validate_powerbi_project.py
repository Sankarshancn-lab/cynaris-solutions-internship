"""Validate the final Power BI project and submission artifact."""

import json
from collections import Counter
from pathlib import Path

WEEK = Path(__file__).resolve().parents[1]
POWERBI = WEEK / "powerbi"

MODEL = POWERBI / "Superstore.SemanticModel" / "definition"

REPORT = POWERBI / "Superstore.Report" / "definition"

PBIX = POWERBI / "Superstore_Business_Intelligence_Dashboard.pbix"

EXPECTED_TABLES = {
    "FactSales",
    "DimProduct",
    "DimCustomer",
    "DimGeography",
    "DimDate",
}


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main() -> None:
    checks = {}

    tables = {path.stem for path in (MODEL / "tables").glob("*.tmdl")}

    checks["required_tables"] = EXPECTED_TABLES.issubset(tables)

    relationships = (MODEL / "relationships.tmdl").read_text(encoding="utf-8-sig")

    checks["four_relationships"] = (
        relationships.count("fromColumn:") == 4
        and relationships.count("toColumn:") == 4
    )

    fact = (MODEL / "tables" / "FactSales.tmdl").read_text(encoding="utf-8-sig")

    dates = (MODEL / "tables" / "DimDate.tmdl").read_text(encoding="utf-8-sig")

    checks["sixteen_measures"] = (
        sum(line.lstrip().startswith("measure ") for line in fact.splitlines()) == 16
    )

    checks["corrected_measures"] = (
        "Revenue Prior YTD" in fact and "Revenue Prior MTD" in fact
    )

    checks["monthly_date_column"] = "column MonthStart" in dates

    role = MODEL / "roles" / "Region Manager.tmdl"

    checks["regional_security"] = role.is_file() and "West" in role.read_text(
        encoding="utf-8-sig"
    )

    manifest = read(REPORT / "pages" / "pages.json")
    pages = manifest["pageOrder"]

    checks["four_report_pages"] = len(pages) == 4

    counts = Counter()
    tooltip_found = False
    bounds_valid = True

    for page in pages:
        folder = REPORT / "pages" / page
        definition = read(folder / "page.json")

        if definition.get("pageBinding", {}).get("type") == "Tooltip":
            tooltip_found = True

        for path in folder.rglob("visual.json"):
            visual = read(path)

            kind = visual.get("visual", {}).get("visualType", "unknown")

            counts[kind] += 1

            pos = visual["position"]

            if (
                pos["x"] < 0
                or pos["y"] < 0
                or pos["x"] + pos["width"] > definition["width"] + 0.1
                or pos["y"] + pos["height"] > definition["height"] + 0.1
            ):
                bounds_valid = False

    checks["tooltip_page"] = tooltip_found
    checks["visual_bounds"] = bounds_valid
    checks["page_navigators"] = counts["pageNavigator"] == 3
    checks["bookmark_navigator"] = counts["bookmarkNavigator"] >= 1
    checks["year_quarter_region_slicers"] = counts["slicer"] >= 9
    checks["drilldown_matrix"] = counts["pivotTable"] >= 1

    bookmarks = [read(path) for path in (REPORT / "bookmarks").glob("*.bookmark.json")]

    bookmark_names = {item["displayName"] for item in bookmarks}

    checks["mtd_ytd_bookmarks"] = {
        "MTD View",
        "YTD View",
    }.issubset(bookmark_names)

    checks["theme_file"] = (POWERBI / "superstore_theme.json").is_file()

    checks["pbip_file"] = (POWERBI / "Superstore.pbip").is_file()

    checks["pbix_file"] = PBIX.is_file() and PBIX.stat().st_size > 0

    report = {
        "checks": checks,
        "visual_counts": dict(counts),
        "total_visuals": sum(counts.values()),
        "pbix_size_bytes": (PBIX.stat().st_size if PBIX.exists() else 0),
        "validation_scope": "Structural validation only",
        "manual_runtime_checks": [
            "Bookmark switching",
            "Page navigation",
            "Product tooltip hover",
            "PBIX reopen verification",
        ],
        "online_publishing": "Not verified",
    }

    report_path = WEEK / "reports" / "powerbi_final_validation.json"

    report_path.parent.mkdir(parents=True, exist_ok=True)

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("=" * 60)
    print("POWER BI FINAL PROJECT VALIDATION")
    print("=" * 60)

    for name, result in checks.items():
        status = "PASS" if result else "FAIL"
        print(f"[{status}] {name}")

    print(f"\nVisuals: {sum(counts.values())}")
    print(f"Checks passed: {sum(checks.values())}/{len(checks)}")

    if not all(checks.values()):
        raise SystemExit("VALIDATION: FAIL")

    print("STRUCTURAL VALIDATION: PASS")


if __name__ == "__main__":
    main()
