"""Widescreen management briefing with embedded, editable chart workbooks."""

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION
from pptx.util import Inches as inch
from pptx.util import Pt

from .charts import LABEL, NAVY, PALE, RED, SLATE, TEAL, WHITE, cards, series
from .narrative import money

rgb = RGBColor.from_string


def box(s, x, y, w, h, text, size=16, color=NAVY, bold=False, fill=None):
    shape = s.shapes.add_textbox(*map(inch, (x, y, w, h)))
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(fill)
    frame = shape.text_frame
    frame.auto_size = None
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = inch(0.12)
    frame.margin_top = frame.margin_bottom = inch(0.04)
    p = frame.paragraphs[0]
    p.text = text
    p.font.name = "Calibri"
    p.font.size = Pt(size)
    p.font.bold = bold
    p.font.color.rgb = rgb(color)


def plot(s, item):
    labels, values = series(item)
    data = CategoryChartData()
    data.categories = labels
    fmt = "0.0%" if item["metric"] == "margin" else '"$"#,##0'
    data.add_series(LABEL[item["metric"]], values, number_format=fmt)
    chart = s.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        inch(0.58),
        inch(2.62),
        inch(7.05),
        inch(3.86),
        data,
    ).chart
    chart.has_legend = False
    chart.has_title = False
    chart.series[0].invert_if_negative = False
    chart.font.name = "Calibri"
    chart.font.size = Pt(12)
    chart.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    chart.value_axis.tick_labels.number_format = fmt
    chart.value_axis.has_major_gridlines = True
    chart.value_axis.major_gridlines.format.line.color.rgb = rgb("D6E1E9")
    for pt, v in zip(chart.series[0].points, values):
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(RED if v < 0 else TEAL)
    # Explicit point overrides prevent some renderers from mirroring losses.
    from pptx.oxml.xmlchemy import OxmlElement

    for point in chart.series[0]._ser.xpath("c:dPt"):
        tag = OxmlElement("c:invertIfNegative")
        tag.set("val", "0")
        point.insert(1, tag)
    bars = chart.plots[0]
    bars.gap_width = 78
    bars.has_data_labels = True
    bars.data_labels.number_format = "0.00%" if item["dimension"] == "band" else fmt
    bars.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    bars.data_labels.font.size = Pt(12)


def deck(report, path):
    prs = Presentation()
    prs.slide_width, prs.slide_height = inch(13.33333), inch(7.5)

    def page(label, title, dark=False):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = rgb(NAVY if dark else WHITE)
        accent = "80E6D1" if dark else TEAL
        box(
            s,
            0.54,
            0.31,
            12.2,
            0.36,
            "METRICLOOM BI     /     " + label.upper(),
            12,
            accent,
            True,
        )
        box(s, 0.54, 0.84, 12.3, 1.03, title, 29, WHITE if dark else NAVY, True)
        box(
            s,
            0.54,
            6.93,
            12.3,
            0.35,
            f"Superstore   /   superstore_cleaned.csv      •      {report['period']}                                    P74     /     {len(prs.slides):02}",
            11,
            "C2D9E7" if dark else SLATE,
        )
        return s

    t = report["totals"]
    items = report["insights"]
    s = page("Executive Intelligence Studio", "Where should we protect margin?", True)
    box(s, 0.54, 2, 12, 1, "Historical retail performance    /    2014–2017", 23, WHITE)
    box(
        s, 0.54, 3.47, 11.5, 1.2, f"{money(t['profit'])} net profit", 38, "80E6D1", True
    )
    box(
        s,
        0.54,
        4.68,
        11.6,
        1.1,
        f"{money(t['gross_loss'])} in gross losses across {t['loss_lines']:,} order lines. Which pricing and product decisions deserve closer review?",
        21,
        WHITE,
    )
    s = page("Executive summary", "Sales, profitability and exposure to loss")
    for i, (k, v) in enumerate(cards(t)):
        x = 0.57 + 3.08 * i
        box(s, x, 1.93, 2.93, 0.5, k, 15, TEAL, True, PALE)
        box(s, x, 2.43, 2.93, 0.68, v, 21, NAVY, True, PALE)
    box(
        s,
        0.54,
        3.43,
        12,
        0.55,
        f"{t['lines']:,} order lines   /   {t['customers']:,} customers   /   {money(t['aov'])} average order value",
        18,
        SLATE,
    )
    for j, item in enumerate(items[2:]):
        box(
            s,
            0.54,
            4.27 + j * 0.67,
            12.2,
            0.59,
            item["id"] + "     " + item["headline"],
            18,
            NAVY,
            True,
        )
    for i in items:
        s = page(i["id"] + "   /   " + i["question"], i["headline"])
        box(s, 0.54, 1.82, 12.2, 0.48, i["evidence"], 17, SLATE)
        box(s, 0.54, 2.31, 7, 0.34, LABEL[i["metric"]], 13, TEAL, True)
        plot(s, i)
        box(s, 7.94, 2.48, 4.86, 0.48, i["owner"], 16, TEAL, True, PALE)
        box(s, 7.94, 2.96, 4.86, 1.29, i["interpretation"], 15, NAVY, False, PALE)
        box(s, 7.94, 4.25, 4.86, 1.42, i["action"], 16, NAVY, True, PALE)
        box(s, 7.94, 5.67, 4.86, 1.02, i["limitation"], 13, SLATE, False, PALE)
    s = page("Action plan", "Start with pricing, product mix and loss exposure")
    for n, i in enumerate(sorted(items, key=lambda x: x["priority"])):
        y = 1.88 + n * 0.95
        fill = PALE if n % 2 == 0 else WHITE
        box(
            s,
            0.56,
            y,
            2.78,
            0.93,
            f"P{i['priority']}   {i['owner']}",
            14,
            TEAL,
            True,
            fill,
        )
        box(s, 3.34, y, 6.03, 0.93, i["action"], 14, NAVY, False, fill)
        box(
            s,
            9.37,
            y,
            3.43,
            0.93,
            "Track " + i["monitor"].lower(),
            14,
            SLATE,
            False,
            fill,
        )
    s = page("Methods and limits", "Review the evidence before changing policy", True)
    for n, (label, body) in enumerate(
        [
            (
                "Scope",
                "Historical order lines only. Each order and customer is counted once within the selected group.",
            ),
            (
                "Margin",
                "Divide total profit by total sales. A zero sales denominator gives an undefined result.",
            ),
            (
                "Loss exposure",
                f"Gross loss excludes profitable lines. {t['loss_products']:,} product IDs had negative total profit across all their lines.",
            ),
            (
                "Decision",
                "Use a controlled pilot to check price changes. Compare units and margin before expanding the policy.",
            ),
        ]
    ):
        y = 1.93 + n * 1.13
        box(s, 0.54, y, 2.65, 0.88, label, 18, "80E6D1", True)
        box(s, 3.27, y, 9.46, 0.98, body, 17, WHITE)
    prs.save(path)
