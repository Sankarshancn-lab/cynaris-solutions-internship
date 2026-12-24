# Final visual checklist (manual approval required)
Launch: `.venv\Scripts\python.exe -m streamlit run app/app.py --server.port 8507`.

Use the Superstore sample and existing NSE data only. Save screenshots with the
following names in week-07/screenshots/; automated screenshots are in a dated
subfolder when available. Review content, readable labels, contrast, clipping and errors.

- 01_data_workspace.png — sample 9,994 rows, 21 columns, zero missing/duplicate rows; try an uploaded CSV too.
- 02_executive_overview.png — revenue, profit, margin, distinct orders and both charts.
- 03_ai_analyst.png — total revenue question; verify value and CSV download.
- 04_automated_eda.png — inspect tabs; open both generated HTML reports and test downloads.
- 05_visualization.png — compare Plotly/ECharts; inspect all chart types; verify chart-data export.
- 06_sql_analyst.png — Superstore total loss, SQL preview and execution; additionally verify NSE count 500,
  largest industry Financial Services (98), invalid input rejection and results download.
- 07_query_history.png — both query types recorded; verify export and clear.
- 08_system_status.png — inspect status and check live services.

Confirm no unexpected errors and review the screenshots before approving final Git changes.
Do not capture credentials, personal datasets or other sensitive content. Do not commit
HTML reports, raw model logs or private data without explicit review.
