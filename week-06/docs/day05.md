# CRM sales pipeline

A manager can use the performance tab to compare sales agents, regions, managers and products. The Ask Vanna tab answers one supported portfolio KPI at a time. Dashboard filters do not change its answers.

## Architecture

~~~mermaid
flowchart LR
 A[Maven CRM CSVs] --> B[SQLite tables and views]
 B --> C[Streamlit performance]
 B --> D[PostgreSQL reporting copy]
 D --> E[Superset draft]
 F[Business question] --> G[Vanna and ChromaDB]
 G --> H[Local Qwen model]
 H --> I[SQLGlot and KPI allowlist]
 I --> J[Read-only SQLite query]
 B --> J
 J --> K[Answer and SQL]
~~~

## Reproduce locally on Windows

Use Python 3.11 in the project environment with Ruff, pytest and Playwright plus Edge or Chrome. The separate Vanna environment at %USERPROFILE%\Vanna AI\.venv uses Vanna 0.7.9, ChromaDB 0.6.3, SQLGlot 30.38.0, Streamlit 1.68.0, pandas 2.2.3 and Plotly 6.1.2. Install the qwen2.5-coder:3b model in Ollama. Keep credentials in the ignored environment directory. This deployment expects the Day 3 Docker project, containers and credentials. On a fresh installation follow the [Day 3 setup](day03.md) first.

Run from the repository root with the project environment active.

~~~bat
python week-06\scripts\setup_crm.py
"%USERPROFILE%\Vanna AI\.venv\Scripts\python.exe" week-06\scripts\train_crm.py
python week-06\scripts\crm_dashboard.py
~~~

Use [Streamlit](http://127.0.0.1:8502) and the [local CRM draft](http://127.0.0.1:8088/superset/dashboard/p74-crm-sales-day05/). Local links require services running on your own machine.

## Results and limitations

The fictional [Maven Analytics CRM dataset](https://mavenanalytics.io/data-playground/crm-sales-opportunities) contains 8,800 opportunities. Of 6,711 closed deals, 4,238 were won and 2,473 lost. Won revenue was $10,005,534. The 63.15% win rate excludes 2,089 open deals. The average won deal was $2,360.91.

The remaining open pipeline has no recorded negotiated value. The $4,966,215 list-price estimate assumes one unit per open deal. Review quantities and negotiated prices before forecasting. Compare win rates with the number of closed deals to avoid overinterpreting small samples.

The CRM retrieval index uses word overlap and cosine similarity. The model selects one of twelve precomputed measures. It matched the expected column and value for ten held-out first answers. This test does not measure arbitrary SQL generation. A permitted column can still be the wrong business metric. Check the displayed SQL and definition.

[Source checks](../reports/evaluation/day05_crm.json) · [Question results](../reports/evaluation/day05_vanna_20261224T183305994640Z.json) · [Dashboard checks](../reports/evaluation/day05_dashboard.json)

![Natural language query](../screenshots/day_05/W6D5_02_natural_language_interface.png)

![Superset CRM](../screenshots/day_05/W6D5_03_superset_crm.png)
