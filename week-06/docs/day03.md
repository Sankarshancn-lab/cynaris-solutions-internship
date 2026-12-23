# Day 3 | Superstore sales and profitability

The private Superset dashboard uses the PostgreSQL reporting copy with read-only access. The original SQLite database supplies independent reference values.

## Interactive review

Select order date, region, category or segment. Use the monthly trend zoom and hover over profit bars. Products are ranked by revenue with ten per page.

## Validation

Twelve chart queries and six restricted KPI queries were reconciled with SQLite. The combined test used West, Technology, Consumer and 2017. The browser separately verified West revenue of $725,457.82.

[SQL Lab](../reports/evaluation/day03_sql_lab.json) | [Dashboard checks](../reports/evaluation/day03_dashboard.json)

![Overview](../screenshots/day_03/W6D3_01_overview.png)

![West](../screenshots/day_03/W6D3_02_west.png)

Keep raw exports and credentials private. Run setup_superset.py, connect_day03.py and dashboard_day03.py in order on a clean local setup. The final refinement script targets dashboard 1 and chart IDs 1 through 12. Do not rerun the original dashboard builder after refining the titles.
