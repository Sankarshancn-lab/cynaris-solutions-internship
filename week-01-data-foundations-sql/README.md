# Week 1 — Data foundations and SQL

## Overview and business problem

Build a reliable analytical foundation for retail sales reporting and company-list profiling. Raw CSVs need consistent schemas, validated imports, reusable SQL and repeatable KPI exports before they can support business decisions.

## Objectives

- Import and reconcile two source datasets.
- Analyze revenue over time, products, regions and segments without join fan-out.
- Demonstrate advanced SQL windows, CTEs and hierarchical aggregation.
- Profile data in Python and automate dated KPI exports.

## Architecture and datasets

Raw CSV → constrained SQLite → DuckDB analytical views → CSV exports. Pandas and Matplotlib provide notebook profiling; SQLAlchemy reads SQLite for scheduled KPI refresh. DuckDB is a supplementary engine for advanced SQL features. Superstore contains order-line sales from 2014–2017; Nifty 500 contains company identifiers and industries, not financial time series. See [dataset instructions](../data/README.md).

## Setup and execution

Use Python 3.11.9 and install dependencies as described in the [repository README](../README.md). Place both raw CSVs in their documented paths. Run from the repository root. Back up existing databases first: ingestion rebuilds source tables. The notebook reads raw CSVs directly; the processed Superstore CSV is a separate ingestion output.

```cmd
python week-01-data-foundations-sql\scripts\import_superstore.py
python week-01-data-foundations-sql\scripts\import_nse500.py
python week-01-data-foundations-sql\scripts\build_analytics_db.py
python week-01-data-foundations-sql\scripts\run_sql_batch_01.py
python week-01-data-foundations-sql\scripts\run_sql_batch_02.py
python week-01-data-foundations-sql\scripts\build_analysis_notebook.py
ruff format week-01-data-foundations-sql\notebooks\01_baseline_data_analysis.ipynb
python week-01-data-foundations-sql\scripts\pipeline.py --interval 5 --runs 2
python week-01-data-foundations-sql\scripts\validate_week01.py
```

The complete cube is generated locally and excluded from Git. `--interval 0` runs once; positive intervals with `--runs 0` run indefinitely. Use finite runs. The notebook generator import order is corrected; format the generated notebook as shown above.

## Task coverage

| Task | Objective | Implementation / evidence | Verification status |
|---|---|---|---|
| W1D1T1 | SQL setup and imports | 01_database_setup.sql; import_superstore.py; import_nse500.py | Record reconciliation, hashes, counts and SQLite integrity passed; dataset approval pending. |
| W1D1T2 | Time-series revenue | 02_time_series.sql; monthly_revenue.csv | Daily/weekly queries and EXTRACT reviewed; monthly revenue and MoM tested; weekly and LEAD outputs not independently checked. |
| W1D2T1 | Dimension joins | 03_business_joins.sql; sales_product_join.csv; regional_performance.csv | Transaction join tested; 32 product IDs have multiple names; regional LEFT JOIN coverage review pending. |
| W1D2T2 | Analytics cube | 04_analytics_cube.sql; complete_analytics_cube.csv (local) | Cardinality and cell reconciliation passed. |
| W1D3T1 | KPI aggregations | 05_kpi_aggregations.sql; KPI exports | Revenue reconciliation and monthly checks passed; top-product and segment results need independent review. |
| W1D3T2 | Window functions | 06_window_functions.sql; product_ranks.csv; daily_windows.csv; revenue_quartiles.csv | ROW_NUMBER, RANK, DENSE_RANK, running SUM, moving AVG and NTILE validated. |
| W1D4T1 | CTEs and subqueries | 07_complex_ctes.sql; monthly_running.csv; yoy_growth.csv; top_product_region.csv; region_ranks.csv | Monthly running totals tested; annual and regional detailed results not independently checked. |
| W1D4T2 | Hierarchical analysis | 08_hierarchical_analysis.sql; recursive_hierarchy.csv; category_rollup.csv; region_category_cube.csv; grouping_sets.csv | Grand totals tested; detailed subtotals pending review. |
| W1D5T1 | Python profiling | 01_baseline_data_analysis.ipynb; two figures | Nine code cells executed successfully previously; privacy review and regenerated notebook check pending. |
| W1D5T2 | Automated KPI refresh | pipeline.py; outputs/pipeline_sample/ | Two finite cycles passed; full KPI scope and screenshot pending. |

## Results

| Metric | Observed result |
|---|---:|
| Superstore order lines | 9,994 |
| Orders | 5,009 |
| Customers | 793 |
| Products | 1,862 |
| Quantity | 37,873 |
| Revenue | 2,297,200.86 |
| Profit | 286,397.02 |
| Nifty constituents | 500 |
| Industries | 20 |
| Monthly periods | 48 |
| Daily calendar records | 1,458 |
| Product-region ranks | 5,298 |
| Complete cube rows | 357,504 |
| SQL CSV exports | 20 |
| KPI exports per refresh | 8 |

## Validation

Reported local execution on 17 December 2026: 18/18 pytest tests passed (9.17 seconds on latest run); Ruff lint passed; 17 files already formatted; pip check reported no broken requirements. Eight Batch 02 revenue reconciliations passed. Two scheduled refresh cycles completed automatically. Separate quartile validation passed (466, 466, 465, 465 products). Isolated Superstore ingestion created a temporary database, reconciled records, passed integrity checks and preserved an unrelated table on repeated import. These results do not establish exhaustive requirement coverage.

## Business interpretation

The revenue and profit totals provide a reconciliation baseline for regional and product reporting. Monthly changes support trend monitoring; product quartiles support prioritization; the date spine prevents missing calendar days from distorting rolling averages. These are analytical use cases, not demonstrated business impact. The naive next-month forecast is a baseline, not a trained model.

## Repository layout

- `sql/`: source queries and analytical views.
- `scripts/`: ingestion, execution, notebook generation and refresh.
- `tests/`: independent validation.
- `notebooks/`: baseline analysis.
- `outputs/`: exports, figures and curated pipeline sample.
- `reports/`: [technical report](reports/technical_report.md), [data quality](reports/data_quality_report.md), [traceability](reports/requirements_traceability.md).
- `screenshots/`: task evidence; ten files reported present, two final captures pending.

## Visualizations

![Revenue distribution](outputs/figures/revenue_histogram.png)

![Nifty industry distribution](outputs/figures/nse500_industry_distribution.png)

## Limitations

- The recommended NSE historical dataset was unavailable; the Nifty 500 constituent list is a substitute, not historical stock prices. Company approval is pending.
- Currency and dataset redistribution rights have not been verified.
- Eight pipeline queries cover core KPIs; coverage of every required KPI remains to be confirmed. Power BI import compatibility is intended, not demonstrated integration.
- Refresh files are published individually; interrupted runs may be incomplete. Use finite runs and retain verified outputs only.
- Full clean-room reproduction, privacy review and portal acceptance remain pending.
- 32 product IDs have multiple names; product IDs remain the analytical key. No category or subcategory conflicts were observed.
