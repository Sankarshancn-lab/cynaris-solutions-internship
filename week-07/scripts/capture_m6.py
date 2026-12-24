"""Optional browser capture using an already-installed Playwright."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

url, directory = sys.argv[1], Path(sys.argv[2])
directory.mkdir(parents=True, exist_ok=True)
out = {}
with sync_playwright() as pw:
    browser = None
    for opts in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            browser = pw.chromium.launch(headless=True, **opts)
            break
        except Exception:
            continue
    if browser is None:
        raise RuntimeError("Existing Chromium/Edge/Chrome browser unavailable to Playwright.")
    page = browser.new_page(viewport={"width": 1600, "height": 1100},
                            device_scale_factor=1, accept_downloads=True)
    page.set_default_timeout(20000)
    def nav(name):
        page.locator('[data-testid="stSidebar"]').get_by_text(name, exact=True).click()
    def see(text):
        page.get_by_text(text, exact=True).first.wait_for(timeout=60000)
    def capture(name, action):
        try:
            action()
            page.wait_for_timeout(1000)
            errors = page.locator('[data-testid="stException"]')
            if errors.count():
                raise RuntimeError(errors.first.inner_text())
            path = directory / (name + ".png")
            page.screenshot(path=str(path), full_page=True)
            out[name] = {"captured": True, "file": str(path)}
            print("CAPTURED", name, flush=True)
        except Exception as exc:
            out[name] = {"captured": False, "error": str(exc)[:400]}
            print("CAPTURE FAILED", name, str(exc)[:200], flush=True)
    def go(text, expected):
        nav(text)
        see(expected)
    def ai():
        go("AI Data Analyst", "Ask your data")
        page.get_by_role("textbox", name="Business question").fill("What is the total revenue?")
        page.get_by_role("button", name="Analyze", exact=True).click()
        page.get_by_role("button", name="Download result").wait_for(timeout=120000)
    def viz():
        go("Visualization Studio", "Visualization Studio")
        see("Calculated chart data")
    def sql():
        go("SQL Analyst", "SQL Analyst")
        page.get_by_role("textbox", name="SQL business question").fill("What is the total loss?")
        page.get_by_role("button", name="Generate SQL").click()
        page.get_by_role("button", name="Execute SQL").wait_for(timeout=150000)
        page.get_by_role("button", name="Execute SQL").click()
        see("Query results")
    page.goto(url, wait_until="domcontentloaded")
    capture("01_data_workspace", lambda: see("Dataset preview"))
    capture("02_executive_overview", lambda: go("Executive Overview", "Executive Overview"))
    capture("03_ai_analyst", ai)
    capture("04_automated_eda", lambda: go("Automated EDA", "Automated EDA"))
    capture("05_visualization", viz)
    capture("06_sql_analyst", sql)
    capture("07_query_history", lambda: go("Query History", "Query History"))
    capture("08_system_status", lambda: go("System Status", "System Status"))
    browser.close()
(directory / "capture_manifest.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
raise SystemExit(0 if all(x["captured"] for x in out.values()) else 1)
