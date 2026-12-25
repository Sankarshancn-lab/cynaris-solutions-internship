# Forecasting Studio

Run the M1–M3 pipeline before the dashboard. The dashboard reads local exports on each interaction and never retrains a model. In CMD from week-10, set the source path and start the app.

```cmd
set "PYTHONPATH=%CD%\src"
.venv\Scripts\python.exe -m streamlit run app\main.py --server.address 127.0.0.1 --server.port 8510 --server.headless true --browser.gatherUsageStats false --theme.base light --theme.primaryColor "#00877e"
```

Open http://127.0.0.1:8510 and stop with Ctrl+C. Use the same source path for pytest. Tests in test_studio.py exercise the current analytical exports. A missing market CSV is a valid empty state for UI testing only.

## Demonstration

1. Capture the sales view with the selected model and the four weekly projections. Download a forecast CSV and compare its rows with the table.
2. Compare validation and test scores. Explain why the four-week test alone cannot establish consistent performance.
3. Capture training-only seasonal estimates and check the partial months in the heatmap.
4. Show high-priority weeks, their expected sales and both detection methods. Download the filtered report.
5. After importing official NIFTY data, verify source dates, the last-close benchmark and future calendar before capturing the market view. Do not submit an empty page as forecasting evidence.
