"""Persist corrected measures and polish the saved Power BI project."""

import json
import re
import shutil
import tempfile
from pathlib import Path

WEEK = Path(__file__).resolve().parents[1]
POWERBI = WEEK / "powerbi"

MODEL = POWERBI / "Superstore.SemanticModel" / "definition"
TABLES = MODEL / "tables"

PAGES = POWERBI / "Superstore.Report" / "definition" / "pages"

FACT = TABLES / "FactSales.tmdl"
DATE = TABLES / "DimDate.tmdl"

PRIOR_YTD = (
    "VAR Anchor = MAX(DimDate[Date]) "
    "VAR PriorDate = EDATE(Anchor, -12) "
    "RETURN CALCULATE([Total Revenue], "
    "FILTER(ALL(DimDate), "
    "DimDate[Date] >= DATE(YEAR(PriorDate), 1, 1) && "
    "DimDate[Date] <= PriorDate))"
)

PRIOR_MTD = (
    "VAR Anchor = MAX(DimDate[Date]) "
    "VAR PriorDate = "
    "IF(Anchor = EOMONTH(Anchor, 0), "
    "EOMONTH(Anchor, -1), EDATE(Anchor, -1)) "
    "RETURN CALCULATE([Total Revenue], "
    "FILTER(ALL(DimDate), "
    "DimDate[Date] >= DATE(YEAR(PriorDate), "
    "MONTH(PriorDate), 1) && DimDate[Date] <= PriorDate))"
)


def replace_measure(
    content: str,
    name: str,
    expression: str,
) -> str:
    """Replace the expression of an existing single-line measure."""
    pattern = rf"^([ \t]+measure '{re.escape(name)}' = )[^\n]+$"

    updated, count = re.subn(
        pattern,
        lambda match: match.group(1) + expression,
        content,
        flags=re.MULTILINE,
    )

    if count != 1:
        raise ValueError(f"Expected exactly one measure declaration: {name}")

    return updated


def insert_objects(
    content: str,
    definitions: list[str],
) -> str:
    """Insert new model objects before the table partition."""
    match = re.search(
        r"^(\t| {4})partition ",
        content,
        flags=re.MULTILINE,
    )

    if match is None:
        raise ValueError("Table partition was not found.")

    indent = match.group(1)

    block = "\n".join(
        indent + line.replace("\t", indent) if line else "" for line in definitions
    )

    return content[: match.start()] + block + "\n\n" + content[match.start() :]


def patch_model() -> dict[Path, str]:
    """Prepare model corrections without modifying files."""
    fact = FACT.read_text(encoding="utf-8-sig")
    date = DATE.read_text(encoding="utf-8-sig")

    fact = replace_measure(
        fact,
        "YoY Growth",
        "DIVIDE([Revenue YTD] - [Revenue Prior YTD], [Revenue Prior YTD])",
    )

    fact = replace_measure(
        fact,
        "MoM Growth",
        "DIVIDE([Revenue MTD] - [Revenue Prior MTD], [Revenue Prior MTD])",
    )

    additions = []

    if "measure 'Revenue Prior YTD'" not in fact:
        additions.extend(
            [
                f"measure 'Revenue Prior YTD' = {PRIOR_YTD}",
                "\tformatString: $#,##0.00",
                "",
            ]
        )

    if "measure 'Revenue Prior MTD'" not in fact:
        additions.extend(
            [
                f"measure 'Revenue Prior MTD' = {PRIOR_MTD}",
                "\tformatString: $#,##0.00",
                "",
            ]
        )

    if additions:
        fact = insert_objects(fact, additions)

    if "column MonthStart" not in date:
        date = insert_objects(
            date,
            [
                "column MonthStart = "
                "DATE(YEAR(DimDate[Date]), "
                "MONTH(DimDate[Date]), 1)",
                "\tdataType: dateTime",
                "\tformatString: MMM yyyy",
                "\tsummarizeBy: none",
            ],
        )

    return {
        FACT: fact,
        DATE: date,
    }


def patch_visuals() -> dict[Path, str]:
    """Prepare report visual corrections."""
    files = list(PAGES.rglob("visual.json"))

    if len(files) != 27:
        raise ValueError(f"Expected 27 visuals, found {len(files)}.")

    updates = {}

    for path in files:
        original = path.read_text(encoding="utf-8-sig")
        data = json.loads(original)

        visual = data["visual"]
        kind = visual.get("visualType")

        if kind == "slicer":
            container = visual.get(
                "visualContainerObjects",
                {},
            )

            container.pop("title", None)

        elif kind == "lineChart":
            serialized = json.dumps(data)
            serialized = serialized.replace(
                "DimDate.YearMonth",
                "DimDate.MonthStart",
            )
            serialized = serialized.replace(
                '"YearMonth"',
                '"MonthStart"',
            )

            data = json.loads(serialized)

        elif kind in {"card", "cardVisual"}:
            serialized = json.dumps(data)

            if "Revenue SPLY" in serialized:
                serialized = serialized.replace(
                    "Revenue SPLY",
                    "Revenue Prior YTD",
                )
                data = json.loads(serialized)

        updated = json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
        )

        if json.loads(original) != data:
            updates[path] = updated + "\n"

    return updates


def main() -> None:
    model_updates = patch_model()
    visual_updates = patch_visuals()

    updates = {
        **model_updates,
        **visual_updates,
    }

    backup = Path(tempfile.mkdtemp(prefix="superstore_project_patch_"))

    for path in updates:
        destination = backup / path.relative_to(POWERBI)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)

    for path, content in updates.items():
        path.write_text(content, encoding="utf-8")

    fact = FACT.read_text(encoding="utf-8")
    date = DATE.read_text(encoding="utf-8")

    checks = {
        "Prior YTD saved": "Revenue Prior YTD" in fact,
        "Prior MTD saved": "Revenue Prior MTD" in fact,
        "MonthStart saved": "column MonthStart" in date,
        "All 27 visuals preserved": (len(list(PAGES.rglob("visual.json"))) == 27),
    }

    if not all(checks.values()):
        raise RuntimeError("Project verification failed.")

    for name, result in checks.items():
        print(f"[PASS] {name}: {result}")

    print(f"[PASS] Modified visual files: {len(visual_updates)}")
    print(f"[PASS] Backup: {backup}")
    print("PROJECT PATCH: PASS")


if __name__ == "__main__":
    main()
