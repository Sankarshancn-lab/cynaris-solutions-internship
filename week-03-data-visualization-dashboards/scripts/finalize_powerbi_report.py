"""Add bookmarks, navigation, branding and product tooltips."""

import json
import shutil
import tempfile
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

WEEK = Path(__file__).resolve().parents[1]
POWERBI = WEEK / "powerbi"
REPORT = POWERBI / "Superstore.Report"
DEFINITION = REPORT / "definition"
PAGES = DEFINITION / "pages"
BOOKMARKS = DEFINITION / "bookmarks"

BASE_SCHEMA = (
    "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
)

VISUAL_SCHEMA = f"{BASE_SCHEMA}/visualContainer/2.4.0/schema.json"


def uid(name: str) -> str:
    return uuid5(NAMESPACE_URL, name).hex[:20]


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def create_visual(
    page: str,
    name: str,
    visual: dict,
    x: int,
    y: int,
    width: int,
    height: int,
) -> None:
    visual_id = uid(f"{page}/{name}")

    definition = {
        "$schema": VISUAL_SCHEMA,
        "name": visual_id,
        "position": {
            "x": x,
            "y": y,
            "width": width,
            "height": height,
            "z": 1000,
            "tabOrder": 1000,
        },
        "visual": visual,
    }

    write(
        PAGES / page / "visuals" / visual_id / "visual.json",
        definition,
    )


def textbox(text: str, size: str = "18pt") -> dict:
    return {
        "visualType": "textbox",
        "objects": {
            "general": [
                {
                    "properties": {
                        "paragraphs": [
                            {
                                "textRuns": [
                                    {
                                        "value": text,
                                        "textStyle": {
                                            "fontSize": size,
                                        },
                                    }
                                ]
                            }
                        ]
                    }
                }
            ]
        },
    }


def measure_projection(name: str) -> dict:
    return {
        "field": {
            "Measure": {
                "Expression": {"SourceRef": {"Entity": "FactSales"}},
                "Property": name,
            }
        },
        "queryRef": f"FactSales.{name}",
        "nativeQueryRef": name,
    }


def card(name: str) -> dict:
    return {
        "visualType": "card",
        "query": {
            "queryState": {"Values": {"projections": [measure_projection(name)]}}
        },
    }


def find_measure_visual(page: str, name: str) -> str:
    for path in (PAGES / page).rglob("visual.json"):
        data = read(path)
        visual = data.get("visual", {})

        if visual.get("visualType") not in {
            "card",
            "cardVisual",
        }:
            continue

        if f'"{name}"' in json.dumps(visual.get("query", {})):
            return data["name"]

    raise ValueError(f"Card not found: {name}")


def create_bookmarks(page: str) -> None:
    mtd = find_measure_visual(page, "Revenue MTD")
    ytd = find_measure_visual(page, "Revenue YTD")

    index_path = BOOKMARKS / "bookmarks.json"

    if index_path.exists():
        index = read(index_path)
    else:
        index = {
            "$schema": (f"{BASE_SCHEMA}/bookmarksMetadata/1.0.0/schema.json"),
            "items": [],
        }

    existing = {}

    for path in BOOKMARKS.glob("*.bookmark.json"):
        data = read(path)
        existing[data.get("displayName")] = data

    for title, visible, hidden in [
        ("MTD View", mtd, ytd),
        ("YTD View", ytd, mtd),
    ]:
        old = existing.get(title, {})

        bookmark_id = old.get(
            "name",
            uid(f"superstore/{title}"),
        )

        bookmark = {
            "$schema": old.get(
                "$schema",
                f"{BASE_SCHEMA}/bookmark/1.4.0/schema.json",
            ),
            "name": bookmark_id,
            "displayName": title,
            "options": {
                "targetVisualNames": [mtd, ytd],
                "suppressData": True,
                "suppressDisplay": False,
                "suppressActiveSection": False,
                "applyOnlyToTargetVisuals": True,
            },
            "explorationState": {
                "version": "1.3",
                "activeSection": page,
                "sections": {
                    page: {
                        "visualContainers": {
                            visible: {"singleVisual": {}},
                            hidden: {"singleVisual": {"display": {"mode": "hidden"}}},
                        }
                    }
                },
            },
        }

        write(
            BOOKMARKS / f"{bookmark_id}.bookmark.json",
            bookmark,
        )

        if not any(item.get("name") == bookmark_id for item in index["items"]):
            index["items"].append({"name": bookmark_id})

    write(index_path, index)
    print("[PASS] MTD and YTD bookmarks generated")


def polish_page(page: str, title: str) -> None:
    page_path = PAGES / page / "page.json"
    definition = read(page_path)

    definition["width"] = 1280
    definition["height"] = 840

    write(page_path, definition)

    for path in (PAGES / page).rglob("visual.json"):
        data = read(path)
        kind = data.get("visual", {}).get("visualType")

        if kind in {
            "actionButton",
            "pageNavigator",
            "bookmarkNavigator",
        }:
            path.unlink()
            continue

        data["position"]["y"] += 55
        write(path, data)

    create_visual(
        page,
        "page_heading",
        textbox(title, "20pt"),
        20,
        8,
        800,
        42,
    )

    create_visual(
        page,
        "branding",
        textbox("CYNARIS SOLUTIONS | Logo Placeholder", "12pt"),
        840,
        8,
        420,
        42,
    )

    create_visual(
        page,
        "page_navigation",
        {"visualType": "pageNavigator"},
        20,
        780,
        800,
        42,
    )

    if title == "Revenue Trends":
        create_visual(
            page,
            "period_navigation",
            {"visualType": "bookmarkNavigator"},
            840,
            780,
            420,
            42,
        )


def create_tooltip(page_schema: str) -> str:
    page = uid("superstore/product_tooltip")
    filter_id = uid("superstore/product_tooltip_filter")

    product_field = {
        "Column": {
            "Expression": {"SourceRef": {"Entity": "DimProduct"}},
            "Property": "product_name",
        }
    }

    definition = {
        "$schema": page_schema,
        "name": page,
        "displayName": "Product Details Tooltip",
        "displayOption": "FitToPage",
        "width": 600,
        "height": 300,
        "visibility": "HiddenInViewMode",
        "filterConfig": {
            "filters": [
                {
                    "name": filter_id,
                    "field": product_field,
                    "type": "Categorical",
                }
            ]
        },
        "pageBinding": {
            "name": uid("superstore/tooltip_binding"),
            "type": "Tooltip",
            "parameters": [
                {
                    "name": uid("superstore/tooltip_parameter"),
                    "boundFilter": filter_id,
                    "fieldExpr": product_field,
                }
            ],
            "acceptsFilterContext": "Default",
        },
    }

    write(PAGES / page / "page.json", definition)

    create_visual(
        page,
        "product",
        card("Top Product"),
        10,
        10,
        580,
        85,
    )

    for name, x, y in [
        ("Total Revenue", 10, 105),
        ("Total Profit", 305, 105),
        ("Total Orders", 10, 200),
        ("Profit Margin", 305, 200),
    ]:
        create_visual(
            page,
            name,
            card(name),
            x,
            y,
            285,
            90,
        )

    print("[PASS] Product tooltip page generated")

    return page


def create_theme() -> None:
    theme = {
        "name": "Superstore Corporate Analytics",
        "dataColors": [
            "#0F766E",
            "#2563EB",
            "#F59E0B",
            "#475569",
            "#7C3AED",
        ],
        "foreground": "#172B4D",
        "background": "#FFFFFF",
        "tableAccent": "#0F766E",
        "good": "#15803D",
        "neutral": "#F59E0B",
        "bad": "#DC2626",
    }

    write(POWERBI / "superstore_theme.json", theme)

    print("[PASS] Corporate theme generated")


def main() -> None:
    manifest_path = PAGES / "pages.json"
    manifest = read(manifest_path)

    page_ids = manifest["pageOrder"]

    if len(page_ids) != 3:
        raise ValueError("Expected three existing report pages.")

    page_defs = {page: read(PAGES / page / "page.json") for page in page_ids}

    if any(item["height"] != 720 for item in page_defs.values()):
        raise ValueError("Unexpected or already finalized page layout.")

    original_vis = list(PAGES.rglob("visual.json"))

    if len(original_vis) < 27:
        raise ValueError("Existing report visuals are missing.")

    backup = Path(tempfile.mkdtemp(prefix="superstore_final_report_"))

    shutil.copytree(REPORT, backup / "Superstore.Report")

    trend_page = next(
        page
        for page, data in page_defs.items()
        if data["displayName"] == "Revenue Trends"
    )

    create_bookmarks(trend_page)

    for page, definition in page_defs.items():
        polish_page(page, definition["displayName"])

    tooltip = create_tooltip(page_defs[page_ids[0]]["$schema"])

    manifest["pageOrder"].append(tooltip)
    manifest["activePageName"] = page_ids[0]

    write(manifest_path, manifest)

    create_theme()

    print("\n[PASS] Three main pages branded")
    print("[PASS] Three page navigators generated")
    print("[PASS] Bookmark navigator generated")
    print("[PASS] Working report backed up")
    print(f"Backup location: {backup}")
    print("FINAL REPORT GENERATION: PASS")


if __name__ == "__main__":
    main()
