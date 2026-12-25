# MetricLoom BI — Forecasting Studio

Week 10 of P74 extends the internship repository with a local sales planning dashboard. Analysts can compare four weekly revenue estimates, inspect unusual weeks and evaluate a separate educational NIFTY 50 scenario.

## What the results mean

The reviewed Superstore run selected ARIMA(0,1,1) with validation MAE of $7,255.68 against $8,254.12 for the seasonal benchmark. Its four-week test MAE was $5,668.59 with 25.05% WAPE. Forecast sales for January 1–28, 2018 total about $88,049. A flat weekly forecast reflects the model's lack of drift. Wider bands indicate increasing uncertainty. Use the range when testing inventory plans.

Two of 77 monitored weeks triggered both detectors. Another 23 triggered one. Check promotions and transaction mix before drawing conclusions.

On the ten-session NIFTY 50 test, the last-close benchmark achieved 176.025 points MAE versus 2,042.13 for Prophet. The benchmark also won validation. The displayed Prophet projection is educational. Its underprediction makes it unsuitable for decisions based on this evaluation alone.

## Architecture

```mermaid
flowchart TD
    S[Superstore transactions] --> W[Weekly aggregation]
    W --> A[ARIMA and baselines]
    W --> D[Anomaly detection]
    M[NIFTY 50 closes] --> P[Prophet and last close]
    P --> E[Chronological evaluation]
    A --> E
    E --> R[Local reports]
    D --> R
    R --> U[Streamlit and Plotly]
```

The app directory contains the entry point. The src/forecasting package separates ingestion, models, evaluation, monitoring, charts and display. Tests cover analytical and application behavior. Local inputs and generated results stay in .runtime. No cloud credentials are needed.

## Reproduce on Windows x64

Use the existing repository and Python 3.11.9. From week-10, create the environment only on a fresh checkout. Review [local inputs](docs/data_sources.md) before running the pipeline.

```cmd
..\week-07\.venv\Scripts\python.exe -m venv .venv
.venv\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r requirements-locks\windows-py311.txt
if not exist .runtime\market mkdir .runtime\market
```

Place the local market CSV in that folder. Then run these commands from week-10.

```cmd
set "PYTHONPATH=%CD%\src"
.venv\Scripts\python.exe -m forecasting.pipeline
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m ruff format --check app src tests
.venv\Scripts\python.exe -m ruff check --no-fix app src tests
.venv\Scripts\python.exe -m pytest -q tests
.venv\Scripts\python.exe -m streamlit run app\main.py --server.address 127.0.0.1 --server.port 8510 --browser.gatherUsageStats false --theme.base light
```

Open http://127.0.0.1:8510. Use the sidebar to examine sales, model comparison, patterns, alerts and market results. Download filtered CSVs from each view. Refresh the page after recomputing forecasts. The dashboard reads stored results. Selecting fewer weeks changes the displayed slice only.

## Evidence and limitations

See [methods](docs/methodology.md), [validation](docs/validation_summary.md), [screenshots](docs/screenshot_checklist.md) and [demo](docs/demo_checklist.md). Keep raw data, environments, runtime files and logs out of Git. Only include approved screenshots. Future work includes longer prospective evaluation, additional seasonal baselines and measuring interval coverage on new observations.
