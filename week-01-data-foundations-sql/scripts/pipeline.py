"""Refresh business KPIs using SQLAlchemy and Pandas."""

import argparse
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

logger = logging.getLogger(__name__)

WEEK = Path(__file__).resolve().parents[1]
ROOT = WEEK.parent
DATABASE = ROOT / "database" / "internship.db"
OUTPUT = WEEK / "outputs" / "refresh"
REPORTS = WEEK / "reports"

QUERIES = {
    "business_summary": """
        SELECT
            COUNT(*) AS order_lines,
            COUNT(DISTINCT order_id) AS total_orders,
            COUNT(DISTINCT customer_id) AS customers,
            COUNT(DISTINCT product_id) AS products,
            ROUND(SUM(sales), 2) AS revenue,
            ROUND(SUM(profit), 2) AS profit,
            SUM(quantity) AS quantity
        FROM order_items
    """,
    "regional_kpis": """
        SELECT
            region,
            ROUND(SUM(sales), 2) AS revenue,
            ROUND(SUM(profit), 2) AS profit,
            SUM(quantity) AS quantity
        FROM order_items
        GROUP BY region
        ORDER BY revenue DESC
    """,
    "monthly_kpis": """
        WITH monthly AS (
            SELECT
                STRFTIME('%Y-%m', order_date) AS month,
                SUM(sales) AS revenue,
                SUM(profit) AS profit,
                SUM(quantity) AS quantity
            FROM order_items
            GROUP BY 1
        ),
        comparison AS (
            SELECT *,
                LAG(revenue) OVER (
                    ORDER BY month
                ) AS previous_revenue
            FROM monthly
        )
        SELECT
            month,
            ROUND(revenue, 2) AS revenue,
            ROUND(profit, 2) AS profit,
            quantity,
            ROUND(revenue - previous_revenue, 2) AS mom_change,
            ROUND(
                100.0 * (revenue - previous_revenue)
                / NULLIF(previous_revenue, 0),
                2
            ) AS mom_growth_pct
        FROM comparison
        ORDER BY month
    """,
    "top_products": """
        SELECT
            product_id,
            MIN(product_name) AS product_name,
            SUM(quantity) AS quantity,
            ROUND(SUM(sales), 2) AS revenue
        FROM order_items
        GROUP BY product_id
        ORDER BY quantity DESC, product_id
        LIMIT 10
    """,
    "segment_kpis": """
        SELECT
            segment,
            ROUND(SUM(sales), 2) AS revenue,
            ROUND(SUM(profit), 2) AS profit
        FROM order_items
        GROUP BY segment
        ORDER BY revenue DESC
    """,
    "low_revenue_segments": """
        SELECT
            segment,
            ROUND(SUM(sales), 2) AS revenue
        FROM order_items
        GROUP BY segment
        HAVING SUM(sales) < (
            SELECT AVG(segment_revenue)
            FROM (
                SELECT SUM(sales) AS segment_revenue
                FROM order_items
                GROUP BY segment
            )
        )
        ORDER BY revenue
    """,
    "category_kpis": """
        SELECT
            category,
            sub_category,
            ROUND(SUM(sales), 2) AS revenue,
            ROUND(SUM(profit), 2) AS profit
        FROM order_items
        GROUP BY category, sub_category
        ORDER BY category, sub_category
    """,
    "nse500_industry_summary": """
        SELECT
            industry,
            COUNT(*) AS company_count
        FROM nse500_companies
        GROUP BY industry
        ORDER BY company_count DESC, industry
    """,
}


def refresh() -> Path:
    """Execute KPI queries and publish timestamped CSV exports."""
    if not DATABASE.is_file():
        raise FileNotFoundError(DATABASE)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")

    engine = create_engine(f"sqlite:///{DATABASE.as_posix()}")

    frames = {}

    try:
        with engine.connect() as connection:
            connection.execute(text("PRAGMA query_only = ON"))

            for name, query in QUERIES.items():
                frame = pd.read_sql_query(text(query), connection)

                if frame.empty:
                    raise RuntimeError(f"Empty query result: {name}")

                frames[name] = frame

    finally:
        engine.dispose()

    summary = frames["business_summary"].iloc[0]
    revenue = float(summary["revenue"])

    for name in (
        "regional_kpis",
        "monthly_kpis",
        "segment_kpis",
        "category_kpis",
    ):
        calculated = frames[name]["revenue"].sum()

        tolerance = 0.01 * len(frames[name]) + 0.01

        if abs(calculated - revenue) > tolerance:
            raise RuntimeError(f"Revenue reconciliation failed: {name}")

        logger.info("Revenue reconciliation PASS: %s", name)

    company_count = frames["nse500_industry_summary"]["company_count"].sum()

    if company_count != 500:
        raise RuntimeError("Nifty 500 count mismatch.")

    destination = OUTPUT / timestamp
    destination.mkdir(parents=True, exist_ok=False)

    for name, frame in frames.items():
        frame.to_csv(
            destination / f"{name}.csv",
            index=False,
            encoding="utf-8-sig",
        )

        logger.info(
            "Exported %s.csv: %s rows",
            name,
            len(frame),
        )

    logger.info("Revenue: %.2f", revenue)
    logger.info("Companies: %s", company_count)
    logger.info("Total exports: %s", len(frames))
    logger.info("Refresh directory: %s", destination)
    logger.info("W1D5T2 REFRESH VALIDATION PASSED")

    return destination


def main() -> None:
    """Run a single refresh or a scheduled refresh loop."""
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--interval",
        type=int,
        default=0,
        help="Refresh interval in seconds; zero runs once.",
    )

    parser.add_argument(
        "--runs",
        type=int,
        default=0,
        help="Maximum refresh cycles; zero means unlimited.",
    )
    args = parser.parse_args()
    if args.runs < 0:
        parser.error("--runs cannot be negative.")

    if args.interval < 0:
        parser.error("--interval cannot be negative.")

    REPORTS.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(
                REPORTS / "pipeline.log",
                encoding="utf-8",
            ),
        ],
    )

    try:
        completed = 0
        while True:
            refresh()
            completed += 1
            if args.runs and completed >= args.runs:
                logger.info("Requested refresh cycles completed: %s", completed)
                break

            if args.interval == 0:
                break

            logger.info(
                "Next refresh in %s seconds",
                args.interval,
            )

            time.sleep(args.interval)

    except KeyboardInterrupt:
        logger.info("Refresh scheduler stopped.")

    except Exception:
        logger.exception("Pipeline execution failed.")
        raise


if __name__ == "__main__":
    main()
