"""One ordered series for both interactive and editable charts."""

from html import escape

import plotly.graph_objects as go

from .narrative import money, pct

NAVY = "102741"
TEAL = "087C78"
RED = "BC4B37"
SLATE = "41576D"
PALE = "EFF5F7"
WHITE = "FFFFFF"
LABEL = {
    "sales": "Revenue (USD)",
    "gross_loss": "Gross loss (USD)",
    "margin": "Profit margin (%)",
}


def series(item):
    return list(item["groups"]), [
        float(g[item["metric"]]) for g in item["groups"].values()
    ]


def cards(t):
    return [
        ("Revenue", money(t["sales"])),
        ("Net profit", money(t["profit"])),
        ("Profit margin", pct(t["margin"])),
        ("Orders", f"{t['orders']:,}"),
    ]


def figure(item):
    labels, values = series(item)
    margin = item["metric"] == "margin"
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker_color=["#" + (RED if v < 0 else TEAL) for v in values],
            text=[pct(v) if margin else money(v) for v in values],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>%{text}<extra></extra>",
        )
    )
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial", color="#" + NAVY, size=13),
        title=LABEL[item["metric"]],
        height=345,
        margin=dict(l=75, r=35, t=75, b=60),
        bargap=0.42,
        xaxis=dict(type="category", automargin=True),
        yaxis=dict(
            tickformat=".0%" if margin else "$,.0f",
            rangemode="tozero",
            zerolinecolor="#41576D",
        ),
    )
    if min(values) < 0:
        span = max(max(values), 0) - min(values)
        fig.update_yaxes(
            range=[min(values) - 0.18 * span, max(0, max(values)) + 0.15 * span]
        )
    return fig


STYLE = """*{box-sizing:border-box}body{margin:0;background:#eff5f7;color:#102741;font:16px/1.55 Arial;color-scheme:light}
main{width:min(1120px,94%);margin:auto;padding:32px 0}header,article,section{background:white;padding:clamp(18px,4vw,44px);margin-bottom:20px;border-radius:14px}
header{background:#102741;color:white}h1,h2{line-height:1.17;letter-spacing:-.035em;margin:14px 0}h1{font-size:clamp(32px,5vw,56px)}
h2{font-size:clamp(25px,3vw,36px)}small,b{color:#08736f;font-weight:bold}header small{color:#83e3ce}
nav,.cards{display:flex;gap:14px;flex-wrap:wrap;margin-top:24px}a{color:inherit;text-underline-offset:5px}
.cards div{flex:1;border-top:1px solid #68879b;padding-top:12px}.cards strong{display:block;font-size:24px}
.grid{display:grid;grid-template-columns:55% 1fr;gap:26px;align-items:center}.grid>div{min-width:0}
aside{background:#eff5f7;padding:22px;border-left:4px solid #08736f}summary{cursor:pointer}footer{padding:16px}
@media(max-width:800px){.grid{display:block}}@media print{article{break-inside:avoid}nav{display:none}}"""


def html(report, path):
    nav = "".join(
        f'<a href="#{i["id"]}">{i["id"]} {i["dimension"].title().replace("Band", "Discounts")}</a>'
        for i in report["insights"]
    )
    metrics = "".join(
        f"<div>{k}<strong>{v}</strong></div>" for k, v in cards(report["totals"])
    )
    parts = [
        f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MetricLoom BI | Retail performance</title><style>{STYLE}</style><main>
    <header><small>METRICLOOM BI &nbsp; / &nbsp; EXECUTIVE INTELLIGENCE STUDIO</small>
    <h1>Where should we protect margin?</h1>Historical Superstore review &nbsp; · &nbsp; {report["period"]}
    <div class="cards">{metrics}</div><nav>{nav}</nav></header>"""
    ]
    for n, item in enumerate(report["insights"]):
        chart = figure(item).to_html(
            full_html=False,
            include_plotlyjs=n == 0,
            div_id="chart-" + item["id"],
            config=dict(displaylogo=False, responsive=True),
        )
        x = {k: escape(str(v)) for k, v in item.items() if k != "groups"}
        parts.append(f"""<article id="{x["id"]}"><small>{x["id"]} &nbsp; / &nbsp; {x["question"]}</small>
        <h2>{x["headline"]}</h2><p>{x["evidence"]}</p><div class="grid"><div>{chart}</div>
        <aside><b>P{x["priority"]} &nbsp; · &nbsp; {x["owner"]}</b><p>{x["interpretation"]}</p>
        <strong>{x["action"]}</strong><p>Track {x["monitor"].lower()}.</p></aside></div>
        <details><summary>Interpretation limits</summary>{x["limitation"]}</details></article>""")
    parts.append(
        "<section><small>RECOMMENDED NEXT STEPS</small><h2>Review pricing and product mix first</h2><ol>"
    )
    for item in sorted(report["insights"], key=lambda entry: entry["priority"]):
        parts.append(
            f"<li><b>{escape(item['owner'])}</b> &nbsp; {escape(item['action'])}</li>"
        )
    parts.append("</ol></section>")
    parts.append("""<footer>Source · superstore_cleaned.csv &nbsp; / &nbsp; Margin = total profit ÷ total sales.
    Gross loss sums the absolute losses on negative-profit lines. Priorities are recommendations.
    <p><a href="executive.pptx">PowerPoint</a> · <a href="evidence.csv">Evidence CSV</a> · <a href="story.json">Story JSON</a></p></footer></main></html>""")
    path.write_text("".join(parts), encoding="utf-8")
