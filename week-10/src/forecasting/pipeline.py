"""Run locally with python -m forecasting.pipeline from the Week 10 source path."""

import hashlib
import json
import sys
from pathlib import Path

from .anomalies import detect
from .charts import render
from .data import market_history, weekly_sales
from .market import forecast_market
from .sales import forecast_sales

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    runtime = ROOT / ".runtime"
    output = runtime / "analysis"
    sales = output / "sales"
    sales.mkdir(parents=True, exist_ok=True)
    status = {"market": "Waiting for NIFTY 50 CSV"}
    report = output / "summary.json"
    report.write_text('{"state":"running"}', encoding="utf-8")
    if "--market-only" not in sys.argv:
        y = weekly_sales(ROOT.parent / "data/processed/superstore_cleaned.csv")
        if len(y) != 207 or str(y.index[-1].date()) != "2017-12-24":
            raise ValueError("Series does not match M0")
        status["sales"] = forecast_sales(y, sales)
        alerts = detect(y)
        alerts.to_csv(sales / "anomalies.csv")
        status["monitoring"] = alerts.severity.value_counts().to_dict()
        render(sales)
        (sales / "summary.json").write_text(
            json.dumps(status, indent=2, allow_nan=False), encoding="utf-8"
        )
    else:
        status = json.loads((sales / "summary.json").read_text(encoding="utf-8"))
    files = sorted((runtime / "market").glob("*.csv"))
    if files:
        market = output / "market"
        market.mkdir(exist_ok=True)
        try:
            history = market_history(files)
            metadata = forecast_market(history, market)
            metadata["source"] = (
                "User-supplied NIFTY 50 CSV | https://www.niftyindices.com/reports/historical-data"
            )
            metadata["sha256"] = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files
            }
            render(market, True)
            status["market"] = metadata
        except Exception as exc:
            status["market"] = "Failed: " + str(exc)
            report.write_text(json.dumps(status, indent=2), encoding="utf-8")
            raise
    report.write_text(json.dumps(status, indent=2, allow_nan=False), encoding="utf-8")
    print(report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
