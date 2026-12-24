"""Week 6 Day 4. Compare local Vanna with live Superset and publish a local report."""

import csv
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from html import escape
from pathlib import Path

SCRIPT = Path(__file__).resolve()
W = SCRIPT.parents[1]
DB = W.parent / "database/internship.db"
VANNA = Path.home() / "Vanna AI/.venv/Scripts/python.exe"
STORE = W / "reports/environment/chroma_day02"
METRICS = {"Revenue": 1, "Profit": 2, "Orders": 3, "Customers": 4, "Avg. order": 6}
COLLECTION = "w6-domain-24d6ecea44e19447"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(value):
    require(type(value) in (float, int) and math.isfinite(value), "Invalid number")
    return value


def compare(name, actual, target):
    tolerance = 0 if name in ("Orders", "Customers") else 0.005
    require(
        math.isclose(number(actual), number(target), rel_tol=0, abs_tol=tolerance),
        f"{name} mismatch: {actual} vs {target}",
    )


def test_reconciliation():
    compare("Revenue", 12.341, 12.34)
    for name, value in [
        ("Orders", 12.001),
        ("Revenue", 12.01),
        ("Profit", float("nan")),
    ]:
        try:
            compare(name, value, 12)
        except ValueError:
            continue
        raise AssertionError("Invalid result accepted")


def test_periods():
    trend = {f"{y}-{m:02d}": 1 for y in range(2014, 2018) for m in range(1, 13)}
    assert annual(trend)[2017] == 12
    trend.pop("2015-04")
    try:
        annual(trend)
    except ValueError:
        return
    raise AssertionError("Missing month accepted")


def annual(trend):
    expected = {f"{y}-{m:02d}" for y in range(2014, 2018) for m in range(1, 13)}
    require(set(trend) == expected, "Expected all 48 months from 2014 to 2017")
    return {
        y: math.fsum(number(trend[f"{y}-{m:02d}"]) for m in range(1, 13))
        for y in range(2014, 2018)
    }


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def generate(path):
    """Runs only under the Vanna interpreter. No generated SQL goes to PostgreSQL."""
    import chromadb
    from chromadb.config import Settings
    from train_day02 import Trained

    from day01.database import connect, scalar, schema, validate
    from day01.generator import MODEL, api
    from day01.reference import QUESTIONS

    require((STORE / "chroma.sqlite3").is_file(), "Missing Day 2 Chroma database")
    require(
        MODEL in {m["name"] for m in api("tags")["models"]}, "Ollama model unavailable"
    )
    client = chromadb.PersistentClient(
        path=str(STORE), settings=Settings(anonymized_telemetry=False)
    )
    index = client.get_collection(COLLECTION, embedding_function=None)
    require(index.count() >= 6, "Incomplete domain index")
    rows = []
    with closing(connect(DB)) as db:
        engine = Trained(schema(db), index)
        for name, idx in METRICS.items():
            question = QUESTIONS[idx]
            sql = engine.generate_sql(question=question, allow_llm_to_see_data=False)
            validate(sql)
            value = number(scalar(db, sql))
            print("[Vanna]", name, value, flush=True)
            rows.append(
                {"metric": name, "question": question, "sql": sql, "vanna": value}
            )
    save(path, rows)


def live():
    """Reuse Day 3 credential handling, chart execution and SQLite reference checks."""
    import finalize_day03 as f

    require(f.W.resolve() == W and f.SOURCE.resolve() == DB.resolve(), "Wrong source")
    require(f.sha(DB) == f.d.INFO["source_sha256"], "SQLite source changed since Day 3")
    f.d.client = f.Superset(f.read_keys(f.ENV)["P74_ADMIN"])
    f.current()
    charts, filtered, west = f.reconcile()
    require(len(charts) == 12 and len(filtered) == 6, "Incomplete chart validation")
    compare("Revenue", west, charts["Revenue by region"]["West"])
    return charts, filtered, f.API + "/superset/dashboard/" + f.d.SLUG + "/"


def reconcile(rows, charts):
    require([r["metric"] for r in rows] == list(METRICS), "Missing or duplicate answer")
    for row in rows:
        name = row["metric"]
        (value,) = charts[name].values()
        compare(name, row["vanna"], value)
        row["superset"] = value
        print("[MATCH]", name, value)
    years = annual(charts["Monthly revenue"])
    revenue = rows[0]["vanna"]
    compare("Revenue", math.fsum(years.values()), revenue)
    compare("Revenue", math.fsum(charts["Revenue by region"].values()), revenue)
    (margin,) = charts["Profit margin"].values()
    require(
        math.isclose(margin, rows[1]["vanna"] / revenue, abs_tol=1e-7),
        "Margin mismatch",
    )
    return years, margin


def render(rows, charts, years, margin, url, stamp):
    """Self-contained local report with a toggle for the underlying SQL."""

    def money(v):
        return f"${v:,.2f}"

    def bars(series):
        high = max(series.values())
        return "".join(
            f'<div class="bar"><span>{escape(str(k))}</span><i style="width:{v / high * 100:.2f}%"></i><b>{money(v)}</b></div>'
            for k, v in series.items()
        )

    regions = dict(
        sorted(charts["Revenue by region"].items(), key=lambda pair: -pair[1])
    )
    losses = charts["Profit by subcategory"]
    worst = min(losses, key=losses.get)
    growth = years[2017] / years[2016] - 1
    cards = ""
    audit = ""
    for row in rows:
        name, val = row["metric"], row["vanna"]
        display = f"{val:,.0f}" if name in ("Orders", "Customers") else money(val)
        cards += f"<article>{name}<strong>{display}</strong></article>"
        audit += (
            f"<tr><td>{escape(row['question'])}<code>{escape(row['sql'])}</code></td>"
            f"<td>{val:,.4f}</td><td>{row['superset']:,.4f}</td><td>Matched</td></tr>"
        )
    cards += f"<article>Profit margin<strong>{margin:.2%}</strong></article>"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<title>Superstore | Executive review</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#eef3f5;color:#142c42;font:17px/1.5 Segoe UI,Arial}}
main{{max-width:1500px;margin:auto;padding:34px}}header{{background:#102d43;color:white;padding:26px 32px;border-radius:15px}}
h1{{margin:4px 0;font-size:35px}}small{{color:#75e6cf;letter-spacing:2px}}h2{{margin:0 0 15px;font-size:21px}}
section,article{{background:white;padding:22px;border-radius:13px;box-shadow:0 2px 5px #132b4010}}
.grid,.pair{{display:grid;gap:14px;margin:18px 0;grid-template-columns:repeat(6,1fr)}}.pair{{grid-template-columns:1fr 1fr}}
article{{padding:17px;color:#425966;border-top:4px solid #14847c}}strong{{display:block;font-size:24px;color:#102d43}}
.bar{{display:grid;grid-template-columns:78px 1fr 132px;align-items:center;margin:15px 0}}i{{background:#12857e;height:16px;border-radius:3px}}
.bar b{{text-align:right}}.pair section+section i{{background:#3567a7}}
button,a{{display:inline-block;background:#d4f5ec;color:#114c4b;border:0;padding:10px 16px;border-radius:7px;font:inherit;cursor:pointer;text-decoration:none;margin:16px 8px 0 0}}
table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;padding:14px;border-bottom:1px solid #dde7ed}}
td:last-child{{color:#08705c;font-weight:bold}}code{{display:block;color:#405b73;font-size:14px;overflow-wrap:anywhere}}
footer{{padding:14px;color:#496576}}@media(max-width:1100px){{.grid{{grid-template-columns:repeat(2,1fr)}}.pair{{grid-template-columns:1fr}}}}
</style><main><header><small>CYNARIS SOLUTIONS &nbsp; / &nbsp; P74 &nbsp; / &nbsp; WEEK 06</small>
<h1>Superstore sales and profitability</h1>January 2014 – December 2017 · USD · {stamp}
<br><button id="toggle" onclick="document.getElementById('summary').hidden=!document.getElementById('summary').hidden;document.getElementById('audit').hidden=!document.getElementById('audit').hidden;this.textContent=document.getElementById('audit').hidden?'Inspect SQL':'Executive view'">Inspect SQL</button>
<a href="{escape(url, quote=True)}">Filter in Superset ↗</a><a download href="day04_metrics.csv">Download CSV</a></header>
<div id="summary"><div class="grid">{cards}</div><div class="pair"><section><h2>Annual revenue</h2>{bars(years)}</section>
<section><h2>Regional revenue</h2>{bars(regions)}</section></div>
<section><h2>Management priorities</h2>Revenue changed by <b>{growth:+.1%}</b> in 2017 versus 2016.
{escape(next(iter(regions)))} contributed {max(regions.values()) / sum(regions.values()):.1%} of total sales.
Compare its category mix with the lowest-revenue region before reallocating sales resources.
<p>{escape(worst)} recorded the lowest profit at <b>{money(losses[worst])}</b>.
Review discounts and shipping costs on these orders before changing prices.</p></section></div>
<div id="audit" hidden><section style="margin-top:18px"><h2>Integration check · 5 of 5 values matched</h2>
<table><thead><tr><th>Question and generated SQL</th><th>Vanna / SQLite</th><th>Superset / PostgreSQL</th><th>Result</th></tr></thead>
<tbody>{audit}</tbody></table><p>12 chart queries and 6 filtered KPI checks passed. Filter set: West, Technology, Consumer, 2017.</p></section></div>
<footer>Snapshot of all regions · Filters apply in Superset only · Profit margin comes from Superset and is checked against profit ÷ sales.</footer></main></html>"""


def capture(path, folder):
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as pw:
        for channel in ("msedge", "chrome", None):
            try:
                browser = pw.chromium.launch(channel=channel, headless=True)
                break
            except Error:
                continue
        else:
            raise RuntimeError("Playwright could not launch Edge, Chrome or Chromium")
        try:
            page = browser.new_page(viewport={"width": 1500, "height": 960})
            page.goto(path.as_uri())
            require(page.locator("article").count() == 6, "Missing cards")
            for name, selector in [
                ("01_executive_reporting", "#summary"),
                ("02_integration_validation", "#audit"),
            ]:
                if selector == "#audit":
                    page.click("#toggle")
                    require(
                        page.locator("tbody tr").count() == 5, "Missing SQL records"
                    )
                page.locator(selector).wait_for(state="visible")
                page.locator("main").screenshot(path=str(folder / f"W6D4_{name}.png"))
        finally:
            browser.close()


def main():
    require(
        SCRIPT == W / "scripts/day04.py" and W.name == "week-06",
        "Save in week-06/scripts/day04.py",
    )
    require(
        DB.is_file() and VANNA.is_file(), "Check database and Vanna interpreter paths"
    )
    env = dict(
        os.environ,
        PYTHONPATH=str(W / "src"),
        PYTHONDONTWRITEBYTECODE="1",
        ANONYMIZED_TELEMETRY="False",
    )

    def run(*args):
        subprocess.run(args, cwd=W, env=env, check=True)

    run(sys.executable, "-m", "ruff", "check", "--isolated", "--select", "E9,F", SCRIPT)
    run(sys.executable, "-m", "pytest", "-q", SCRIPT)
    print("[1/4] Checking live Superset charts and filtered results", flush=True)
    charts, subset, url = live()
    with tempfile.TemporaryDirectory(dir=W) as tmp:
        folder = Path(tmp)
        print("[2/4] Generating five fresh Vanna answers", flush=True)
        answers = folder / "answers.json"
        run(VANNA, "-u", SCRIPT, "--worker", answers)
        rows = json.loads(answers.read_text(encoding="utf-8"))
        years, margin = reconcile(rows, charts)
        stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        print("[3/4] Building report and capturing both live report views")
        report = folder / "day04.html"
        report.write_text(
            render(rows, charts, years, margin, url, stamp), encoding="utf-8"
        )
        with (folder / "day04_metrics.csv").open(
            "w", newline="", encoding="utf-8"
        ) as stream:
            writer = csv.writer(stream)
            writer.writerow(["Metric", "Vanna_SQLite", "Superset_PostgreSQL"])
            writer.writerows([r["metric"], r["vanna"], r["superset"]] for r in rows)
        capture(report, folder)
        save(
            folder / "day04_validation.json",
            {
                "utc": stamp,
                "answers": rows,
                "annual_sales": years,
                "filtered": subset,
                "margin": margin,
                "chart_count": len(charts),
                "collection": COLLECTION,
                "source_sha256": hashlib.sha256(DB.read_bytes()).hexdigest(),
            },
        )
        (folder / "day04.md").write_text(
            """# Executive reporting

Run `python week-06/scripts/day04.py` from the internship root with the project environment active, Superset and Ollama running and the Day 2 Chroma collection available.
Open [the report](../reports/day04/day04.html) locally. Use Inspect SQL to audit each match or Filter in Superset to explore the underlying dashboard.

```mermaid
flowchart LR
 Q[Five KPI questions] --> V[Vanna with Chroma and Ollama]
 V --> G[SQLGlot and SQLite authorizer] --> S[Read-only SQLite]
 P[PostgreSQL reporting copy] --> A[Superset chart API]
 A --> C[Compare results]
 S --> C
 C --> R[Executive report and CSV]
```

The report combines independent live queries. Generated SQL runs only in SQLite. Superset supplies the trend, regions, margin and comparison values. It receives no generated SQL. The report is a snapshot. Dashboard filters do not update the saved HTML. Counts must agree exactly and monetary values must agree within half a cent. The five questions reuse the baseline for regression testing and do not measure general accuracy.

[Evidence](../reports/evaluation/day04_validation.json) · [CSV](../reports/day04/day04_metrics.csv)

![Executive overview](../screenshots/day_04/W6D4_01_executive_reporting.png)

![Integration checks](../screenshots/day_04/W6D4_02_integration_validation.png)
""",
            encoding="utf-8",
        )
        for file in folder.iterdir():
            if file == answers:
                continue
            target = (
                W
                / {
                    ".html": "reports/day04",
                    ".csv": "reports/day04",
                    ".md": "docs",
                    ".json": "reports/evaluation",
                    ".png": "screenshots/day_04",
                }[file.suffix]
                / file.name
            )
            target.parent.mkdir(parents=True, exist_ok=True)
            file.replace(target)
            print("[SAVED]", target.relative_to(W))
    print(
        "[4/4] PASS | 5 Vanna matches | 12 charts | 6 filtered checks | 2 screenshots"
    )
    print("Day 4 review ready. Git unchanged by staging or commits.")
    run("git", "status", "--short", "--untracked-files=all", "--", ".")
    if sys.platform == "win32":
        os.startfile(W / "reports/day04/day04.html")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        generate(Path(sys.argv[2]))
    else:
        main()
