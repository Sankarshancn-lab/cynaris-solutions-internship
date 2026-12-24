# Week 7 requirements tracker

| Task | ID | Requirement | Status | Implementation / Evidence |
|---|---|---|---|---|
| M0 | R01 | Discovery and preserve prior weeks | Validated | M0 report; pre/post checks |
| M0 | R02 | Week 7 dependency compatibility | Validated | reports/m1_pip_check.txt |
| W7D1 | R03 | CSV upload and validation | Validated | src/data_workspace.py; tests/test_m1.py; browser upload pending |
| W7D1 | R04 | Metadata, missing, duplicates, preview and export | Validated | app/app.py; tests/test_m1.py |
| W7D1 | R05 | PandasAI restricted-plan integration | Validated | reports/m1_live.json |
| W7D1 | R06 | Local Ollama integration and six business questions | Validated | reports/m1_live.json |
| W7D1 | R07 | No unrestricted Python; plan validation | Validated | src/analyst.py; tests/test_m1.py |
| W7D2 | R08 | ydata-profiling | Validated | reports/m2_live.json; scripts/eda_worker.py |
| W7D2 | R09 | SweetViz | Validated | reports/m2_live.json; scripts/eda_worker.py |
| W7D2 | R10 | Downloadable profiling reports | Validated | User screenshots and both downloaded HTML files inspected |
| W7D3 | R11 | Plotly charts | Validated | src/chart_renderers.py; reports/m3_live.json; browser visual check pending |
| W7D3 | R12 | ECharts charts | Validated | src/chart_renderers.py; reports/m3_live.json; browser visual check pending |
| W7D3 | R13 | Chart recommendations | Validated | src/chart_data.py; tests/test_m3.py |
| W7D4 | R14 | Vanna AI | Validated | src/vanna_backend.py; reports/m4_live.json |
| W7D4 | R15 | AST validation and read-only DB | Validated | src/sql_security.py; tests/test_m4.py |
| W7D4 | R16 | SQL accuracy | Validated | reports/m4_live.json; reference SQL comparison |
| W7D5 | R17 | Unified application | Validated | app/app.py; reports/m5_pytest.xml; browser visual QA pending |
| W7D5 | R18 | Session state and query history | Validated | src/workspace_state.py; tests/test_m5.py; session-only history |
| W7D5 | R19 | Enterprise UI | Validation pending | src/business_overview.py; app/app.py; visual inspection required |
| M6 | R20 | Final QA and security | Validated | reports/m6_status.json; reports/m6_pytest.xml; live and security evidence |
| M6 | R21 | Screenshots and documentation | Validation pending | docs/weekly_report.md; docs/m6_visual_checklist.md; visual review pending |
| M6 | R22 | GitHub and portal submission | Pending | Git and portal approval required; no submission attempted |

M1 limitations: restricted planning only; OS-level isolation and visual review pending. No commit or push.

## Post-M6 branding and screenshot organization

- Dashboard: MetricLoom BI. Post-change regression: Validated.
- Local organized evidence: 0/19 reviewed screenshot names present.
- Original screenshots are pre-rebrand evidence; fresh branded visual review remains pending.
- NSE automobile query used a nonmatching literal; dataset label is Automobile and Auto Components.
- No Git commit, push or portal submission attempted.

## Pre-commit structure review

- Historical root files archived: 14/14.
- Cleanup regression: Validated.
- Git candidates require manual review; no staging or submission attempted.
