"""Native, editable PowerPoint charts and text with a constrained slide layout.

This worker module uses only python-pptx and standard library dependencies.
"""
import math
from io import BytesIO

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

W, H = 13.333, 7.5
NAVY = "14253D"
INK = "192C42"
TEAL = "087F80"
PALE = "EAF3F2"
MUTED = "4A647B"
WHITE = "FFFFFF"
BG = "F4F7FB"
RED = "A33D46"
AMBER = "94631C"
FONT = "Aptos"


def rgb(hex_color):
    return RGBColor.from_string(hex_color)


def rect(slide, x, y, w, h, fill, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    if line:
        shape.line.color.rgb = rgb(line)
    else:
        shape.line.fill.background()
    return shape


def txt(slide, text, x, y, w, h, size=18, color=INK, bold=False, align=None):
    text = str(text)
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = MSO_ANCHOR.TOP
    for i, line in enumerate(text.splitlines() or [""]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.name = FONT
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = rgb(color)
        p.space_after = Pt(2)
        if align is not None:
            p.alignment = align
    return shape


def display(e):
    value, unit = e["value"], e["unit"]
    if unit == "USD":
        return f"${value:,.2f}" if value >= 0 else f"-${abs(value):,.2f}"
    if unit == "%":
        return f"{value:,.2f}%"
    if unit == "count":
        return f"{value:,.0f}"
    return f"{value:,.2f}"


def short(text, chars):
    text = " ".join(str(text).split())
    return text if len(text) <= chars else text[:chars-1].rstrip() + "…"


def section(markdown, title):
    active, lines = False, []
    for line in markdown.splitlines():
        if line.startswith("## "):
            if active:
                break
            active = line[3:].strip().casefold() == title.casefold()
            continue
        if active and line.strip():
            lines.append(line.lstrip("- ").strip())
    return list(dict.fromkeys(lines))


def slide_base(p, title, scope, date):
    s = p.slides.add_slide(p.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(BG)
    rect(s, 0, 0, W, 0.10, TEAL)
    txt(s, title, 0.55, 0.30, 12.2, 0.67, 29, INK, True)
    rect(s, 0.55, 1.10, 12.23, 0.018, "CFDDE7")
    txt(s, f"MetricLoom BI  |  {short(scope, 50)}", 0.55, 7.12, 8.8, 0.24, 10, MUTED)
    txt(s, f"{date}  •  {len(p.slides):02d}", 9.7, 7.12, 3.07, 0.24, 10, MUTED, align=PP_ALIGN.RIGHT)
    return s


def card(s, e, x, y, w=3.9, h=1.65):
    rect(s, x, y, w, h, WHITE)
    rect(s, x, y, 0.06, h, TEAL)
    txt(s, short(e["label"], 55), x+0.20, y+0.18, w-0.40, 0.48, 14, MUTED, True)
    txt(s, display(e), x+0.20, y+0.72, w-0.40, 0.63, 26 if len(display(e)) < 15 else 21, INK, True)


def bullet_rows(s, items, x, y, w, row_h=0.80, size=18, limit=6):
    for i, item in enumerate(items[:limit]):
        rect(s, x, y + i*row_h + 0.11, 0.075, 0.32, TEAL)
        txt(s, short(item, 195), x+0.22, y+i*row_h, w-0.25, row_h-0.05, size)


def native_chart(s, data, x, y, w, h):
    chart_data = CategoryChartData()
    chart_data.categories = [short(v, 35) for v in data["labels"]]
    chart_data.add_series(data["unit"], data["values"])
    style = XL_CHART_TYPE.LINE_MARKERS if data["kind"] == "line" else XL_CHART_TYPE.BAR_CLUSTERED
    chart = s.shapes.add_chart(style, Inches(x), Inches(y), Inches(w), Inches(h), chart_data).chart
    chart.has_legend = False
    chart.has_title = False
    chart.chart_style = 10
    chart.value_axis.tick_labels.font.size = Pt(12)
    chart.category_axis.tick_labels.font.size = Pt(12)
    chart.value_axis.tick_labels.number_format = '$#,##0;-$#,##0' if data["unit"] == "USD" else '#,##0'
    chart.value_axis.has_major_gridlines = True
    # Bars must use a zero baseline; reserve space for editable value labels.
    low, high = min(data["values"]), max(data["values"])
    if data["kind"] == "bar":
        chart.value_axis.minimum_scale = min(0, low * 1.18)
        chart.value_axis.maximum_scale = max(1, high * 1.18)
    series = chart.series[0]
    if data["kind"] == "line":
        series.format.line.color.rgb = rgb(TEAL)
        series.format.line.width = Pt(3)
    else:
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = rgb(TEAL)
        series.format.line.fill.background()
        chart.category_axis.reverse_order = True
        plot = chart.plots[0]
        plot.has_data_labels = True
        plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        plot.data_labels.font.size = Pt(11)
        plot.data_labels.font.color.rgb = rgb(INK)
        plot.data_labels.number_format = '$#,##0;-$#,##0' if data["unit"] == "USD" else '#,##0'


def validate_payload(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("scope"), str):
        raise ValueError("Invalid reporting payload.")
    es = payload.get("evidence")
    if not isinstance(es, list) or not 1 <= len(es) <= 80:
        raise ValueError("Evidence is required.")
    ids = set()
    for e in es:
        if e["id"] in ids or not isinstance(e["value"], (int, float)) or not math.isfinite(e["value"]):
            raise ValueError("Duplicate or invalid evidence.")
        ids.add(e["id"])
    actions = payload["recommendations"]["actions"]
    if len(actions) > 30 or any(a["evidence_id"] not in ids for a in actions):
        raise ValueError("Recommendation evidence is invalid.")
    for c in payload.get("charts", []):
        if c["kind"] not in {"bar", "line"} or not 1 <= len(c["labels"]) == len(c["values"]) <= 12:
            raise ValueError("Invalid chart series.")
        if not all(isinstance(v, (float, int)) and math.isfinite(v) for v in c["values"]):
            raise ValueError("Invalid chart figures.")


def create_pptx(payload):
    validate_payload(payload)
    p = Presentation()
    p.slide_width, p.slide_height = Inches(W), Inches(H)
    scope, date = payload["scope"], payload["created"]
    evidence = {e["id"]: e for e in payload["evidence"]}
    summary = payload["summary"]
    rec = payload["recommendations"]
    # Cover
    s = p.slides.add_slide(p.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(NAVY)
    rect(s, 0, 0, 0.14, H, TEAL)
    txt(s, "MetricLoom BI", 0.78, 0.68, 11.5, 0.48, 22, "B5D9D8", True)
    txt(s, "Executive business report", 0.78, 2.05, 11.7, 1.13, 44, WHITE, True)
    txt(s, short(scope, 90), 0.80, 3.38, 11.5, 0.62, 24, "C4D6E4")
    rect(s, 0.80, 4.25, 1.75, 0.07, "27B4AC")
    txt(s, f"Report date: {date}\nP74 | Business intelligence workspace", 0.80, 5.22, 11.3, 1.02, 16, "C4D6E4")
    # Summary
    s = slide_base(p, "Executive summary", scope, date)
    txt(s, "Reporting method", 0.66, 1.35, 11.7, 0.35, 14, MUTED, True)
    txt(s, short(summary["source"] + (" | " + summary["model"] if summary.get("model") else ""), 105),
        0.66, 1.74, 11.8, 0.45, 19, TEAL, True)
    findings = section(summary["text"], "Executive overview") + section(summary["text"], "Significant findings")
    findings = list(dict.fromkeys(findings)) or [e["finding"] for e in list(evidence.values())[:4]]
    bullet_rows(s, findings, 0.67, 2.36, 11.9, 0.84, 18)
    # KPIs
    s = slide_base(p, "Key performance indicators", scope, date)
    preferred = ["sales", "profit", "margin", "gross_loss", "order_id", "customer_id",
                 "companies", "industries", "industry_top", "industry_share", "rows", "columns", "missing", "duplicates"]
    selected = [evidence[k] for k in preferred if k in evidence][:6]
    if not selected:
        selected = list(evidence.values())[:6]
    for idx, e in enumerate(selected):
        card(s, e, 0.58+(idx%3)*4.13, 1.55+(idx//3)*2.13, 3.91, 1.80)
    # Editable charts, one distinct view per chart for legibility.
    for chart in payload.get("charts", []):
        s = slide_base(p, chart["title"], scope, date)
        rect(s, 0.57, 1.37, 12.18, 5.35, WHITE)
        native_chart(s, chart, 0.82, 1.60, 11.70, 4.90)
        txt(s, "Observed totals only; no forecast or missing-period interpolation.", 0.72, 6.78, 11.8, 0.29, 11, MUTED)
    # Profitability or quality evidence
    selected = [evidence[k] for k in ("gross_loss", "high_discount_margin", "loss_products", "margin",
                                       "industry_share", "missing", "duplicates") if k in evidence][:6]
    if selected:
        s = slide_base(p, "Risks and performance indicators", scope, date)
        for idx, e in enumerate(selected):
            card(s, e, 0.58+(idx%3)*4.13, 1.55+(idx//3)*2.13, 3.91, 1.80)
    # Action cards, 3 per slide. Every action retained.
    actions = rec["actions"]
    for offset in range(0, len(actions), 2):
        s = slide_base(p, "Business recommendations" + (f" | {offset//2+1}" if len(actions)>2 else ""), scope, date)
        txt(s, short(rec["source"] + (" | " + rec["model"] if rec.get("model") else ""), 100),
            0.60, 1.22, 12.0, 0.33, 13, MUTED)
        for idx, action in enumerate(actions[offset:offset+2]):
            y = 1.72 + idx*2.52
            rect(s, 0.58, y, 12.15, 2.34, WHITE)
            priority = action["priority"]
            color = {"High": RED, "Medium": AMBER, "Low": TEAL}.get(priority, MUTED)
            rect(s, 0.58, y, 0.075, 2.34, color)
            txt(s, f"{priority.upper()}  |  {short(action['title'], 83)}", 0.77, y+0.10, 11.75, 0.36, 17, color, True)
            txt(s, short(action["supporting_metric"], 140), 0.77, y+0.49, 11.70, 0.32, 13, INK, True)
            txt(s, short(action["action"], 205), 0.77, y+0.83, 11.70, 0.58, 15, INK)
            txt(s, "Monitor: " + short(action["monitor"], 120), 0.77, y+1.43, 11.70, 0.30, 13, MUTED)
            txt(s, "Limitation: " + short(action.get("limitation", "No outcome is guaranteed."), 195), 0.77, y+1.78, 11.70, 0.48, 12, MUTED)
    # Methodology and limitations, paginate if needed.
    limitations = ["Data source: " + scope,
                   "Metrics calculated locally from the selected dataset.",
                   "Narrative and action ranking use only verified evidence; no AI-generated business figures.",
                   "Recommendations are proposed actions, not guaranteed outcomes."] + list(payload["limitations"])
    for offset in range(0, len(limitations), 8):
        s = slide_base(p, "Methodology and limitations" + (f" | {offset//8+1}" if len(limitations)>8 else ""), scope, date)
        bullet_rows(s, limitations[offset:offset+8], 0.70, 1.50, 11.75, 0.64, 16, limit=8)
    buffer = BytesIO()
    p.save(buffer)
    result = buffer.getvalue()
    reopened = Presentation(BytesIO(result))
    if len(reopened.slides) != len(p.slides):
        raise RuntimeError("Presentation reopen verification failed.")
    for slide in reopened.slides:
        for shape in slide.shapes:
            if shape.left < 0 or shape.top < 0 or shape.left + shape.width > reopened.slide_width + 2 or shape.top + shape.height > reopened.slide_height + 2:
                raise ValueError("Slide contains out-of-bounds shape.")
    return result
