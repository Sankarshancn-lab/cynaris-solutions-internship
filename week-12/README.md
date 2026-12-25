# MetricLoom | Retail analytics

A local sales dashboard for exploring Superstore performance, selecting reports with natural language and checking query decisions.

![Sales dashboard](screenshots/01-overview.webp)

## Run on Windows

Use Python 3.11 and open CMD in week-12. Supply the original authorized Superstore SQLite snapshot at `../database/internship.db`. The database is excluded from the Week 12 submission. The app verifies its SHA-256 and KPI baseline. A newly recreated database with different bytes requires fresh validation before replacing this baseline.

```cmd
py -3.11 -m venv "%LOCALAPPDATA%\MetricLoom\release"
call "%LOCALAPPDATA%\MetricLoom\release\Scripts\activate.bat"
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

For model-based selection, run Ollama locally with `qwen2.5-coder:3b`. Example matching remains available offline. Try “Which region has the highest revenue?” and repeat the report to observe cache status.

## Architecture and evidence

SQLite → validated analytical snapshot → restricted SQL gateway and registered report cache → Streamlit and Plotly. Model output selects a report ID. Every report uses a fixed SQL template. The Outlook page shows a seasonal baseline and robust year-over-year deviation screening.

M1 inventories the project. M2 builds and benchmarks the analytical projection. M3 implements caching. M4 implements the gateway. M5 verifies historical evidence. M6 supplies the application. M7 tests its interface. The numbered scripts preserve the original QA workflow and require local evidence folders and the historical Git baseline. Use app.py after committing. It reuses the UI and verifies the input database independently of the current commit.

[Weekly report](WEEKLY_REPORT.md) · [Quality summary](QA_SUMMARY.json) · [Tracker](TRACKER.md)

## Demonstration gallery

- [Overview](screenshots/01-overview.webp)
- [Categories](screenshots/02-categories.webp)
- [Ollama](screenshots/03-ollama.webp)
- [Regional Chart](screenshots/04-regional-chart.webp)
- [Regional Sql](screenshots/05-regional-sql.webp)
- [Category Chart](screenshots/06-category-chart.webp)
- [Category Sql](screenshots/07-category-sql.webp)
- [Outlook](screenshots/08-outlook.webp)
- [Audit](screenshots/09-audit.webp)
