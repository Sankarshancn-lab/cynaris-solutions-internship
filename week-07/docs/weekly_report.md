# Week 7 — CIA Data Analyst Mode

Project: MetricLoom BI (P74)

## Practical work

| Day | Implemented work | Final-run evidence |
|---|---|---|
| W7D1 | CSV upload, profiling, PandasAI restricted-plan analysis and local Ollama | Validated |
| W7D2 | ydata-profiling and SweetViz in isolated environment; HTML exports | Validated |
| W7D3 | Eight chart types, Plotly and Apache ECharts, recommendations and CSV export | Validated |
| W7D4 | Vanna AI / ChromaDB / Ollama, two SQLite tables, read-only guarded SQL | Validated |
| W7D5 | Integrated eight-page app, executive KPIs, histories, result exports | Validated tests |

## Final QA

- Technical QA: Validated
- Unit/integration/AppTest count: 73
- Independent security/integrity checks: Validated
- Screenshot capture: Manual capture required (Playwright unavailable)
- Human visual review: pending; automated screenshots alone are not visual approval.
- Git commit, push and internship portal submission: not attempted.

## Performance and reference outputs

- rows: 9994
- columns: 21
- revenue: 2297200.8603
- profit: 286397.0217
- orders: 5009
- profit_margin_pct: 12.467217240315605
- companies: 500
- seconds: 0.031
- csv_live_median_seconds: 0.51
- csv_live_max_seconds: 4.56
- eda_live_median_seconds: 6.595
- eda_live_max_seconds: 9.28
- sql_live_median_seconds: 0.62
- sql_live_max_seconds: 1.08

## Limitations

- Single-user local prototype; no authentication, production deployment or formal security audit.
- Local model accuracy is demonstrated on the recorded finite test set, not arbitrary business questions.
- CSV queries use a restricted validated analytical plan, not arbitrary generated Python.
- EDA may sample larger datasets; SweetViz excludes high-cardinality columns in its configured mode.
- SQL output is limited to approved databases/tables, 1,000 displayed rows and time-bounded execution.
- Session history is not a durable multi-user audit log; reports may contain dataset values.

## Evidence

See reports/m6_status.json, reports/m6_pytest.xml, reports/m6_security.txt, reports/m1_live.json, reports/m2_live.json, reports/m3_live.json and reports/m4_live.json. Screenshot checklist: docs/m6_visual_checklist.md. Review all evidence before submission.
