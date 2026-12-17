# Technical report — Week 1

## Objective and architecture

Establish reproducible SQL and Python business analytics. SQLite enforces source constraints; DuckDB supplies analytical SQL; Pandas profiles data; SQLAlchemy publishes dated KPI CSVs. The persistent monthly view is a logical view, not a physically materialized view.

## Implementation

Daily, weekly and monthly revenue queries use calendar dates and EXTRACT. LAG computes month-over-month changes; LEAD retrieves future actuals only for retrospective evaluation. The naive forecast uses current-month revenue. Dimension joins and a date spine produce a product-region-month cube. Low-revenue segments are defined as below average segment revenue. CTEs, recursive hierarchy, ROLLUP, CUBE and GROUPING SETS demonstrate advanced aggregation. Window functions provide product rankings, calendar-day moving averages and quartiles.

## Technical challenges

Floating-point aggregation caused equal product revenues to receive different ranks. Fixed-point DECIMAL(18,4) aggregation and product-ID tie-breaking corrected the issue. All 9,994 source sales values fit four decimal places. Independent integer-unit calculations validate rankings and quartiles. A DuckDB aggregation workaround (`perfect_ht_threshold = 0`) was applied in Batch 02 after an engine error. Product names are representative where IDs have multiple names; source records remain unchanged.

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

## Verification

Reported local execution on 17 December 2026: 18/18 pytest tests passed (9.17 seconds on latest run); Ruff lint passed; 17 files already formatted; pip check reported no broken requirements. Eight Batch 02 revenue reconciliations passed. Two scheduled refresh cycles completed automatically. Separate quartile validation passed (466, 466, 465, 465 products). Isolated Superstore ingestion created a temporary database, reconciled records, passed integrity checks and preserved an unrelated table on repeated import. These results do not establish exhaustive requirement coverage.

## Limitations

- The recommended NSE historical dataset was unavailable; the Nifty 500 constituent list is a substitute, not historical stock prices. Company approval is pending.
- Currency and dataset redistribution rights have not been verified.
- Eight pipeline queries cover core KPIs; coverage of every required KPI remains to be confirmed. Power BI import compatibility is intended, not demonstrated integration.
- Refresh files are published individually; interrupted runs may be incomplete. Use finite runs and retain verified outputs only.
- Full clean-room reproduction, privacy review and portal acceptance remain pending.
