# Week 03 — Data Visualization and Business Intelligence

## Project Overview

This project develops business intelligence solutions using the Superstore
Sales dataset, transforming validated transactional data into analytical
dashboards and business performance reports.

## Technologies

- Microsoft Power BI
- Microsoft Excel
- Google Looker Studio
- Python
- Pandas
- DAX
- TMDL
- Ruff

## Business KPIs

| KPI | Value |
|---|---:|
| Total Revenue | $2,297,200.86 |
| Total Profit | $286,397.02 |
| Total Orders | 5,009 |
| Average Order Value | $458.61 |
| Profit Margin | 12.47% |
| Transaction Records | 9,994 |

## Power BI Dashboard

- Star schema with one fact table and four dimension tables.
- 16 DAX measures.
- Four report pages containing 42 visuals.
- Time intelligence calculations.
- Regional row-level security.
- Drilldown hierarchy.
- MTD and YTD bookmarks.
- Page navigation and tooltip page.

![Executive Overview](screenshots/W3_01_powerbi_executive_overview.png)

![Revenue Trends](screenshots/W3_02_powerbi_revenue_trends.png)

![Star Schema](screenshots/W3_05_powerbi_star_schema.png)

## Excel Business Analysis

- Native PivotTable and PivotChart.
- Year and Quarter slicers.
- Revenue analysis by region and category.
- Three discount what-if scenarios.
- Scenario summary and comparison chart.

![Scenario Model](screenshots/W3_12_excel_scenario_model.png)

![PivotTable](screenshots/W3_13_excel_pivot_table.png)

## Looker Studio

The report was initialized and connected to the validated Superstore
dataset. The revenue scorecard was successfully configured.

Monthly actuals and targets were prepared and validated across 48 months.

The remaining sales visuals and native blended dashboard are pending.

The monthly target is an illustrative planning assumption rather than
an actual company-approved target.

## Project Validation

| Validation | Result |
|---|---|
| Power BI Structural Checks | 17/17 PASS |
| Excel Scenario Reconciliation | 3/3 PASS |
| Excel Saved PivotTable Metrics | PASS |
| Looker Studio Input Data Checks | 7/7 PASS |
| Screenshot Integrity | 14/14 PASS |
| Original Python Script Linting | PASS |

## Repository Structure

- excel/ — Excel analytical workbook
- powerbi/ — Power BI reports and semantic model
- looker/ — Looker Studio resources
- outputs/ — Prepared analytical data
- reports/ — Validation reports
- screenshots/ — Implementation evidence
- scripts/ — Data preparation and dashboard scripts

## Reproducibility

Run the Power BI structural validation from the repository root:

    python week-03-data-visualization-dashboards/scripts/validate_powerbi_project.py

## Implementation Status

Power BI and Excel deliverables have been implemented and validated
at the structural and saved-file levels.

Looker Studio data preparation is complete, while its remaining live
dashboard implementation is pending.