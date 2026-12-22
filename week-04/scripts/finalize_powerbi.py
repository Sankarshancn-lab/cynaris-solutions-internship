"""Finalize Week 4 Power BI report configurations safely."""

from __future__ import annotations

import argparse
import copy
import json
import shutil
import tempfile
from pathlib import Path

WEEK = Path(__file__).resolve().parents[1]
POWERBI = WEEK / "powerbi"
REPORT = POWERBI / "Superstore.Report"
PAGES = REPORT / "definition" / "pages"
REPORTS = WEEK / "reports"

CHANGES: dict[Path, dict] = {}


def section(title: str) -> None:
    """Print an execution heading."""

    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def read_json(path: Path) -> dict:
    """Read a PBIR JSON document."""

    return json.loads(path.read_text(encoding="utf-8-sig"))


def literal(value: str) -> dict:
    """Create a Power BI literal expression."""

    return {
        "expr": {
            "Literal": {
                "Value": value,
            }
        }
    }


def color(value: str) -> dict:
    """Create a solid color expression."""

    return {
        "solid": {
            "color": literal(f"'{value}'"),
        }
    }


def find_page(name: str) -> Path:
    """Find a report page by its display name."""

    matches = []

    for path in PAGES.glob("*/page.json"):
        page = read_json(path)

        if page.get("displayName", "").strip().lower() == name.lower():
            matches.append(path.parent)

    if len(matches) != 1:
        raise RuntimeError(f"Expected one page named {name}; found {len(matches)}.")

    return matches[0]


def find_visual(
    page: Path,
    visual_type: str,
    field: str,
) -> tuple[Path, dict]:
    """Locate a visual by its type and query field."""

    matches = []

    for path in page.glob("visuals/*/visual.json"):
        data = read_json(path)

        visual = data.get("visual", {})

        query = json.dumps(visual.get("query", {}))

        if visual.get("visualType") == visual_type and field in query:
            matches.append((path, data))

    if len(matches) != 1:
        raise RuntimeError(
            f"Expected one {visual_type} using {field}; found {len(matches)}."
        )

    return matches[0]


def set_title(
    data: dict,
    title: str,
) -> None:
    """Set the visual container title."""

    container = data["visual"].setdefault(
        "visualContainerObjects",
        {},
    )

    titles = container.setdefault(
        "title",
        [{"properties": {}}],
    )

    if not titles:
        titles.append({"properties": {}})

    properties = titles[0].setdefault(
        "properties",
        {},
    )

    properties["show"] = literal("true")

    properties["text"] = literal("'" + title.replace("'", "''") + "'")


def replace_strings(
    value,
    replacements: dict[str, str],
):
    """Recursively replace strings in a JSON definition."""

    if isinstance(value, str):
        result = value

        for original, replacement in replacements.items():
            result = result.replace(
                original,
                replacement,
            )

        return result

    if isinstance(value, list):
        return [replace_strings(item, replacements) for item in value]

    if isinstance(value, dict):
        return {
            replace_strings(key, replacements): replace_strings(item, replacements)
            for key, item in value.items()
        }

    return value


def configure_native_analytics() -> None:
    """Prepare native trend and forecast formatting objects."""

    section("NATIVE ANALYTICS CONFIGURATION")

    page = find_page("Revenue Trends")

    path, data = find_visual(
        page,
        "lineChart",
        "W4 Actual Revenue",
    )

    objects = data["visual"].setdefault(
        "objects",
        {},
    )

    objects["trend"] = [
        {
            "properties": {
                "show": literal("true"),
                "lineColor": color("#EA580C"),
                "transparency": literal("20D"),
                "style": literal("'dashed'"),
            }
        }
    ]

    objects["forecast"] = [
        {
            "properties": {
                "show": literal("true"),
                "forecastLength": literal("3L"),
                "confidenceLevel": literal("95D"),
                "confidenceBandStyle": literal("'fill'"),
            }
        }
    ]

    set_title(
        data,
        "All Regions - Revenue Trend and Native Forecast",
    )

    CHANGES[path] = data

    print("[PASS] Native trend definition prepared.")
    print("[PASS] Three-point forecast definition prepared.")
    print("[PASS] Forecast confidence level configured: 95%.")
    print("[INFO] Desktop rendering verification required.")


def rename_analytical_charts() -> None:
    """Give global analytical visuals explicit scope labels."""

    section("ANALYTICAL CHART TITLES")

    trend_page = find_page("Revenue Trends")

    path, data = find_visual(
        trend_page,
        "lineChart",
        "W4 Estimated Revenue",
    )

    set_title(
        data,
        "All Regions - Seasonal Revenue Mean and 95% CI",
    )

    CHANGES[path] = data

    forecast_page = find_page("Revenue Forecast")

    path, data = find_visual(
        forecast_page,
        "lineChart",
        "W4 Historical Revenue",
    )

    set_title(
        data,
        "All Regions - Historical Revenue and ARIMA Forecast",
    )

    CHANGES[path] = data

    path, data = find_visual(
        forecast_page,
        "lineChart",
        "W4 Future Revenue",
    )

    set_title(
        data,
        "Jan-Mar 2018 ARIMA Forecast and 95% Prediction Interval",
    )

    CHANGES[path] = data

    print("[PASS] Confidence interval scope clarified.")
    print("[PASS] ARIMA forecast labeled separately.")
    print("[PASS] Prediction interval title updated.")


def improve_statistical_page() -> None:
    """Improve statistical presentation and hypothesis cards."""

    section("STATISTICAL PAGE FORMATTING")

    page = find_page("Statistical Insights")

    cards = {
        "W4 Discount P": "Discount - Adjusted p",
        "W4 Region P": "Region - Adjusted p",
        "W4 Peak P": "Peak Revenue - Adjusted p",
        "W4 Category P": "Category & Region - Adjusted p",
    }

    for measure, title in cards.items():
        path, data = find_visual(
            page,
            "card",
            measure,
        )

        set_title(data, title)

        CHANGES[path] = data

        print(f"[PASS] Card title: {title}")

    for path in page.glob("visuals/*/visual.json"):
        data = CHANGES.get(
            path,
            read_json(path),
        )

        visual = data.get(
            "visual",
            {},
        )

        if visual.get("visualType") != "tableEx":
            continue

        objects = visual.setdefault(
            "objects",
            {},
        )

        values = objects.setdefault(
            "values",
            [{"properties": {}}],
        )

        if not values:
            values.append({"properties": {}})

        values[0].setdefault(
            "properties",
            {},
        )["wordWrap"] = literal("true")

        CHANGES[path] = data

    print("[PASS] Statistical table text wrapping prepared.")


def remove_logo_placeholder() -> None:
    """Replace placeholder branding without inventing a logo."""

    section("REPORT BRANDING")

    replacements = {
        "CYNARIS SOLUTIONS | Logo Placeholder": "Cynaris Solutions | Business Intelligence",
        "Cynaris Solutions | Logo Placeholder": "Cynaris Solutions | Business Intelligence",
        "Logo Placeholder": "Business Intelligence",
    }

    changed = 0

    for path in PAGES.glob("*/visuals/*/visual.json"):
        data = CHANGES.get(
            path,
            read_json(path),
        )

        updated = replace_strings(
            data,
            replacements,
        )

        if updated != data:
            CHANGES[path] = updated
            changed += 1

    print(f"[PASS] Placeholder definitions updated: {changed}")


def clone_native_band() -> None:
    """Copy a Desktop-generated CI band to the ARIMA chart."""

    section("NATIVE ERROR BAND TEMPLATE TRANSFER")

    trend_page = find_page("Revenue Trends")
    forecast_page = find_page("Revenue Forecast")

    _, source = find_visual(
        trend_page,
        "lineChart",
        "W4 Estimated Revenue",
    )

    destination_path, destination = find_visual(
        forecast_page,
        "lineChart",
        "W4 Future Revenue",
    )

    source_visual = source["visual"]

    objects = source_visual.get(
        "objects",
        {},
    )

    error_objects = [name for name in objects if "error" in name.lower()]

    if not error_objects:
        raise RuntimeError(
            "Native error-band template not found. "
            "Configure and save one confidence band in "
            "Power BI Desktop before using --clone-band."
        )

    query_state = source_visual.get("query", {}).get("queryState", {})

    y_projections = query_state.get("Y", {}).get("projections", [])

    if len(y_projections) != 1:
        raise RuntimeError(
            "The template must have only the estimated revenue measure on its Y-axis."
        )

    serialized = json.dumps(source_visual)

    for field in [
        "W4 Trend Lower",
        "W4 Trend Upper",
    ]:
        if field not in serialized:
            raise RuntimeError(f"Template bound not found: {field}")

    replacements = {
        "W4 Estimated Revenue": "W4 Future Revenue",
        "W4 Trend Lower": "W4 Prediction Lower",
        "W4 Trend Upper": "W4 Prediction Upper",
        "W4Trend": "W4Future",
    }

    updated = copy.deepcopy(destination)

    updated["visual"] = replace_strings(
        source_visual,
        replacements,
    )

    if "filterConfig" in source:
        updated["filterConfig"] = replace_strings(
            source["filterConfig"],
            replacements,
        )

    set_title(
        updated,
        "Jan-Mar 2018 ARIMA Forecast - 95% Prediction Band",
    )

    CHANGES[destination_path] = updated

    print("[PASS] Existing native CI band template detected.")
    print("[PASS] ARIMA prediction-band configuration prepared.")
    print("[PASS] Forecast visual location preserved.")


def write_changes(mode: str) -> Path:
    """Back up modified files and write the prepared definitions."""

    section("BACKUP AND SAFE PROJECT UPDATE")

    if not CHANGES:
        raise RuntimeError("No report changes were prepared.")

    backup = Path(tempfile.mkdtemp(prefix="week04_final_powerbi_"))

    completed = []

    try:
        for path, data in CHANGES.items():
            relative = path.relative_to(REPORT)

            backup_file = backup / relative

            backup_file.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            shutil.copy2(
                path,
                backup_file,
            )

            completed.append((path, backup_file))

            path.write_text(
                json.dumps(
                    data,
                    indent=4,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )

            verified = read_json(path)

            if verified != data:
                raise RuntimeError(f"JSON reconciliation failed: {path}")

    except Exception:
        for path, backup_file in reversed(completed):
            shutil.copy2(
                backup_file,
                path,
            )

        print("[RESTORED] Original report definitions recovered.")

        raise

    validation = {
        "mode": mode,
        "json_validation": "PASS",
        "modified_visual_definitions": len(CHANGES),
        "backup_directory": str(backup),
        "modified_files": [str(path.relative_to(REPORT)) for path in CHANGES],
        "semantic_model_modified": False,
        "rls_modified": False,
        "desktop_rendering_validation": "PENDING",
        "native_reference_lines": "PENDING",
        "pbix_export": "PENDING",
    }

    REPORTS.mkdir(
        parents=True,
        exist_ok=True,
    )

    (REPORTS / "powerbi_finalization.json").write_text(
        json.dumps(validation, indent=4),
        encoding="utf-8",
    )

    print(json.dumps(validation, indent=4))

    return backup


def restore_backup(backup: Path) -> None:
    """Restore report definitions from a specified backup."""

    if not backup.is_dir():
        raise FileNotFoundError(backup)

    files = list(backup.rglob("visual.json"))

    if not files:
        raise RuntimeError("Backup contains no visual definitions.")

    for source in files:
        relative = source.relative_to(backup)
        destination = REPORT / relative

        if not destination.is_file():
            raise RuntimeError(f"Missing restoration destination: {destination}")

        read_json(source)

        shutil.copy2(
            source,
            destination,
        )

        print(f"[RESTORED] {relative}")


def main() -> None:
    """Execute the requested Power BI finalization mode."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--clone-band",
        action="store_true",
        help="Transfer a saved native CI band to the forecast visual.",
    )

    parser.add_argument(
        "--restore",
        type=Path,
        help="Restore modified visuals from a backup folder.",
    )

    arguments = parser.parse_args()

    if not PAGES.is_dir():
        raise FileNotFoundError(PAGES)

    if arguments.restore:
        restore_backup(arguments.restore)
        return

    if arguments.clone_band:
        clone_native_band()
        mode = "Native band template transfer"

    else:
        configure_native_analytics()
        rename_analytical_charts()
        improve_statistical_page()
        remove_logo_placeholder()

        mode = "Analytics and presentation configuration"

    backup = write_changes(mode)

    section("POWER BI FINALIZATION DEFINITIONS - PASS")

    print(f"Modified definitions: {len(CHANGES)}")
    print(f"Backup: {backup}")
    print("Week 3 project: UNCHANGED")
    print("Semantic model: UNCHANGED")
    print("Row-level security: UNCHANGED")
    print("Desktop validation: PENDING")


if __name__ == "__main__":
    main()
