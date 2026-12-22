"""Build and validate native Excel BI and scenario analysis deliverables."""

import json
from pathlib import Path

import pandas as pd
import pythoncom
import pywintypes
import win32com.client

ROOT = Path(__file__).resolve().parents[2]

WEEK = ROOT / "week-03-data-visualization-dashboards"

SOURCE = (
    ROOT / "week-02-python-data-analysis" / "outputs" / "exports" / "clean_data.csv"
)

OUTPUT = WEEK / "excel" / "Superstore_Excel_Analysis.xlsx"

REPORT = WEEK / "reports" / "excel_validation.json"

EXPECTED_ROWS = 9994
EXPECTED_REVENUE = 2297200.86
EXPECTED_PROFIT = 286397.02

XL_DATABASE = 1
XL_ROW_FIELD = 1
XL_COLUMN_FIELD = 2
XL_SUM = -4157
XL_COLUMN_CLUSTERED = 51
XL_XLSX = 51

MONEY = '"$"#,##0.00'

SCENARIOS = [
    ("Low Discount - 5%", 0.05),
    ("Base Discount - 10%", 0.10),
    ("High Discount - 15%", 0.15),
]


def rgb(red: int, green: int, blue: int) -> int:
    """Convert RGB values to Microsoft Office color format."""
    return red + green * 256 + blue * 65536


def prepare_data() -> pd.DataFrame:
    """Load, validate and enrich the Superstore dataset."""
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)

    df = pd.read_csv(
        SOURCE,
        dtype={"postal_code": str},
    )

    dates = pd.to_datetime(
        df["order_date"],
        errors="raise",
    )

    if df.shape != (EXPECTED_ROWS, 21):
        raise ValueError(f"Unexpected source shape: {df.shape}")

    if df.isna().any().any():
        raise ValueError("Missing values detected.")

    if df.duplicated().any():
        raise ValueError("Duplicate transactions detected.")

    if not df["row_id"].is_unique:
        raise ValueError("Transaction row IDs are not unique.")

    if (
        not df["discount"]
        .between(
            0,
            1,
            inclusive="left",
        )
        .all()
    ):
        raise ValueError("Invalid discount values detected.")

    if round(df["sales"].sum(), 2) != EXPECTED_REVENUE:
        raise ValueError("Revenue reconciliation failed.")

    if round(df["profit"].sum(), 2) != EXPECTED_PROFIT:
        raise ValueError("Profit reconciliation failed.")

    df["Year"] = dates.dt.year
    df["Quarter"] = "Q" + dates.dt.quarter.astype(str)

    print("[PASS] Source dataset validated")

    return df


def style_title(sheet, address: str, title: str) -> None:
    """Apply consistent corporate title formatting."""
    area = sheet.Range(address)

    area.Merge()
    area.Value = title

    area.Interior.Color = rgb(15, 52, 75)
    area.Font.Color = rgb(255, 255, 255)
    area.Font.Bold = True
    area.Font.Size = 20
    area.RowHeight = 36


def write_source(sheet, df: pd.DataFrame) -> None:
    """Write the validated source data into Excel."""
    headers = tuple(df.columns)

    records = tuple(df.itertuples(index=False, name=None))

    rows = len(df) + 1
    columns = len(headers)

    sheet.Range(
        sheet.Cells(1, 1),
        sheet.Cells(1, columns),
    ).Value = (headers,)

    # Preserve postal codes as text.
    sheet.Range(
        sheet.Cells(2, 12),
        sheet.Cells(rows, 12),
    ).NumberFormat = "@"

    sheet.Range(
        sheet.Cells(2, 1),
        sheet.Cells(rows, columns),
    ).Value = records

    # Source sales are already discounted.
    # Estimate gross revenue before the historical discount.
    gross_column = columns + 1

    sheet.Cells(1, gross_column).Value = "EstimatedGrossSales"

    sheet.Range(
        sheet.Cells(2, gross_column),
        sheet.Cells(rows, gross_column),
    ).FormulaR1C1 = "=RC18/(1-RC20)"

    sheet.Range("A1:X1").Font.Bold = True

    sheet.Range("A1:X1").Interior.Color = rgb(15, 52, 75)

    sheet.Range("A1:X1").Font.Color = rgb(255, 255, 255)

    sheet.Range("A1:X1").AutoFilter()

    sheet.Columns("A:X").AutoFit()

    sheet.Columns("R").NumberFormat = MONEY
    sheet.Columns("T").NumberFormat = "0.00%"
    sheet.Columns("U").NumberFormat = MONEY
    sheet.Columns("X").NumberFormat = MONEY

    print("[PASS] Source worksheet populated")


def configure_pivot(pivot) -> None:
    """Configure the native region/category cross-tab."""
    pivot.ManualUpdate = True

    try:
        region = pivot.PivotFields("region")
        region.Orientation = XL_ROW_FIELD
        region.Position = 1

        category = pivot.PivotFields("category")
        category.Orientation = XL_COLUMN_FIELD
        category.Position = 1

        revenue = pivot.AddDataField(
            pivot.PivotFields("sales"),
            "Total Revenue",
            XL_SUM,
        )

        revenue.NumberFormat = MONEY

        pivot.RowGrand = True
        pivot.ColumnGrand = True

    finally:
        pivot.ManualUpdate = False

    pivot.RefreshTable()


def get_pivot_layout(chart):
    """Return PivotLayout if Excel identifies a native PivotChart."""
    try:
        return chart.PivotLayout
    except pywintypes.com_error:
        return None


def create_pivot_chart(dashboard, pivot):
    """Create and verify a chart based on an existing PivotTable."""
    dashboard.Activate()

    # Excel must have a cell inside the PivotTable selected.
    pivot.TableRange1.Cells(1, 1).Select()

    try:
        shape = dashboard.Shapes.AddChart2(
            -1,
            XL_COLUMN_CLUSTERED,
            20,
            260,
            690,
            320,
        )

        chart = shape.Chart

    except pywintypes.com_error:
        # Compatibility fallback for Excel chart creation.
        chart_object = dashboard.ChartObjects().Add(
            20,
            260,
            690,
            320,
        )

        chart = chart_object.Chart
        chart.ChartType = XL_COLUMN_CLUSTERED

        chart.SetSourceData(pivot.TableRange1)

    layout = get_pivot_layout(chart)

    if layout is None:
        try:
            chart.SetSourceData(pivot.TableRange1)
        except pywintypes.com_error:
            pass

        layout = get_pivot_layout(chart)

    native = layout is not None

    if not native:
        # Exclude the grand-total row and column from a
        # regular chart if native PivotChart creation is unavailable.
        table = pivot.TableRange1

        chart_range = table.Offset(1, 0).Resize(
            table.Rows.Count - 2,
            table.Columns.Count - 1,
        )

        chart.SetSourceData(chart_range)

    chart.HasTitle = True

    chart.ChartTitle.Text = "Revenue by Region and Category"

    if native:
        print("[PASS] Native PivotChart created")
    else:
        print(
            "[WARNING] PivotTable-linked chart created. "
            "Native PivotChart verification pending."
        )

    return chart, native


def create_slicer(
    workbook,
    dashboard,
    pivot,
    chart,
    native_chart: bool,
    field: str,
    left: int,
) -> None:
    """Create a native slicer with Excel compatibility handling."""
    try:
        cache = workbook.SlicerCaches.Add2(
            pivot,
            field,
            f"SlicerCache_{field}",
        )

    except (AttributeError, pywintypes.com_error):
        cache = workbook.SlicerCaches.Add(
            pivot,
            field,
            f"SlicerCache_{field}",
        )

    if native_chart:
        layout = get_pivot_layout(chart)

        if layout is not None:
            chart_pivot = layout.PivotTable

            if chart_pivot.Name != pivot.Name:
                cache.PivotTables.AddPivotTable(chart_pivot)

    cache.Slicers.Add(
        dashboard,
        pythoncom.Missing,
        f"Slicer_{field}",
        field,
        75,
        left,
        140,
        180,
    )

    print(f"[PASS] {field} slicer created")


def build_dashboard(
    workbook,
    dashboard,
    df: pd.DataFrame,
) -> dict:
    """Generate the native Excel pivot dashboard."""
    style_title(
        dashboard,
        "A1:N1",
        "SUPERSTORE | SALES PERFORMANCE",
    )

    dashboard.Range("A3").Value = "Source: Validated Superstore Sales"

    dashboard.Range("A4").Value = "Region and Category Revenue"

    dashboard.Columns("A:F").ColumnWidth = 18

    source_range = f"'Data'!R1C1:R{len(df) + 1}C24"

    cache = workbook.PivotCaches().Create(
        XL_DATABASE,
        source_range,
        5,
    )

    # Corrected workflow:
    # create and configure the PivotTable FIRST.
    dashboard.Activate()

    pivot = cache.CreatePivotTable(
        dashboard.Range("A7"),
        "RegionCategoryRevenue",
    )

    configure_pivot(pivot)

    pivot.TableStyle2 = "PivotStyleMedium9"

    print("[PASS] Native PivotTable created")

    # Validate the visible PivotTable grand total.
    table = pivot.TableRange1

    total = float(
        table.Cells(
            table.Rows.Count,
            table.Columns.Count,
        ).Value
    )

    if round(total, 2) != EXPECTED_REVENUE:
        raise ValueError(f"PivotTable revenue mismatch: {total}")

    print(f"[PASS] Pivot revenue reconciled: ${total:,.2f}")

    chart, native_chart = create_pivot_chart(
        dashboard,
        pivot,
    )

    create_slicer(
        workbook,
        dashboard,
        pivot,
        chart,
        native_chart,
        "Year",
        740,
    )

    create_slicer(
        workbook,
        dashboard,
        pivot,
        chart,
        native_chart,
        "Quarter",
        900,
    )

    dashboard.Activate()

    workbook.Application.ActiveWindow.DisplayGridlines = False

    return {
        "native_pivot_table": True,
        "native_pivot_chart": native_chart,
        "year_slicer": True,
        "quarter_slicer": True,
        "pivot_revenue": round(total, 2),
        "pivot_revenue_reconciliation": True,
    }


def build_scenarios(
    workbook,
    sheet,
    df: pd.DataFrame,
) -> dict:
    """Create and test three native Excel discount scenarios."""
    style_title(
        sheet,
        "A1:H1",
        "DISCOUNT WHAT-IF ANALYSIS",
    )

    last_row = len(df) + 1

    sheet.Range("A3").Value = "Estimated gross revenue"

    sheet.Range("B3").Formula = f"=SUM(Data!X2:X{last_row})"

    sheet.Range("A4").Value = "Actual historical revenue"

    sheet.Range("B4").Formula = f"=SUM(Data!R2:R{last_row})"

    sheet.Range("A5").Value = "Scenario discount rate"
    sheet.Range("B5").Value = 0.10

    sheet.Range("A6").Value = "Scenario revenue"
    sheet.Range("B6").Formula = "=B3*(1-B5)"

    sheet.Range("A7").Value = "Difference vs historical revenue"

    sheet.Range("B7").Formula = "=B6-B4"

    sheet.Range("B3:B4").NumberFormat = MONEY
    sheet.Range("B5").NumberFormat = "0%"
    sheet.Range("B6:B7").NumberFormat = MONEY

    sheet.Range("B5").Interior.Color = rgb(220, 237, 250)

    sheet.Range("A6:B6").Font.Bold = True

    sheet.Range("A6:B6").Interior.Color = rgb(220, 240, 230)

    scenarios = sheet.Scenarios()

    for name, rate in SCENARIOS:
        scenarios.Add(
            name,
            sheet.Range("B5"),
            (rate,),
            "Fixed-quantity discount sensitivity analysis.",
            False,
            False,
        )

    sheet.Range("D4:F4").Value = (
        (
            "Scenario",
            "Discount",
            "Expected Revenue",
        ),
    )

    sheet.Range("D4:F4").Font.Bold = True

    sheet.Range("D4:F4").Interior.Color = rgb(15, 52, 75)

    sheet.Range("D4:F4").Font.Color = rgb(255, 255, 255)

    for row, (name, rate) in enumerate(
        SCENARIOS,
        start=5,
    ):
        sheet.Cells(row, 4).Value = name
        sheet.Cells(row, 5).Value = rate

        sheet.Cells(row, 6).Formula = f"=$B$3*(1-E{row})"

    sheet.Range("E5:E7").NumberFormat = "0%"
    sheet.Range("F5:F7").NumberFormat = MONEY

    sheet.Range("A10").Value = (
        "Assumption: quantities and pre-discount prices remain constant."
    )

    sheet.Range("A11").Value = (
        "Gross revenue is estimated from sales / (1 - historical discount)."
    )

    sheet.Columns("A").ColumnWidth = 38
    sheet.Columns("B").ColumnWidth = 22
    sheet.Columns("D").ColumnWidth = 28
    sheet.Columns("E:F").ColumnWidth = 22

    chart_object = sheet.ChartObjects().Add(
        20,
        260,
        680,
        300,
    )

    chart = chart_object.Chart
    chart.ChartType = XL_COLUMN_CLUSTERED

    series = chart.SeriesCollection().NewSeries()
    series.Name = "Expected Revenue"

    series.XValues = sheet.Range("D5:D7")
    series.Values = sheet.Range("F5:F7")

    chart.HasTitle = True

    chart.ChartTitle.Text = "Revenue Impact of Discount Scenarios"

    # Independently validate all three native scenarios.
    expected_gross = (df["sales"] / (1 - df["discount"])).sum()

    results = []

    for name, rate in SCENARIOS:
        scenarios.Item(name).Show()

        workbook.Application.Calculate()

        actual_discount = float(sheet.Range("B5").Value)

        actual_revenue = float(sheet.Range("B6").Value)

        expected_revenue = float(expected_gross * (1 - rate))

        if abs(actual_discount - rate) > 1e-9:
            raise ValueError(f"Scenario discount mismatch: {name}")

        if abs(actual_revenue - expected_revenue) > 0.01:
            raise ValueError(f"Scenario revenue mismatch: {name}")

        results.append(
            {
                "scenario": name,
                "discount": rate,
                "expected_revenue": round(
                    expected_revenue,
                    2,
                ),
                "excel_revenue": round(
                    actual_revenue,
                    2,
                ),
                "status": "PASS",
            }
        )

        print(f"[PASS] {name}: ${actual_revenue:,.2f}")

    scenarios.Item("Base Discount - 10%").Show()

    workbook.Application.Calculate()

    # Create native Excel Scenario Manager summary.
    scenarios.CreateSummary(
        1,
        sheet.Range("B6:B7"),
    )

    if scenarios.Count != 3:
        raise ValueError("Expected three native scenario entries.")

    print("[PASS] Three native scenarios created")
    print("[PASS] Scenario summary generated")
    print("[PASS] Scenario impact chart created")

    return {
        "native_scenario_count": int(scenarios.Count),
        "scenario_summary_created": True,
        "scenario_chart_created": True,
        "scenario_reconciliation": True,
        "estimated_gross_revenue": round(
            float(expected_gross),
            2,
        ),
        "scenarios": results,
    }


def main() -> None:
    """Execute and validate the complete Excel workflow."""
    df = prepare_data()

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if OUTPUT.exists():
        raise FileExistsError(
            f"Output already exists: {OUTPUT}. Back it up before regenerating."
        )

    excel = None
    workbook = None

    pythoncom.CoInitialize()

    try:
        excel = win32com.client.DispatchEx("Excel.Application")

        excel.Visible = False
        excel.DisplayAlerts = False
        excel.ScreenUpdating = False

        workbook = excel.Workbooks.Add(-4167)

        dashboard = workbook.Worksheets(1)
        dashboard.Name = "Executive Dashboard"

        data = workbook.Worksheets.Add()
        data.Name = "Data"

        scenario = workbook.Worksheets.Add()
        scenario.Name = "Scenario Model"

        write_source(data, df)

        dashboard_results = build_dashboard(
            workbook,
            dashboard,
            df,
        )

        scenario_results = build_scenarios(
            workbook,
            scenario,
            df,
        )

        dashboard.Activate()

        workbook.SaveAs(
            str(OUTPUT),
            XL_XLSX,
        )

        if not OUTPUT.is_file():
            raise FileNotFoundError(OUTPUT)

        validation = {
            "source_rows": len(df),
            "source_revenue": float(round(df["sales"].sum(), 2)),
            "source_profit": float(round(df["profit"].sum(), 2)),
            "dashboard": dashboard_results,
            "scenario_model": scenario_results,
            "workbook": OUTPUT.name,
            "workbook_size_bytes": OUTPUT.stat().st_size,
            "status": (
                "PASS" if dashboard_results["native_pivot_chart"] else "PARTIAL_PASS"
            ),
        }

        REPORT.write_text(
            json.dumps(validation, indent=2),
            encoding="utf-8",
        )

        print("\n" + "=" * 60)
        print("EXCEL WORKBOOK GENERATION")
        print("=" * 60)

        print(f"Transactions: {len(df):,}")
        print(f"Revenue: ${EXPECTED_REVENUE:,.2f}")
        print("Scenario count: 3")
        print(f"Workbook: {OUTPUT}")
        print(f"Validation report: {REPORT}")

        print(f"EXCEL GENERATION: {validation['status']}")

    finally:
        try:
            if workbook is not None:
                workbook.Close(False)

        finally:
            try:
                if excel is not None:
                    excel.Quit()

            finally:
                pythoncom.CoUninitialize()


if __name__ == "__main__":
    main()
