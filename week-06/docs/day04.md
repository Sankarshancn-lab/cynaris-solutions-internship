# Executive reporting

Run `python week-06/scripts/day04.py` from the internship root with the project environment active, Superset and Ollama running and the Day 2 Chroma collection available.
Open [the report](../reports/day04/day04.html) locally. Use Inspect SQL to audit each match or Filter in Superset to explore the underlying dashboard.

```mermaid
flowchart LR
 Q[Five KPI questions] --> V[Vanna with Chroma and Ollama]
 V --> G[SQLGlot and SQLite authorizer] --> S[Read-only SQLite]
 P[PostgreSQL reporting copy] --> A[Superset chart API]
 A --> C[Compare results]
 S --> C
 C --> R[Executive report and CSV]
```

The report combines independent live queries. Generated SQL runs only in SQLite. Superset supplies the trend, regions, margin and comparison values. It receives no generated SQL. The report is a snapshot. Dashboard filters do not update the saved HTML. Counts must agree exactly and monetary values must agree within half a cent. The five questions reuse the baseline for regression testing and do not measure general accuracy.

[Evidence](../reports/evaluation/day04_validation.json) · [CSV](../reports/day04/day04_metrics.csv)

![Executive overview](../screenshots/day_04/W6D4_01_executive_reporting.png)

![Integration checks](../screenshots/day_04/W6D4_02_integration_validation.png)
