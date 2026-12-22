"""Integrate validated Week 4 analytics into the Power BI project."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import uuid
from pathlib import Path

import numpy as np
import pandas as pd

WEEK = Path(__file__).resolve().parents[1]
POWERBI = WEEK / "powerbi"

REPORT = POWERBI / "Superstore.Report"
MODEL = POWERBI / "Superstore.SemanticModel"

PAGES = REPORT / "definition" / "pages"
TABLES = MODEL / "definition" / "tables"
ROLES = MODEL / "definition" / "roles"

EXPORTS = WEEK / "outputs" / "exports"
REPORTS = WEEK / "reports"

PLANNED: dict[Path, str] = {}

TABLE_COLUMNS: dict[str, set[str]] = {}
TABLE_MEASURES: dict[str, set[str]] = {}


def section(title: str) -> None:
    """Print an execution heading."""

    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def read_json(path: Path) -> dict:
    """Read a Power BI JSON definition."""

    return json.loads(path.read_text(encoding="utf-8-sig"))


def plan_json(path: Path, payload: dict) -> None:
    """Stage a JSON definition for writing."""

    PLANNED[path] = (
        json.dumps(
            payload,
            indent=4,
            ensure_ascii=False,
        )
        + "\n"
    )


def unique_id() -> str:
    """Generate a Power BI object identifier."""

    return uuid.uuid4().hex[:20]


def prepare_exports() -> None:
    """Prepare presentation-ready analytical datasets."""

    section("PREPARING POWER BI ANALYTICAL DATA")

    confidence = pd.read_csv(EXPORTS / "02_monthly_revenue_ci_band.csv")

    regression = pd.read_csv(EXPORTS / "05_regression_monthly_data.csv")

    trend = confidence.merge(
        regression[["date", "trend_fitted_revenue"]],
        on="date",
        validate="one_to_one",
    )

    if len(trend) != 48:
        raise ValueError("Expected 48 monthly trend records.")

    trend.to_csv(
        EXPORTS / "08_powerbi_trend.csv",
        index=False,
    )

    descriptive = pd.read_csv(EXPORTS / "01_descriptive_statistics.csv")

    descriptive = descriptive.rename(
        columns={
            descriptive.columns[0]: "metric",
        }
    )

    descriptive[
        [
            "metric",
            "mean",
            "median",
            "std",
            "skewness",
        ]
    ].to_csv(
        EXPORTS / "08_powerbi_descriptive.csv",
        index=False,
    )

    coefficients = pd.read_csv(EXPORTS / "05_regression_coefficients.csv")

    metrics = pd.read_csv(EXPORTS / "05_regression_metrics.csv")

    slopes = coefficients.loc[
        coefficients["coefficient"] != "Intercept",
        [
            "model",
            "coefficient",
            "estimate",
            "p_value",
            "lower_95",
            "upper_95",
        ],
    ].merge(
        metrics[["model", "r_squared"]],
        on="model",
        validate="one_to_one",
    )

    discount = slopes["coefficient"] == "discount"

    for column in [
        "estimate",
        "lower_95",
        "upper_95",
    ]:
        slopes.loc[discount, column] /= 100

    slopes["unit"] = np.where(
        discount,
        "USD per percentage point",
        "USD per month",
    )

    slopes.to_csv(
        EXPORTS / "08_powerbi_regression.csv",
        index=False,
    )

    hypotheses = pd.read_csv(EXPORTS / "06_hypothesis_tests.csv")

    primary = hypotheses[hypotheses["analysis_role"] == "Primary"]

    summaries = []

    for _, row in primary.iterrows():
        name = row["test"]

        if name == "Product discount and revenue":
            sensitivity = hypotheses.loc[
                hypotheses["test"] == "Order discount sensitivity"
            ].iloc[0]

            summary = (
                f"High-discount products: "
                f"${row['mean_difference']:,.2f} higher revenue "
                f"per product. High-discount orders: "
                f"${abs(sensitivity['mean_difference']):,.2f} "
                f"lower revenue per order. Association only."
            )

        elif name == "Peak versus off-peak revenue":
            summary = (
                f"Peak monthly revenue: "
                f"${row['mean_a']:,.2f}; "
                f"off-peak: ${row['mean_b']:,.2f}."
            )

        elif name == "Regional Welch ANOVA":
            summary = (
                "Regional mean order revenue comparison. "
                "Non-significance does not establish equality."
            )

        else:
            summary = (
                "Dominant product category and region "
                "association tested at order level."
            )

        adjusted = float(row["holm_adjusted_p"])

        summaries.append(
            {
                "insight": name,
                "adjusted_p_value": adjusted,
                "effect_size": row["effect_size"],
                "decision": ("Significant" if adjusted < 0.05 else "Not significant"),
                "summary": summary,
            }
        )

    insights = pd.DataFrame(summaries)

    if len(insights) != 4:
        raise ValueError("Expected four primary insights.")

    insights.to_csv(
        EXPORTS / "08_powerbi_insights.csv",
        index=False,
    )

    print("[PASS] Trend data: 48 months")
    print("[PASS] Descriptive statistics prepared")
    print("[PASS] Regression coefficients prepared")
    print("[PASS] Four hypothesis insights prepared")


def quoted_name(name: str) -> str:
    """Quote a TMDL object name."""

    return "'" + name.replace("'", "''") + "'"


def make_table(
    name: str,
    csv_name: str,
    columns: dict[str, str],
    measures: dict[str, tuple[str, str]] | None = None,
) -> None:
    """Generate an imported TMDL table backed by an analytical CSV."""

    source = EXPORTS / csv_name

    if not source.is_file():
        raise FileNotFoundError(source)

    data = pd.read_csv(source)

    missing = set(columns).difference(data.columns)

    if missing:
        raise ValueError(f"{name}: missing CSV columns: {missing}")

    path = TABLES / f"{name}.tmdl"

    if path.exists():
        raise RuntimeError(
            f"Table already exists: {name}. "
            "Existing model work will not be overwritten."
        )

    lines = [
        f"table {name}",
        f"\tlineageTag: {uuid.uuid4()}",
        "",
    ]

    m_types = {
        "string": "type text",
        "double": "type number",
        "dateTime": "type date",
        "int64": "Int64.Type",
    }

    for column, datatype in columns.items():
        lines.extend(
            [
                f"\tcolumn {column}",
                f"\t\tdataType: {datatype}",
                f"\t\tlineageTag: {uuid.uuid4()}",
                "\t\tsummarizeBy: none",
                f"\t\tsourceColumn: {column}",
            ]
        )

        if datatype == "dateTime":
            lines.append("\t\tformatString: yyyy-MM")

        elif datatype == "double":
            if "p_value" in column:
                lines.append("\t\tformatString: 0.000000")

            elif column == "r_squared":
                lines.append("\t\tformatString: 0.0000")

            elif "effect" in column:
                lines.append("\t\tformatString: 0.0000")

            else:
                lines.append("\t\tformatString: #,0.00")

        lines.append("")

    for measure, specification in (measures or {}).items():
        expression, format_string = specification

        lines.extend(
            [
                f"\tmeasure {quoted_name(measure)} = {expression}",
                f"\t\tformatString: {format_string}",
                f"\t\tlineageTag: {uuid.uuid4()}",
                "",
            ]
        )

    conversions = ", ".join(
        "{" + f'"{column}", {m_types[datatype]}' + "}"
        for column, datatype in columns.items()
    )

    column_list = ", ".join(f'"{column}"' for column in columns)

    m_path = str(source.resolve()).replace(
        '"',
        '""',
    )

    lines.extend(
        [
            f"\tpartition {name} = m",
            "\t\tmode: import",
            "\t\tsource =",
            "\t\t\t\tlet",
            (
                f"\t\t\t\t\tSource = Csv.Document("
                f'File.Contents("{m_path}"), '
                f'[Delimiter=",", Encoding=65001, '
                f"QuoteStyle=QuoteStyle.Csv]),"
            ),
            (
                "\t\t\t\t\tHeaders = "
                "Table.PromoteHeaders(Source, "
                "[PromoteAllScalars=true]),"
            ),
            (
                "\t\t\t\t\tClean = "
                'Table.ReplaceValue(Headers, "", null, '
                f"Replacer.ReplaceValue, {{{column_list}}}),"
            ),
            (
                "\t\t\t\t\tTyped = "
                f"Table.TransformColumnTypes(Clean, "
                f"{{{conversions}}}, "
                '"en-US")'
            ),
            "\t\t\t\tin",
            "\t\t\t\t\tTyped",
            "",
        ]
    )

    PLANNED[path] = "\n".join(lines)

    TABLE_COLUMNS[name] = set(columns)
    TABLE_MEASURES[name] = set(measures or {})

    print(f"[PASS] Prepared table: {name} ({len(data)} rows)")


def prepare_model() -> None:
    """Create the Week 4 analytical tables."""

    section("PREPARING SEMANTIC MODEL TABLES")

    make_table(
        "W4Trend",
        "08_powerbi_trend.csv",
        {
            "date": "dateTime",
            "actual_revenue": "double",
            "estimated_revenue": "double",
            "lower_95": "double",
            "upper_95": "double",
            "trend_fitted_revenue": "double",
        },
        {
            "W4 Actual Revenue": (
                "MAX(W4Trend[actual_revenue])",
                "#,0.00",
            ),
            "W4 Estimated Revenue": (
                "MAX(W4Trend[estimated_revenue])",
                "#,0.00",
            ),
            "W4 Trend Lower": (
                "MAX(W4Trend[lower_95])",
                "#,0.00",
            ),
            "W4 Trend Upper": (
                "MAX(W4Trend[upper_95])",
                "#,0.00",
            ),
            "W4 OLS Revenue": (
                "MAX(W4Trend[trend_fitted_revenue])",
                "#,0.00",
            ),
        },
    )

    make_table(
        "W4Forecast",
        "04_powerbi_forecast.csv",
        {
            "date": "dateTime",
            "actual_revenue": "double",
            "forecast_revenue": "double",
            "lower_95": "double",
            "upper_95": "double",
            "series_type": "string",
        },
        {
            "W4 Historical Revenue": (
                "MAX(W4Forecast[actual_revenue])",
                "#,0.00",
            ),
            "W4 Forecast Revenue": (
                "MAX(W4Forecast[forecast_revenue])",
                "#,0.00",
            ),
        },
    )

    make_table(
        "W4Future",
        "04_three_month_forecast.csv",
        {
            "date": "dateTime",
            "forecast_revenue": "double",
            "lower_95": "double",
            "upper_95": "double",
        },
        {
            "W4 Future Revenue": (
                "MAX(W4Future[forecast_revenue])",
                "#,0.00",
            ),
            "W4 Prediction Lower": (
                "MAX(W4Future[lower_95])",
                "#,0.00",
            ),
            "W4 Prediction Upper": (
                "MAX(W4Future[upper_95])",
                "#,0.00",
            ),
        },
    )

    make_table(
        "W4KPI",
        "02_kpi_confidence_intervals.csv",
        {
            "metric": "string",
            "estimate": "double",
            "lower_95": "double",
            "upper_95": "double",
            "unit": "string",
            "method": "string",
        },
    )

    make_table(
        "W4Descriptive",
        "08_powerbi_descriptive.csv",
        {
            "metric": "string",
            "mean": "double",
            "median": "double",
            "std": "double",
            "skewness": "double",
        },
    )

    make_table(
        "W4Regression",
        "08_powerbi_regression.csv",
        {
            "model": "string",
            "coefficient": "string",
            "estimate": "double",
            "p_value": "double",
            "lower_95": "double",
            "upper_95": "double",
            "r_squared": "double",
            "unit": "string",
        },
    )

    insight_measures = {}

    for label, insight in [
        (
            "W4 Discount P",
            "Product discount and revenue",
        ),
        (
            "W4 Region P",
            "Regional Welch ANOVA",
        ),
        (
            "W4 Peak P",
            "Peak versus off-peak revenue",
        ),
        (
            "W4 Category P",
            "Category-region purchase association",
        ),
    ]:
        insight_measures[label] = (
            "CALCULATE("
            "SELECTEDVALUE(W4Insights[adjusted_p_value]), "
            f'W4Insights[insight] = "{insight}")',
            "0.000000",
        )

    make_table(
        "W4Insights",
        "08_powerbi_insights.csv",
        {
            "insight": "string",
            "adjusted_p_value": "double",
            "effect_size": "double",
            "decision": "string",
            "summary": "string",
        },
        insight_measures,
    )

    model_path = MODEL / "definition" / "model.tmdl"

    original = model_path.read_text(encoding="utf-8-sig")

    lines = original.splitlines()

    references = [
        index for index, line in enumerate(lines) if line.startswith("ref table ")
    ]

    position = references[-1] + 1 if references else len(lines)

    lines[position:position] = [f"ref table {name}" for name in TABLE_COLUMNS]

    PLANNED[model_path] = "\n".join(lines) + "\n"


def prepare_security() -> None:
    """Prevent regional roles from accessing global analytics."""

    section("PRESERVING ROW-LEVEL SECURITY")

    role_files = sorted(ROLES.glob("*.tmdl"))

    if not role_files:
        raise RuntimeError("Expected existing regional security role.")

    for path in role_files:
        original = path.read_text(encoding="utf-8-sig")

        lines = original.splitlines()

        permissions = [
            index
            for index, line in enumerate(lines)
            if line.strip().startswith("tablePermission ")
        ]

        if not permissions:
            raise RuntimeError(f"Role requires manual inspection: {path.name}")

        position = permissions[-1] + 1

        indent_match = re.match(
            r"\s*",
            lines[permissions[-1]],
        )

        indentation = indent_match.group(0)

        additional = [
            (f"{indentation}tablePermission {name} = FALSE()") for name in TABLE_COLUMNS
        ]

        lines[position:position] = additional

        PLANNED[path] = "\n".join(lines) + "\n"

        print(f"[PASS] Role protected: {path.stem}")

        print(f"[PASS] {len(additional)} global analytics tables restricted")


def projection(
    table: str,
    field: str,
    measure: bool = False,
    label: str | None = None,
) -> dict:
    """Build a validated PBIR field projection."""

    available = TABLE_MEASURES[table] if measure else TABLE_COLUMNS[table]

    if field not in available:
        raise ValueError(f"Invalid field: {table}.{field}")

    kind = "Measure" if measure else "Column"

    return {
        "field": {
            kind: {
                "Expression": {
                    "SourceRef": {
                        "Entity": table,
                    },
                },
                "Property": field,
            }
        },
        "queryRef": f"{table}.{field}",
        "nativeQueryRef": label or field,
    }


def literal(value: str) -> dict:
    """Create a PBIR literal expression."""

    return {
        "expr": {
            "Literal": {
                "Value": value,
            }
        }
    }


def make_visual(
    page_id: str,
    schema: str,
    visual_type: str,
    title: str,
    x: float,
    y: float,
    width: float,
    height: float,
    query_state: dict,
) -> str:
    """Create a PBIR visual container."""

    visual_id = unique_id()

    visual = {
        "$schema": schema,
        "name": visual_id,
        "position": {
            "x": x,
            "y": y,
            "z": 1000,
            "width": width,
            "height": height,
            "tabOrder": 1000,
        },
        "visual": {
            "visualType": visual_type,
            "query": {
                "queryState": query_state,
            },
            "visualContainerObjects": {
                "title": [
                    {
                        "properties": {
                            "show": literal("true"),
                            "text": literal("'" + title.replace("'", "''") + "'"),
                        }
                    }
                ]
            },
            "drillFilterOtherVisuals": False,
        },
    }

    path = PAGES / page_id / "visuals" / visual_id / "visual.json"

    plan_json(path, visual)

    print(f"[PASS] Prepared {visual_type}: {title}")

    return visual_id


def line_chart(
    page_id: str,
    schema: str,
    title: str,
    table: str,
    measures: list[str],
    position: tuple,
) -> None:
    """Prepare a date-based native Power BI line chart."""

    query = {
        "Category": {
            "projections": [
                projection(
                    table,
                    "date",
                    label="Month",
                )
            ]
        },
        "Y": {
            "projections": [
                projection(
                    table,
                    measure,
                    measure=True,
                )
                for measure in measures
            ]
        },
    }

    make_visual(
        page_id,
        schema,
        "lineChart",
        title,
        *position,
        query,
    )


def table_visual(
    page_id: str,
    schema: str,
    title: str,
    table: str,
    fields: list[tuple[str, str]],
    position: tuple,
) -> None:
    """Prepare a native Power BI table."""

    query = {
        "Values": {
            "projections": [
                projection(
                    table,
                    field,
                    label=label,
                )
                for field, label in fields
            ]
        }
    }

    make_visual(
        page_id,
        schema,
        "tableEx",
        title,
        *position,
        query,
    )


def card_visual(
    page_id: str,
    schema: str,
    title: str,
    measure: str,
    position: tuple,
) -> None:
    """Prepare a hypothesis-test p-value card."""

    query = {
        "Values": {
            "projections": [
                projection(
                    "W4Insights",
                    measure,
                    measure=True,
                    label="Adjusted p-value",
                )
            ]
        }
    }

    make_visual(
        page_id,
        schema,
        "card",
        title,
        *position,
        query,
    )


def new_page(
    template: dict,
    display_name: str,
    width: int,
    height: int,
) -> str:
    """Create a report page with a unique identifier."""

    page_id = unique_id()

    page = {
        "$schema": template["$schema"],
        "name": page_id,
        "displayName": display_name,
        "displayOption": template.get(
            "displayOption",
            "FitToPage",
        ),
        "width": width,
        "height": height,
    }

    plan_json(
        PAGES / page_id / "page.json",
        page,
    )

    print(f"[PASS] Prepared page: {display_name}")

    return page_id


def prepare_report() -> None:
    """Extend the existing dashboard and create statistical pages."""

    section("PREPARING POWER BI REPORT PAGES")

    pages_path = PAGES / "pages.json"

    page_order = read_json(pages_path)

    current_pages = {}

    for path in PAGES.glob("*/page.json"):
        page = read_json(path)

        current_pages[page["displayName"]] = (path, page)

    if "Revenue Forecast" in current_pages or "Statistical Insights" in current_pages:
        raise RuntimeError(
            "Week 4 pages already exist. Existing report changes are protected."
        )

    trend_entry = next(
        (
            entry
            for name, entry in current_pages.items()
            if name.strip().lower() == "revenue trends"
        ),
        None,
    )

    if trend_entry is None:
        raise RuntimeError("Existing Revenue Trends page not found.")

    trend_path, trend_page = trend_entry

    native_line = None

    for path in PAGES.glob("*/visuals/*/visual.json"):
        visual = read_json(path)

        if visual.get("visual", {}).get("visualType") == "lineChart":
            native_line = visual
            break

    if native_line is None:
        raise RuntimeError("No existing native line chart found.")

    schema = native_line["$schema"]

    print(f"Using visual schema: {schema}")

    # Extend existing Revenue Trends page.
    trend_id = trend_path.parent.name

    original_height = trend_page["height"]
    original_width = trend_page["width"]

    trend_page["height"] = original_height + 430

    plan_json(trend_path, trend_page)

    half_width = (original_width - 60) / 2

    line_chart(
        trend_id,
        schema,
        "Monthly Revenue - Native Analytics",
        "W4Trend",
        [
            "W4 Actual Revenue",
        ],
        (
            20,
            original_height + 20,
            half_width,
            390,
        ),
    )

    line_chart(
        trend_id,
        schema,
        "Seasonal Mean Revenue - 95% Confidence Bounds",
        "W4Trend",
        [
            "W4 Estimated Revenue",
            "W4 Trend Lower",
            "W4 Trend Upper",
        ],
        (
            half_width + 40,
            original_height + 20,
            half_width,
            390,
        ),
    )

    # Revenue Forecast page.
    forecast_id = new_page(
        trend_page,
        "Revenue Forecast",
        1280,
        900,
    )

    line_chart(
        forecast_id,
        schema,
        "Historical Revenue and ARIMA Forecast",
        "W4Forecast",
        [
            "W4 Historical Revenue",
            "W4 Forecast Revenue",
        ],
        (24, 20, 1232, 400),
    )

    line_chart(
        forecast_id,
        schema,
        "January-March 2018 Forecast and 95% Prediction Bounds",
        "W4Future",
        [
            "W4 Future Revenue",
            "W4 Prediction Lower",
            "W4 Prediction Upper",
        ],
        (24, 440, 610, 410),
    )

    table_visual(
        forecast_id,
        schema,
        "Three-Month Forecast Detail (USD)",
        "W4Future",
        [
            ("date", "Month"),
            ("forecast_revenue", "Forecast"),
            ("lower_95", "Lower 95%"),
            ("upper_95", "Upper 95%"),
        ],
        (654, 440, 602, 410),
    )

    # Statistical Insights page.
    statistics_id = new_page(
        trend_page,
        "Statistical Insights",
        1280,
        1000,
    )

    table_visual(
        statistics_id,
        schema,
        "Business KPI Confidence Intervals",
        "W4KPI",
        [
            ("metric", "Business KPI"),
            ("estimate", "Estimate"),
            ("lower_95", "Lower 95%"),
            ("upper_95", "Upper 95%"),
            ("unit", "Unit"),
        ],
        (24, 20, 610, 255),
    )

    table_visual(
        statistics_id,
        schema,
        "OLS Regression Results",
        "W4Regression",
        [
            ("model", "Model"),
            ("estimate", "Slope"),
            ("unit", "Unit"),
            ("p_value", "p-value"),
            ("r_squared", "R squared"),
        ],
        (654, 20, 602, 255),
    )

    cards = [
        ("Product Discount", "W4 Discount P"),
        ("Regional ANOVA", "W4 Region P"),
        ("Peak Revenue", "W4 Peak P"),
        ("Category and Region", "W4 Category P"),
    ]

    for index, (title, measure) in enumerate(cards):
        card_visual(
            statistics_id,
            schema,
            f"{title} - Adjusted p",
            measure,
            (
                24 + index * 312,
                295,
                296,
                145,
            ),
        )

    table_visual(
        statistics_id,
        schema,
        "Hypothesis Test Conclusions - Holm Adjusted",
        "W4Insights",
        [
            ("insight", "Business hypothesis"),
            ("adjusted_p_value", "Adjusted p"),
            ("decision", "Conclusion"),
            ("summary", "Business interpretation"),
        ],
        (24, 460, 1232, 285),
    )

    table_visual(
        statistics_id,
        schema,
        "Descriptive Statistics",
        "W4Descriptive",
        [
            ("metric", "Metric"),
            ("mean", "Mean"),
            ("median", "Median"),
            ("std", "Standard deviation"),
            ("skewness", "Skewness"),
        ],
        (24, 765, 1232, 210),
    )

    page_order["pageOrder"].extend(
        [
            forecast_id,
            statistics_id,
        ]
    )

    plan_json(
        pages_path,
        page_order,
    )


def write_changes() -> Path:
    """Back up modified definitions and apply planned changes."""

    section("WRITING POWER BI PROJECT DEFINITIONS")

    backup = Path(tempfile.mkdtemp(prefix="week04_powerbi_backup_"))

    completed = []

    try:
        for path, content in PLANNED.items():
            relative = path.relative_to(POWERBI)

            original_exists = path.exists()

            if original_exists:
                backup_path = backup / relative

                backup_path.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                shutil.copy2(
                    path,
                    backup_path,
                )

            path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            completed.append((path, original_exists))

            path.write_text(
                content,
                encoding="utf-8",
            )

            if path.suffix == ".json":
                read_json(path)

    except Exception:
        for path, original_exists in reversed(completed):
            if original_exists:
                shutil.copy2(
                    backup / path.relative_to(POWERBI),
                    path,
                )
            else:
                path.unlink(missing_ok=True)

        print("Integration failed; written project files were restored.")

        raise

    print(f"[PASS] Definitions written: {len(PLANNED)}")
    print(f"[PASS] Backup location: {backup}")

    return backup


def validate_project(
    backup: Path,
) -> None:
    """Check integration structure without opening Power BI Desktop."""

    section("POWER BI STRUCTURAL VALIDATION")

    registered = read_json(PAGES / "pages.json")

    page_names = []

    for page_id in registered["pageOrder"]:
        page_path = PAGES / page_id / "page.json"

        page = read_json(page_path)

        page_names.append(page["displayName"])

    for required in [
        "Revenue Forecast",
        "Statistical Insights",
    ]:
        if required not in page_names:
            raise ValueError(f"Missing report page: {required}")

    for table in TABLE_COLUMNS:
        if not (TABLES / f"{table}.tmdl").is_file():
            raise FileNotFoundError(table)

    role_count = 0

    for path in ROLES.glob("*.tmdl"):
        role_count += 1

        text = path.read_text(encoding="utf-8")

        for table in TABLE_COLUMNS:
            permission = f"tablePermission {table} = FALSE()"

            if permission not in text:
                raise ValueError(f"Missing security restriction: {table}")

    new_visuals = sum(path.name == "visual.json" for path in PLANNED)

    all_visuals = list(PAGES.glob("*/visuals/*/visual.json"))

    for path in all_visuals:
        read_json(path)

    validation = {
        "structural_validation": "PASS",
        "new_tables": len(TABLE_COLUMNS),
        "new_measures": sum(len(measures) for measures in TABLE_MEASURES.values()),
        "total_pages": len(page_names),
        "page_names": page_names,
        "new_visuals": new_visuals,
        "total_visuals": len(all_visuals),
        "roles_restricted": role_count,
        "backup": str(backup),
        "powerbi_desktop_validation": "PENDING",
        "native_analytics_configuration": "PENDING",
        "rls_runtime_validation": "PENDING",
        "visual_review": "PENDING",
    }

    (REPORTS / "powerbi_integration_validation.json").write_text(
        json.dumps(validation, indent=4),
        encoding="utf-8",
    )

    print(json.dumps(validation, indent=4))


def main() -> None:
    """Prepare and integrate the complete Week 4 dashboard."""

    section("WEEK 4 - AUTOMATED POWER BI INTEGRATION")

    for required in [
        REPORT,
        MODEL,
        PAGES,
        TABLES,
        ROLES,
    ]:
        if not required.exists():
            raise FileNotFoundError(required)

    prepare_exports()
    prepare_model()
    prepare_security()
    prepare_report()

    backup = write_changes()

    validate_project(backup)

    section("POWER BI STRUCTURAL INTEGRATION - PASS")

    print("Original Week 3 project: UNCHANGED")
    print("Week 4 report definitions: GENERATED")
    print("Semantic model tables: GENERATED")
    print("Power BI Desktop verification: PENDING")

    print("\nOpen the Week 4 Superstore.pbip in Power BI Desktop.")


if __name__ == "__main__":
    main()
