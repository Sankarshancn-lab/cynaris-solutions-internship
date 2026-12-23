"""Refine the existing P74 draft and commit only verified Day 3 artifacts."""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

import dashboard_day03 as d
from connect_day03 import API, ENV, PG, SOURCE, Superset, W, need, read_keys
from playwright.sync_api import Error, sync_playwright

REPORT = d.OUT / "day03_dashboard.json"
DOC = W / "docs/day03.md"
SHOTS = W / "screenshots/day_03"
OVERVIEW = SHOTS / "W6D3_01_overview.png"
WEST = SHOTS / "W6D3_02_west.png"
BACK = Path(tempfile.mkdtemp(prefix="p74_d3_"))
ROUTE = "dashboard/1"
TITLES = [
    "Revenue",
    "Profit",
    "Orders",
    "Customers",
    "Avg. order",
    "Profit margin",
    "Monthly revenue",
    "Revenue by region",
    "Category revenue share",
    "Revenue by segment",
    "Profit by subcategory",
    "Products ranked by revenue",
]
IDS = list(range(1, 13))
SCRIPT = Path(__file__).resolve()
FILES = [
    W / name
    for name in (
        "docker/analytics.yaml",
        "docker/compose.yaml",
        "docker/driver/Dockerfile",
        "scripts/connect_day03.py",
        "scripts/dashboard_day03.py",
        "scripts/setup_superset.py",
        "sql/day03_kpis.sql",
        "reports/evaluation/day03_sql_lab.json",
    )
] + [DOC, REPORT, OVERVIEW, WEST, SCRIPT]


def cmd(*args, capture=False):
    return subprocess.run(
        args, cwd=W, check=True, text=True, stdout=subprocess.PIPE if capture else None
    ).stdout


def git(*args):
    return cmd("git", *args, capture=True).strip()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def current():
    item = d.request(ROUTE)["result"]
    need(item["slug"] == d.SLUG and not item["published"], "Expected the P74 draft")
    pos = json.loads(item["position_json"])
    charts = {
        x["meta"]["chartId"]: x
        for x in pos.values()
        if isinstance(x, dict) and x.get("type") == "CHART"
    }
    need(set(charts) == set(IDS), "Unexpected chart IDs")
    filters = json.loads(item["json_metadata"])["native_filter_configuration"]
    need(
        {x["name"] for x in filters} == {"Region", "Segment", "Order Date", "Category"},
        "Unexpected filters",
    )
    return item, pos, charts


def upgrade():
    item, pos, charts = current()
    saved = {}
    for i in IDS:
        obj = d.request(f"chart/{i}")["result"]
        need(
            obj["datasource_id"] == 1
            and obj["slice_name"] in (d.SPECS[i - 1][0], TITLES[i - 1]),
            f"Unexpected chart {i}",
        )
        need(
            not any(
                (x["id"] if isinstance(x, dict) else x) != 1
                for x in (obj.get("dashboards") or [])
            ),
            f"Chart {i} is shared with another dashboard",
        )
        saved[i] = {
            k: obj[k] for k in ("slice_name", "params", "query_context", "viz_type")
        }
    d.save(BACK / "before.json", {"charts": saved, "layout": item["position_json"]})
    changed = []
    try:
        for i in [5, 7, 11, 12]:
            payload = saved[i].copy()
            form = json.loads(payload["params"])
            ctx = json.loads(payload["query_context"])
            payload["slice_name"] = TITLES[i - 1]
            if i == 7:
                form.update(
                    zoomable=True, rich_tooltip=True, show_markers=True, marker_size=4
                )
            if i == 11:
                form.update(
                    show_value=False,
                    rich_tooltip=True,
                    x_axis_sort="sum",
                    x_axis_sort_asc=False,
                    y_axis_format="$,.0f",
                )
            if i == 12:
                form.update(
                    row_limit=10000,
                    page_length=10,
                    include_search=True,
                    show_cell_bars=True,
                    server_pagination=False,
                )
                ctx["queries"][0]["row_limit"] = 10000
            ctx["form_data"] = form
            payload.update(params=json.dumps(form), query_context=json.dumps(ctx))
            d.request(f"chart/{i}", payload, "PUT")
            changed.append(i)
            charts[i]["meta"]["sliceName"] = TITLES[i - 1]
        for i in IDS:
            charts[i]["meta"]["height"] = 21 if i <= 6 else (68 if i >= 11 else 43)
        d.request(ROUTE, {"position_json": json.dumps(pos)}, "PUT")
        current()
    except (OSError, RuntimeError, SystemExit, ValueError, KeyError, TypeError):
        for i in reversed(changed):
            d.request(f"chart/{i}", saved[i], "PUT")
        d.request(ROUTE, {"position_json": item["position_json"]}, "PUT")
        raise


def reconcile():
    results = {}
    subset = {}
    with closing(sqlite3.connect(SOURCE.as_uri() + "?mode=ro", uri=True)) as db:
        for i in IDS:
            chart = d.request(f"chart/{i}")["result"]
            need(chart["slice_name"] == TITLES[i - 1], f"Title mismatch on {i}")
            _title, kind, dim, n = d.SPECS[i - 1]
            spec = (TITLES[i - 1], "ranked" if i == 12 else kind, dim, n)
            ctx = json.loads(chart["query_context"])
            ctx["force"] = True
            chart["query_context"] = json.dumps(ctx)
            values = d.validate(db, spec, chart)
            if i == 12:
                need(10 < len(values) < 10000, "Product table may be truncated")
                need(
                    list(values.values())[:10]
                    == sorted(values.values(), reverse=True)[:10],
                    "Products are not ordered by revenue",
                )
                values = dict(list(values.items())[:10])
            results[spec[0]] = values
            if i <= 6:
                subset[spec[0]] = d.validate(db, spec, chart, True)
        west = db.execute(
            "SELECT SUM(sales) FROM order_items WHERE region='West'"
        ).fetchone()[0]
    return results, subset, west


def warnings(page):
    icons = page.locator(
        '[aria-label="warning"]:visible, .anticon-warning:visible, '
        '[data-icon="warning"]:visible, [data-test="warning-icon"]:visible'
    )
    messages = []
    for i in range(min(icons.count(), 6)):
        try:
            icons.nth(i).hover(timeout=2500)
            page.wait_for_timeout(500)
            tip = page.locator('[role="tooltip"]:visible,.ant-tooltip-inner:visible')
            messages.append(
                tip.first.inner_text() if tip.count() else "Visible warning icon"
            )
        except Error:
            messages.append("Warning icon needs inspection")
    return list(dict.fromkeys(messages))


def browser_check(west):
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        for channel in ("msedge", "chrome", None):
            try:
                browser = pw.chromium.launch(channel=channel, headless=False)
                break
            except Error:
                continue
        else:
            raise SystemExit("Open Edge or Chrome support for Playwright first")
        page = browser.new_page(viewport={"width": 1850, "height": 2550})
        page.set_default_timeout(7000)
        try:
            page.goto(API + "/login/", wait_until="domcontentloaded", timeout=45000)
            page.locator('input[name="username"],#username').first.fill("admin")
            page.locator('input[type="password"]').first.fill(
                read_keys(ENV)["P74_ADMIN"]
            )
            page.locator('button[type="submit"],input[type="submit"]').first.click()
            page.wait_for_function(
                "!location.pathname.includes('/login')", timeout=30000
            )
            page.goto(
                API + "/superset/dashboard/" + d.SLUG + "/",
                wait_until="domcontentloaded",
                timeout=60000,
            )

            def see(value):
                text = f"{value:,.2f}"
                page.get_by_text(text, exact=False).first.wait_for(
                    state="visible", timeout=60000
                )
                page.wait_for_timeout(3000)

            see(float(d.INFO["metrics"]["revenue"]))
            for label in TITLES:
                page.get_by_text(label, exact=True).first.wait_for(
                    state="visible", timeout=20000
                )
            page.get_by_text("Canon imageCLASS 2200", exact=False).first.wait_for(
                timeout=25000
            )
            for value in ["286,397.02", "5,009", "793", "458.61", "12.47%"]:
                page.get_by_text(value, exact=False).first.wait_for(timeout=15000)
            need(
                page.locator("canvas:visible, .echarts-for-react:visible").count() >= 5,
                "Check the five graphical charts",
            )
            page.screenshot(path=str(OVERVIEW), full_page=True)
            alerts = warnings(page)
            product = page.get_by_text(TITLES[-1], exact=True).first
            header = product.locator("xpath=ancestor::*[.//table][1]")
            if header.count():
                triangle = header.locator(
                    '[class*="warning" i]:visible, [title*="limit" i]:visible, [aria-label*="warning" i]:visible'
                )
                if triangle.count():
                    triangle.first.hover()
                    page.wait_for_timeout(500)
                    tooltip = page.locator(
                        '[role="tooltip"]:visible,.ant-tooltip-inner:visible'
                    )
                    alerts.append(
                        tooltip.first.inner_text()
                        if tooltip.count()
                        else "Review product warning"
                    )
            need(not alerts, "Dashboard warning: " + str(alerts))
            try:
                label = page.get_by_text("Region", exact=True).first
                if not label.is_visible():
                    toggle = page.locator(
                        '[aria-label="Expand filters"],[title="Expand filters"]'
                    )
                    if toggle.count():
                        toggle.first.click()
                box = label.locator("xpath=ancestor::*[.//input[@role='combobox']][1]")
                box.locator(
                    ".ant-select-selector, input[role='combobox']"
                ).first.click()
                page.locator(".ant-select-item-option:visible").filter(
                    has_text="West"
                ).first.click()
                page.keyboard.press("Escape")
                page.get_by_role("button", name="Apply filters").first.click()
                page.get_by_text(f"{west:,.2f}", exact=False).first.wait_for(
                    timeout=18000
                )
            except Error:
                print(
                    "Select Region > West and Apply filters in the opened browser.",
                    flush=True,
                )
                page.set_viewport_size({"width": 1450, "height": 850})
                input("Press Enter after applying West in that window: ")
                page.set_viewport_size({"width": 1850, "height": 2550})
            see(west)
            need(
                not page.get_by_text("2,297,200.86", exact=False).first.is_visible(),
                "Unfiltered revenue remains visible",
            )
            page.screenshot(path=str(WEST), full_page=True)
            need(not warnings(page), "Warning in West view")
            print("[PASS] Browser revenue and West", round(west, 2))
        finally:
            if not page.is_closed() and "/superset/dashboard/" in page.url:
                page.screenshot(path=str(BACK / "last_view.png"), full_page=True)
            browser.close()


def main():
    print("Private backup:", BACK, flush=True)
    need(
        SCRIPT == W / "scripts/finalize_day03.py",
        "Save as week-06/scripts/finalize_day03.py",
    )
    need(
        git("branch", "--show-current") == "main" and not git("ls-files", "-u"),
        "Check branch",
    )
    need(
        not git("diff", "--cached", "--name-only", "--", "."),
        "Review staged Week 6 changes",
    )
    need(
        not git("ls-files", "--", "scripts/finalize_day03.py"),
        "Finalizer already committed. Review HEAD.",
    )
    need(
        not git("diff", "--name-only", "--", "."),
        "Previously tracked Week 6 files changed. Review them first.",
    )
    need(d.ID == 1 and sha(SOURCE) == d.INFO["source_sha256"], "Dataset changed")
    for p in FILES:
        need(not p.is_symlink(), str(p))
        if p.exists():
            shutil.copy2(p, BACK / p.name)
    cmd(
        sys.executable, "-m", "ruff", "format", "--isolated", "scripts/connect_day03.py"
    )
    cmd(sys.executable, "-m", "ruff", "check", "--isolated", "scripts", "src", "tests")
    cmd(
        sys.executable,
        "-m",
        "ruff",
        "format",
        "--isolated",
        "--check",
        "scripts",
        "src",
        "tests",
    )
    cmd(sys.executable, "scripts/run_day01.py", "--check-only")
    d.client = Superset(read_keys(ENV)["P74_ADMIN"])
    current()
    d.STAMP = "before_" + str(time.time_ns())
    d.export_dashboard(1)
    upgrade()
    results, subset, west = reconcile()
    browser_check(west)
    d.STAMP = "final_" + str(int(time.time()))
    export = d.export_dashboard(1)
    need(export["charts"] == 12, "Export chart count differs")
    d.save(
        REPORT,
        {
            "dashboard_id": 1,
            "dataset": 1,
            "chart_ids": IDS,
            "all": results,
            "west_technology_consumer_2017": subset,
            "native_filters": [x["name"] for x in d.filters()],
            "browser_review": {
                "west_filter": True,
                "west_revenue": round(west, 2),
                "visible_titles": 12,
                "visible_warning_icons": 0,
            },
            "export": export,
        },
    )
    DOC.write_text(
        "# Day 3 | Superstore sales and profitability\n\n"
        "The private Superset dashboard uses the PostgreSQL reporting copy with read-only access. "
        "The original SQLite database supplies independent reference values.\n\n"
        "## Interactive review\n\n"
        "Select order date, region, category or segment. Use the monthly trend zoom and hover "
        "over profit bars. Products are ranked by revenue with ten per page.\n\n"
        "## Validation\n\n"
        "Twelve chart queries and six restricted KPI queries were reconciled with SQLite. "
        "The combined test used West, Technology, Consumer and 2017. "
        f"The browser separately verified West revenue of ${west:,.2f}.\n\n"
        "[SQL Lab](../reports/evaluation/day03_sql_lab.json) | "
        "[Dashboard checks](../reports/evaluation/day03_dashboard.json)\n\n"
        "![Overview](../screenshots/day_03/W6D3_01_overview.png)\n\n"
        "![West](../screenshots/day_03/W6D3_02_west.png)\n\n"
        "Keep raw exports and credentials private. Run setup_superset.py, connect_day03.py "
        "and dashboard_day03.py in order on a clean local setup. The final refinement "
        "script targets dashboard 1 and chart IDs 1 through 12. Do not rerun the original dashboard builder after refining the titles.\n",
        encoding="utf-8",
    )
    secrets = [
        v.encode() for p in (PG, ENV) for v in read_keys(p).values() if len(v) > 8
    ]
    paths = []
    for p in FILES:
        need(p.is_file() and not p.is_symlink() and p.stat().st_size, str(p))
        need(
            not any(secret in p.read_bytes() for secret in secrets),
            "Private data in " + p.name,
        )
        paths.append(p.relative_to(W).as_posix())
    for p in (WEST, OVERVIEW):
        need(p.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), "Invalid PNG")
    for link in re.findall(r"\]\(([^)]+)\)", DOC.read_text("utf-8")):
        need((DOC.parent / link).is_file(), link)
    print("Validated files:", *paths, sep="\n")
    need(
        not git("diff", "--cached", "--name-only", "--", "."),
        "Staging changed during review",
    )
    cmd("git", "add", "--", *paths)
    names = set(
        git("diff", "--cached", "--relative", "--name-only", "--", ".").splitlines()
    )
    need(names == set(paths), "Unexpected staged files. Review Git status")
    git("diff", "--cached", "--check", "--", *paths)
    cmd(
        "git",
        "commit",
        "--only",
        "-m",
        "feat: validate interactive Week 6 Superstore dashboard",
        "--",
        *paths,
    )
    changed = set(git("diff", "--name-only", "HEAD~1", "HEAD", "--", ":/").splitlines())
    need(changed == {"week-06/" + p for p in paths}, "Check commit paths")
    print("DAY 3 COMMITTED", git("log", "-1", "--oneline"))
    print(git("status", "--short", "--untracked-files=all", "--", "."))
    os.startfile(SHOTS)


if __name__ == "__main__":
    main()
