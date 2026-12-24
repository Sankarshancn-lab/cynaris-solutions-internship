# MetricLoom BI — P74 runbook

## Prerequisites
Windows with the existing Week 7 app environment (.venv), EDA worker environment
(.venv-eda), and the previously validated sibling Vanna AI project environment.
Ollama must have qwen2.5-coder:3b available locally. The app reads the repository's
data/processed/superstore_cleaned.csv and database/internship.db.

## Start in Windows CMD
```cmd
cd /d "%USERPROFILE%\cynaris-solutions-internship\week-07"
.venv\Scripts\activate.bat
.venv\Scripts\python.exe -m streamlit run app/app.py --server.address 127.0.0.1 --server.port 8507
```
Open http://127.0.0.1:8507. Do not expose the unauthenticated local app publicly.

## Architecture
- Streamlit UI in app/app.py; local CSV parsing/profiling in src/data_workspace.py.
- PandasAI uses a validated plan with deterministic Pandas calculations, not arbitrary generated code.
- EDA subprocess runs real ydata-profiling and SweetViz in .venv-eda.
- Plotly/ECharts share calculated chart specifications.
- Vanna retrieves training examples/DDL with ChromaDB and uses local Ollama to generate SQL.
- SQLGlot and the independent SQLite authorizer/preparation protect read-only execution.
- Session-local dataset state/history; local CSV/HTML exports.

## Revalidation
Run the final QA installer from week-07. It reruns the full suite and real
benchmarks. Package snapshots are in reports/m6_*_freeze.txt. Before attempting
to reproduce on a different machine, review those snapshots and the existing
requirements files; do not blindly upgrade or replace the environments.

See docs/weekly_report.md and docs/m6_visual_checklist.md. Review and authorize
the Week 7 commit separately. Do not include environments, backups, Chroma
stores, raw reports/logs or sensitive dataset content in the commit.
