"""Generate interactive Power BI report pages using PBIR."""

import json
import shutil
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
WEEK = ROOT / "week-03-data-visualization-dashboards"

REPORT = WEEK / "powerbi" / "Superstore.Report" / "definition"

PAGES = REPORT / "pages"

SCHEMA = (
    "https://developer.microsoft.com/json-schemas/"
    "fabric/item/report/definition/visualContainer/"
    "2.4.0/schema.json"
)

WIDTH = 1280
HEIGHT = 720


def identifier(value: str) -> str:
    """Generate stable Power BI object identifiers."""
    return uuid5(NAMESPACE_URL, value).hex[:20]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def field(
    table: str,
    name: str,
    measure: bool = False,
) -> dict:
    """Create a semantic model field projection."""
    kind = "Measure" if measure else "Column"

    return {
        "field": {
            kind: {
                "Expression": {"SourceRef": {"Entity": table}},
                "Property": name,
            }
        },
        "queryRef": f"{table}.{name}",
        "nativeQueryRef": name,
    }


def metric(name: str) -> dict:
    return field("FactSales", name, measure=True)


def create_visual(
    page_id: str,
    name: str,
    visual_type: str,
    x: int,
    y: int,
    width: int,
    height: int,
    roles: dict,
    title: str | None = None,
    sort_field: dict | None = None,
    ascending: bool = False,
    objects: dict | None = None,
) -> None:
    """Create one positioned, data-bound report visual."""
    if x < 0 or y < 0 or x + width > WIDTH or y + height > HEIGHT:
        raise ValueError(f"Visual exceeds page bounds: {name}")

    visual_id = identifier(f"{page_id}/{name}")

    query = {
        "queryState": {
            role: {"projections": projections} for role, projections in roles.items()
        }
    }

    if sort_field:
        query["sortDefinition"] = {
            "sort": [
                {
                    "field": sort_field["field"],
                    "direction": ("Ascending" if ascending else "Descending"),
                }
            ],
            "isDefaultSort": False,
        }

    visual = {
        "visualType": visual_type,
        "query": query,
        "drillFilterOtherVisuals": True,
    }

    if objects:
        visual["objects"] = objects

    if title:
        safe_title = title.replace("'", "''")

        visual["visualContainerObjects"] = {
            "title": [
                {
                    "properties": {
                        "show": literal("true"),
                        "text": literal(f"'{safe_title}'"),
                    }
                }
            ]
        }

    definition = {
        "$schema": SCHEMA,
        "name": visual_id,
        "position": {
            "x": x,
            "y": y,
            "z": 0,
            "width": width,
            "height": height,
            "tabOrder": 0,
        },
        "visual": visual,
    }

    destination = PAGES / page_id / "visuals" / visual_id / "visual.json"

    write_json(destination, definition)


def card(
    page: str,
    name: str,
    x: int,
    y: int,
    width: int = 300,
    height: int = 112,
) -> None:
    create_visual(
        page,
        name,
        "card",
        x,
        y,
        width,
        height,
        {"Values": [metric(name)]},
        objects={
            "labels": [
                {
                    "properties": {
                        "labelDisplayUnits": literal("1D"),
                    }
                }
            ]
        },
    )


def slicers(page: str) -> None:
    configs = [
        ("Year", "DimDate", "Year"),
        ("Quarter", "DimDate", "Quarter"),
        ("Region", "DimGeography", "region"),
    ]

    for index, (title, table, column) in enumerate(configs):
        create_visual(
            page,
            f"slicer_{title}",
            "slicer",
            20 + index * 420,
            12,
            400,
            76,
            {"Values": [field(table, column)]},
            title=title,
            objects={"data": [{"properties": {"mode": literal("'Dropdown'")}}]},
        )


def chart(
    page: str,
    name: str,
    visual_type: str,
    table: str,
    category: str,
    measures: list[str],
    x: int,
    y: int,
    width: int,
    height: int,
) -> None:
    category_field = field(table, category)

    time_series = visual_type == "lineChart"

    create_visual(
        page,
        name,
        visual_type,
        x,
        y,
        width,
        height,
        {
            "Category": [category_field],
            "Y": [metric(item) for item in measures],
        },
        title=name,
        sort_field=(category_field if time_series else metric(measures[0])),
        ascending=time_series,
    )


def executive_overview(page: str) -> None:
    """Build the executive scorecard."""
    slicers(page)

    top_cards = [
        "Total Revenue",
        "Total Profit",
        "Total Orders",
        "Average Order Value",
    ]

    for index, name in enumerate(top_cards):
        card(page, name, 20 + index * 315, 100)

    card(page, "YoY Growth", 20, 224)
    card(page, "MoM Growth", 335, 224)
    card(page, "Top Product", 650, 224, 610)

    chart(
        page,
        "Monthly Revenue Trend",
        "lineChart",
        "DimDate",
        "YearMonth",
        ["Total Revenue"],
        20,
        348,
        750,
        352,
    )

    chart(
        page,
        "Revenue by Region",
        "clusteredBarChart",
        "DimGeography",
        "region",
        ["Total Revenue"],
        785,
        348,
        475,
        352,
    )


def revenue_trends(page: str) -> None:
    """Build the time-intelligence dashboard."""
    slicers(page)

    cards = [
        "Revenue MTD",
        "Revenue QTD",
        "Revenue YTD",
        "Revenue SPLY",
    ]

    for index, name in enumerate(cards):
        card(page, name, 20 + index * 315, 100)

    chart(
        page,
        "Revenue and Prior-Year Revenue",
        "lineChart",
        "DimDate",
        "YearMonth",
        ["Total Revenue", "Revenue SPLY"],
        20,
        230,
        780,
        470,
    )

    chart(
        page,
        "Revenue by Product Category",
        "clusteredColumnChart",
        "DimProduct",
        "category",
        ["Total Revenue"],
        815,
        230,
        445,
        470,
    )


def regional_analysis(page: str) -> None:
    """Build the regional and product drill-down page."""
    slicers(page)

    create_visual(
        page,
        "Regional Product Drill-Down",
        "pivotTable",
        20,
        100,
        780,
        600,
        {
            "Rows": [
                field("DimGeography", "region"),
                field("DimProduct", "category"),
                field("DimProduct", "sub_category"),
                field("DimProduct", "product_name"),
            ],
            "Values": [
                metric("Total Revenue"),
                metric("Total Profit"),
                metric("Total Orders"),
            ],
        },
        title="Regional and Product Performance",
    )

    chart(
        page,
        "Regional Revenue",
        "clusteredBarChart",
        "DimGeography",
        "region",
        ["Total Revenue"],
        815,
        100,
        445,
        290,
    )

    chart(
        page,
        "Category Profit",
        "clusteredBarChart",
        "DimProduct",
        "category",
        ["Total Profit"],
        815,
        402,
        445,
        298,
    )


def main() -> None:
    """Generate the complete three-page Power BI report."""
    manifest_path = PAGES / "pages.json"
    manifest = read_json(manifest_path)

    existing_pages = manifest["pageOrder"]

    if len(existing_pages) != 1:
        raise ValueError("Expected a starter report with one blank page.")

    first_page = existing_pages[0]

    if (PAGES / first_page / "visuals").exists():
        raise ValueError("Existing visuals detected. Generation stopped.")

    template = read_json(PAGES / first_page / "page.json")

    backup = WEEK / "reports" / "pbir_pages_backup"

    if backup.exists():
        raise FileExistsError(
            "Report backup already exists. Review before regenerating."
        )

    shutil.copytree(PAGES, backup)

    pages = [
        (
            first_page,
            "Executive Overview",
            executive_overview,
        ),
        (
            identifier("superstore/revenue_trends"),
            "Revenue Trends",
            revenue_trends,
        ),
        (
            identifier("superstore/regional_analysis"),
            "Regional and Product Analysis",
            regional_analysis,
        ),
    ]

    for page_id, title, builder in pages:
        definition = {
            "$schema": template["$schema"],
            "name": page_id,
            "displayName": title,
            "displayOption": "FitToPage",
            "width": WIDTH,
            "height": HEIGHT,
        }

        write_json(
            PAGES / page_id / "page.json",
            definition,
        )

        builder(page_id)

        count = len(list((PAGES / page_id / "visuals").glob("*/visual.json")))

        print(f"[PASS] {title}: {count} visuals")

    manifest["pageOrder"] = [page[0] for page in pages]

    manifest["activePageName"] = first_page

    write_json(manifest_path, manifest)

    files = list(PAGES.rglob("visual.json"))

    for file in files:
        read_json(file)

    print(f"\n[PASS] Generated {len(files)} visual definitions")
    print("[PASS] All visual JSON files are readable")
    print("[PASS] Original report pages backed up")
    print("DASHBOARD GENERATION: PASS")


if __name__ == "__main__":
    main()
