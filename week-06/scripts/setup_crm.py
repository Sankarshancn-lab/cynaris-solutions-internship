"""Build the Week 6 CRM snapshot using Python 3.11 and SQLite."""

import csv
import hashlib
import io
import json
import math
import sqlite3
import tempfile
import time
import zipfile
from contextlib import closing
from datetime import date
from pathlib import Path
from urllib.request import urlopen

WEEK = Path(__file__).resolve().parents[1]
LOCAL = WEEK / "reports/environment/crm"
REPORT = WEEK / "reports/evaluation/day05_crm.json"
URL = "https://raw.githubusercontent.com/Pitruder/Maven-Sales-Challenge/main/CRM%2BSales%2BOpportunities.zip"
SHA = "f7d1a04f2651dd8c0a2d01d2e9c161438983dde01db47c3d8ba6e774012d01a1"
TABLES = {"accounts": 85, "products": 7, "sales_teams": 35, "sales_pipeline": 8800}
DDL = """
PRAGMA foreign_keys=ON;
CREATE TABLE accounts(account TEXT PRIMARY KEY NOT NULL, sector TEXT NOT NULL,
 year_established INTEGER, revenue REAL, employees INTEGER, office_location TEXT, subsidiary_of TEXT);
CREATE TABLE products(product TEXT PRIMARY KEY NOT NULL, series TEXT, sales_price INTEGER NOT NULL CHECK(sales_price>0));
CREATE TABLE sales_teams(sales_agent TEXT PRIMARY KEY NOT NULL, manager TEXT, regional_office TEXT);
CREATE TABLE sales_pipeline(
 opportunity_id TEXT PRIMARY KEY NOT NULL,
 sales_agent TEXT NOT NULL REFERENCES sales_teams,
 product TEXT NOT NULL REFERENCES products,
 account TEXT REFERENCES accounts,
 deal_stage TEXT NOT NULL CHECK(deal_stage IN ('Won','Lost','Prospecting','Engaging')),
 engage_date TEXT, close_date TEXT, close_value INTEGER CHECK(close_value>=0),
 CHECK((deal_stage IN ('Won','Lost')) = (close_date IS NOT NULL)),
 CHECK((deal_stage IN ('Won','Lost')) = (close_value IS NOT NULL)),
 CHECK(close_date>=engage_date));
CREATE INDEX crm_stage_date ON sales_pipeline(deal_stage,close_date);
CREATE INDEX crm_agent ON sales_pipeline(sales_agent);
CREATE INDEX crm_product ON sales_pipeline(product);
CREATE VIEW crm_deals AS SELECT s.*,a.sector,p.series,p.sales_price,t.manager,t.regional_office
 FROM sales_pipeline s JOIN sales_teams t USING(sales_agent)
 JOIN products p USING(product) LEFT JOIN accounts a USING(account);
CREATE VIEW crm_kpis AS
 SELECT COUNT(*) opportunities, SUM(deal_stage='Won') won, SUM(deal_stage='Lost') lost,
 SUM(close_date IS NULL) open_deals, SUM(deal_stage='Engaging') engaging,
 SUM(deal_stage='Prospecting') prospecting, SUM(account IS NULL) missing_account,
 SUM(CASE WHEN deal_stage='Won' THEN close_value END) won_revenue,
 AVG(CASE WHEN deal_stage='Won' THEN close_value END) average_won_deal,
 100.0*SUM(deal_stage='Won')/COUNT(close_date) win_rate_pct,
 100.0*SUM(deal_stage='Lost')/COUNT(close_date) loss_rate_pct,
 SUM(CASE WHEN close_date IS NULL THEN sales_price END) open_list_price_proxy
 FROM crm_deals;
"""


def check(ok, message):
    if not ok:
        raise ValueError(message)


def download():
    cache = LOCAL / "source.zip"
    if cache.exists() and hashlib.sha256(cache.read_bytes()).hexdigest() == SHA:
        print("[CACHE] Verified CRM archive")
        return cache.read_bytes()
    for attempt in range(3):
        try:
            with urlopen(URL, timeout=40) as response:
                data = response.read(2_000_001)
            check(
                hashlib.sha256(data).hexdigest() == SHA,
                "Unexpected source archive. No database replaced.",
            )
            return data
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("CRM download failed")


def clean(raw):
    tables = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for name, count in TABLES.items():
            text = archive.read(name + ".csv").decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
            rows = [{k: v.strip() or None for k, v in r.items()} for r in reader]
            check(len(rows) == count, "Unexpected row count for " + name)
            tables[name] = rows
    for r in tables["accounts"]:
        if r["sector"] == "technolgy":
            r["sector"] = "technology"
    for r in tables["sales_pipeline"]:
        if r["product"] == "GTXPro":
            r["product"] = "GTX Pro"
        for col in ("engage_date", "close_date"):
            if r[col]:
                r[col] = date.fromisoformat(r[col]).isoformat()
        if r["close_value"] is not None:
            r["close_value"] = int(r["close_value"])
    return tables


def reference(tables):
    rows = tables["sales_pipeline"]
    prices = {p["product"]: int(p["sales_price"]) for p in tables["products"]}
    stages = [r["deal_stage"] for r in rows]
    won = [r["close_value"] for r in rows if r["deal_stage"] == "Won"]
    lost = stages.count("Lost")
    opened = [r for r in rows if r["deal_stage"] in ("Engaging", "Prospecting")]
    closed = len(won) + lost
    check(
        (len(won), lost, len(opened), sum(won)) == (4238, 2473, 2089, 10005534),
        "Source totals changed",
    )
    return {
        "opportunities": len(rows),
        "won": len(won),
        "lost": lost,
        "open_deals": len(opened),
        "engaging": stages.count("Engaging"),
        "prospecting": stages.count("Prospecting"),
        "missing_account": sum(r["account"] is None for r in rows),
        "won_revenue": sum(won),
        "average_won_deal": sum(won) / len(won),
        "win_rate_pct": 100 * len(won) / closed,
        "loss_rate_pct": 100 * lost / closed,
        "open_list_price_proxy": sum(prices[r["product"]] for r in opened),
    }


def build(path, tables):
    expected = reference(tables)
    with closing(sqlite3.connect(path)) as db:
        db.executescript(DDL)
        with db:
            for name in TABLES:
                columns = [r[1] for r in db.execute(f"PRAGMA table_info({name})")]
                rows = tables[name]
                check(list(rows[0]) == columns, "Header mismatch: " + name)
                marks = ",".join("?" for _ in columns)
                db.executemany(
                    f"INSERT INTO {name} VALUES ({marks})",
                    [tuple(r.values()) for r in rows],
                )
                print("[TABLE]", name, len(rows))
        check(
            db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
            "Integrity failure",
        )
        check(
            not db.execute("PRAGMA foreign_key_check").fetchall(), "Foreign key failure"
        )
        check(
            db.execute(
                "SELECT COUNT(DISTINCT opportunity_id) FROM crm_deals"
            ).fetchone()
            == (8800,),
            "Join lost IDs",
        )
        db.row_factory = sqlite3.Row
        actual = dict(db.execute("SELECT * FROM crm_kpis").fetchone())
        check(actual.keys() == expected.keys(), "KPI list mismatch")
        for key, value in expected.items():
            check(
                math.isclose(value, actual[key], rel_tol=0, abs_tol=1e-8),
                "Mismatch: " + key,
            )
            print("[MATCH]", key, round(actual[key], 2))
        return actual


def main():
    check(
        WEEK.name == "week-06" and (WEEK / "scripts/day04.py").is_file(),
        "Save under week-06/scripts",
    )
    LOCAL.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    target = LOCAL / "crm.db"
    raw = download()
    tables = clean(raw)
    with tempfile.TemporaryDirectory(dir=LOCAL) as folder:
        tmp = Path(folder)
        new = tmp / "crm.db"
        result = build(new, tables)
        evidence = {
            "source": "Maven Analytics CRM Sales Opportunities",
            "mirror": URL,
            "archive_sha256": SHA,
            "db_sha256": hashlib.sha256(new.read_bytes()).hexdigest(),
            "rows": TABLES,
            "kpis": result,
            "cleaning": [
                "Trim text and preserve blanks as NULL",
                "GTXPro to GTX Pro",
                "technolgy to technology",
            ],
            "definitions": [
                "Win and loss rates use closed opportunities only.",
                "Open list price assumes one unit per opportunity. Actual open deal values are unavailable.",
                "Accounts revenue is in millions and is excluded from deal revenue.",
            ],
            "checks": [
                "integrity_check",
                "foreign_key_check",
                "unique joined opportunities",
                "Python vs SQL",
            ],
        }
        (tmp / "source.zip").write_bytes(raw)
        report = tmp / "report.json"
        report.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        if target.exists():
            check(
                REPORT.exists()
                and json.loads(REPORT.read_text(encoding="utf-8")).get("db_sha256")
                == hashlib.sha256(target.read_bytes()).hexdigest(),
                "Existing CRM database is unrecognized or modified. Preserving it.",
            )
        (tmp / "source.zip").replace(LOCAL / "source.zip")
        new.replace(target)
        report.replace(REPORT)
    print("[DATABASE]", target)
    print("[REPORT]", REPORT)
    print("[PASS] W6D5 Batch 1 | 4 tables | 2 views | 12 measures reconciled")


if __name__ == "__main__":
    main()
