"""Generate the Power BI semantic model using TMDL."""

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[2]
WEEK = ROOT / "week-03-data-visualization-dashboards"

SOURCE = (
    ROOT / "week-02-python-data-analysis" / "outputs" / "exports" / "clean_data.csv"
)

OUTPUT = WEEK / "powerbi" / "superstore_model.tmdl"

SOURCE_TYPES = {
    "row_id": "Int64.Type",
    "order_id": "type text",
    "order_date": "type date",
    "ship_date": "type date",
    "ship_mode": "type text",
    "customer_id": "type text",
    "customer_name": "type text",
    "segment": "type text",
    "country": "type text",
    "city": "type text",
    "state": "type text",
    "postal_code": "type text",
    "region": "type text",
    "product_id": "type text",
    "category": "type text",
    "sub_category": "type text",
    "product_name": "type text",
    "sales": "type number",
    "quantity": "Int64.Type",
    "discount": "type number",
    "profit": "type number",
}

DIMENSIONS = {
    "DimProduct": (
        "ProductKey",
        [
            "product_id",
            "product_name",
            "category",
            "sub_category",
        ],
    ),
    "DimCustomer": (
        "CustomerKey",
        ["customer_id", "customer_name", "segment"],
    ),
    "DimGeography": (
        "GeographyKey",
        ["country", "region", "state", "city", "postal_code"],
    ),
}

MEASURES = {
    "Total Revenue": (
        "SUM(FactSales[sales])",
        "$#,##0.00",
    ),
    "Total Profit": (
        "SUM(FactSales[profit])",
        "$#,##0.00",
    ),
    "Total Orders": (
        "DISTINCTCOUNT(FactSales[order_id])",
        "#,##0",
    ),
    "Total Quantity": (
        "SUM(FactSales[quantity])",
        "#,##0",
    ),
    "Average Order Value": (
        "DIVIDE([Total Revenue], [Total Orders])",
        "$#,##0.00",
    ),
    "Profit Margin": (
        "DIVIDE([Total Profit], [Total Revenue])",
        "0.00%",
    ),
    "Revenue SPLY": (
        "CALCULATE([Total Revenue], SAMEPERIODLASTYEAR(DimDate[Date]))",
        "$#,##0.00",
    ),
    "Revenue Previous Month": (
        "CALCULATE([Total Revenue], DATEADD(DimDate[Date], -1, MONTH))",
        "$#,##0.00",
    ),
    "YoY Growth": (
        "DIVIDE([Total Revenue] - [Revenue SPLY], [Revenue SPLY])",
        "0.00%",
    ),
    "MoM Growth": (
        "DIVIDE([Total Revenue] - [Revenue Previous Month], [Revenue Previous Month])",
        "0.00%",
    ),
    "Revenue MTD": (
        "TOTALMTD([Total Revenue], DimDate[Date])",
        "$#,##0.00",
    ),
    "Revenue QTD": (
        "TOTALQTD([Total Revenue], DimDate[Date])",
        "$#,##0.00",
    ),
    "Revenue YTD": (
        "TOTALYTD([Total Revenue], DimDate[Date])",
        "$#,##0.00",
    ),
    "Top Product": (
        "CONCATENATEX("
        "TOPN(1, FILTER(VALUES(DimProduct[product_name]), "
        "NOT ISBLANK([Total Revenue])), "
        "[Total Revenue], DESC, "
        "DimProduct[product_name], ASC), "
        'DimProduct[product_name], ", ")',
        None,
    ),
}


def m_list(columns: list[str]) -> str:
    """Convert column names to a Power Query list."""
    return "{" + ", ".join(f'"{col}"' for col in columns) + "}"


def source_steps() -> list[str]:
    """Define ingestion directly from the validated source CSV."""
    path = str(SOURCE).replace('"', '""')

    types = ", ".join(
        f'{{"{column}", {dtype}}}' for column, dtype in SOURCE_TYPES.items()
    )

    return [
        f'Source = Csv.Document(File.Contents("{path}"), '
        '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        f'Typed = Table.TransformColumnTypes(Headers, {{{types}}}, "en-US")',
    ]


def dimension_query(key: str, columns: list[str]) -> str:
    """Generate a dimension query with deterministic keys."""
    steps = source_steps()
    steps[-1] += ","

    sorting = ", ".join(f'{{"{column}", Order.Ascending}}' for column in columns)

    steps.extend(
        [
            f"Selected = Table.SelectColumns(Typed, {m_list(columns)}),",
            "UniqueRows = Table.Distinct(Selected),",
            f"Sorted = Table.Sort(UniqueRows, {{{sorting}}}),",
            f'Result = Table.AddIndexColumn(Sorted, "{key}", 1, 1, Int64.Type)',
        ]
    )

    return "let\n    " + "\n    ".join(steps) + "\nin\n    Result"


def table_definition(
    name: str,
    columns: dict[str, str],
    query: str,
    measures: dict | None = None,
) -> str:
    """Serialize a table, columns, measures and import partition."""
    lines = [f"\ttable {name}", ""]

    for column, dtype in columns.items():
        lines.extend(
            [
                f"\t\tcolumn {column}",
                f"\t\t\tdataType: {dtype}",
                "\t\t\tsummarizeBy: none",
                f"\t\t\tsourceColumn: {column}",
            ]
        )

        if dtype == "dateTime":
            lines.extend(
                [
                    "\t\t\tformatString: yyyy-MM-dd",
                    "\t\t\tannotation UnderlyingDateTimeDataType = Date",
                ]
            )

        lines.append("")

    if measures:
        for name_, (expression, formatting) in measures.items():
            lines.append(f"\t\tmeasure '{name_}' = {expression}")

            if formatting:
                lines.append(f"\t\t\tformatString: {formatting}")

            lines.append("")

    lines.extend(
        [
            f"\t\tpartition {name} = m",
            "\t\t\tmode: import",
            "\t\t\tsource =",
        ]
    )

    lines.extend("\t\t\t\t" + line for line in query.splitlines())

    return "\n".join(lines)


def fact_query() -> str:
    """Join dimension keys to the original transaction records."""
    steps = source_steps()
    steps[-1] += ","

    previous = "Typed"

    for index, (dimension, config) in enumerate(DIMENSIONS.items()):
        key, columns = config

        steps.extend(
            [
                f"Merge{index} = Table.NestedJoin("
                f"{previous}, {m_list(columns)}, "
                f"{dimension}, {m_list(columns)}, "
                f'"Lookup", JoinKind.LeftOuter),',
                f"Expand{index} = Table.ExpandTableColumn("
                f'Merge{index}, "Lookup", {{"{key}"}}, '
                f'{{"{key}"}}),',
            ]
        )

        previous = f"Expand{index}"

    fact_columns = [
        "row_id",
        "order_id",
        "order_date",
        "ship_date",
        "ship_mode",
        "ProductKey",
        "CustomerKey",
        "GeographyKey",
        "sales",
        "quantity",
        "discount",
        "profit",
    ]

    steps.append(f"Selected = Table.SelectColumns({previous}, {m_list(fact_columns)}),")

    steps.append(
        "Result = if Table.RowCount(Selected) <> Table.RowCount(Typed) "
        'then error "Fact row count reconciliation failed" '
        "else if Table.RowCount(Table.SelectRows(Selected, "
        "each [ProductKey] = null or [CustomerKey] = null "
        "or [GeographyKey] = null)) > 0 "
        'then error "Missing dimension keys" else Selected'
    )

    return "let\n    " + "\n    ".join(steps) + "\nin\n    Result"


def date_query() -> str:
    """Build the complete calendar dimension."""
    steps = source_steps()
    steps[-1] += ","

    steps.extend(
        [
            "StartDate = Date.StartOfYear(List.Min(Typed[order_date])),",
            "EndDate = Date.EndOfYear(List.Max(Typed[order_date])),",
            "Dates = List.Dates(StartDate, "
            "Duration.Days(EndDate - StartDate) + 1, "
            "#duration(1, 0, 0, 0)),",
            'Calendar = Table.FromColumns({Dates}, {"Date"}),',
            'DateType = Table.TransformColumnTypes(Calendar, {{"Date", type date}}),',
            'Year = Table.AddColumn(DateType, "Year", '
            "each Date.Year([Date]), Int64.Type),",
            'Quarter = Table.AddColumn(Year, "Quarter", '
            'each "Q" & Text.From(Date.QuarterOfYear([Date])), '
            "type text),",
            'Month = Table.AddColumn(Quarter, "Month", '
            'each Date.MonthName([Date], "en-US"), type text),',
            'MonthNo = Table.AddColumn(Month, "MonthNumber", '
            "each Date.Month([Date]), Int64.Type),",
            'YearMonth = Table.AddColumn(MonthNo, "YearMonth", '
            'each Date.ToText([Date], "yyyy-MM"), type text),',
            'Result = Table.AddColumn(YearMonth, "YearMonthSort", '
            "each [Year] * 100 + [MonthNumber], Int64.Type)",
        ]
    )

    return "let\n    " + "\n    ".join(steps) + "\nin\n    Result"


def relationship(
    fact_key: str,
    dimension: str,
    dimension_key: str,
) -> str:
    """Generate a many-to-one relationship definition."""
    identifier = uuid5(
        NAMESPACE_URL,
        f"superstore/{dimension}/{fact_key}",
    )

    return "\n".join(
        [
            f"\trelationship {identifier}",
            f"\t\tfromColumn: FactSales.{fact_key}",
            f"\t\ttoColumn: {dimension}.{dimension_key}",
        ]
    )


def main() -> None:
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)

    sections = ["createOrReplace"]

    for name, (key, columns) in DIMENSIONS.items():
        model_columns = {
            key: "int64",
            **{column: "string" for column in columns},
        }

        sections.append(
            table_definition(
                name,
                model_columns,
                dimension_query(key, columns),
            )
        )

    sections.append(
        table_definition(
            "DimDate",
            {
                "Date": "dateTime",
                "Year": "int64",
                "Quarter": "string",
                "Month": "string",
                "MonthNumber": "int64",
                "YearMonth": "string",
                "YearMonthSort": "int64",
            },
            date_query(),
        )
    )

    sections.append(
        table_definition(
            "FactSales",
            {
                "row_id": "int64",
                "order_id": "string",
                "order_date": "dateTime",
                "ship_date": "dateTime",
                "ship_mode": "string",
                "ProductKey": "int64",
                "CustomerKey": "int64",
                "GeographyKey": "int64",
                "sales": "double",
                "quantity": "int64",
                "discount": "double",
                "profit": "double",
            },
            fact_query(),
            MEASURES,
        )
    )

    for name, (key, _) in DIMENSIONS.items():
        sections.append(relationship(key, name, key))

    sections.append(relationship("order_date", "DimDate", "Date"))

    sections.append(
        "\n".join(
            [
                "\trole 'Region Manager'",
                "\t\tmodelPermission: read",
                "",
                '\t\ttablePermission DimGeography = DimGeography[region] = "West"',
            ]
        )
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT.write_text(
        "\n\n".join(sections) + "\n",
        encoding="utf-8",
    )

    print("[PASS] TMDL script generated")
    print("[PASS] 5 table definitions")
    print("[PASS] 4 relationship definitions")
    print(f"[PASS] {len(MEASURES)} measure definitions")
    print("[PASS] 1 regional security role definition")
    print(f"\nOutput: {OUTPUT}")


if __name__ == "__main__":
    main()
