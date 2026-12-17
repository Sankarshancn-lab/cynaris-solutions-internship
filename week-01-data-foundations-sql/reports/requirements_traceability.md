# Requirements traceability — Week 1

Working mapping of supplied task descriptions; official portal acceptance is not established.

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

## Acceptance checklist

- [x] Reported automated suite passed (18 tests).
- [x] Separate quartile and isolated ingestion checks passed.
- [ ] Confirm official task wording, including view materialization and pipeline scope.
- [ ] Obtain dataset substitution approval.
- [ ] Review privacy and redistribution rights.
- [ ] Capture final pipeline and quality screenshots.
- [ ] Verify full clean-room reproduction and remaining detailed checks.
- [ ] Commit, push and submit.
