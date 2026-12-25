# MetricLoom BI | Forecasting and anomaly review

Run from week-10 in CMD after setup.

```cmd
set "PYTHONPATH=%CD%\src"
.venv\Scripts\python.exe -m pytest -q tests
.venv\Scripts\python.exe -m forecasting.pipeline
```

Use only outputs from successful runs in .runtime/analysis. The current summary identifies available modules. Ignore old market exports if the summary reports missing or invalid input. HTML charts work offline.

## Weekly sales in USD

Keep complete Monday–Sunday bins only. A missing week stops the run. Training ends on 24 December 2017. The partial following week is excluded. Forecast leads 2–5 cover 1–28 January 2018 relative to the historical series.

Four expanding validation folds and one final test each skip one week before scoring four weeks. The next origin includes all previous scored observations. Rank by pooled validation MAE, using model name for ties. The test only measures generalization. Refit on all complete weeks. Compare last value and lag 52 with ARIMA(1,0,0) for level persistence and ARIMA(0,1,1) for changes with short memory. Bias is predicted minus observed. WAPE is undefined for all-zero actuals.

The initial training window supplies robust STL with period 52, ADF tests of the unit root null, ACF and PACF. Decomposition is descriptive and never feeds predictions. Fewer than four annual cycles limit seasonal conclusions. Rolling mean and sample deviation use 13 weeks. Small Ljung–Box p-values at lag 12 suggest residual dependence. ARIMA bands use nominal 90% model intervals. Baseline bands use the higher empirical 90th percentile of 16 absolute validation errors. These are rough ranges with no coverage guarantee. Negative limits are statistical uncertainty, not expected negative demand.

## Monitoring

Subtract the lag-52 value to reduce seasonal effects. Add the previous 26 differences' median to last year's sales for expected revenue. Flag an absolute robust score above 3.5 using 1.4826 times trailing MAD with a USD 0.01 floor. Fit 200 isolation trees on the first 52 eligible weeks of annual changes, weekly changes and robust scores. Score only later weeks. A positive inverted decision function triggers review with automatic contamination. Two flags give high priority. Check promotions and order mix before inferring a cause. There are no fraud labels.

## NIFTY 50 in index points

Use Historical Index Data from https://www.niftyindices.com/reports/historical-data and export NIFTY 50 Date and Close. Save original CSV exports in .runtime/market only. Use one index and consistent units. Multiple annual files can overlap if closes agree. Check source manually when index labels are absent. Retain download dates separately. Files stay local.

Prophet estimates a regularized piecewise trend. Calendar seasonality is disabled because no repeatable cycles have been established. Report two ten-session validation windows and a separate ten-session test against a flat last close. Future values are Prophet scenarios even if the benchmark wins. Intervals are nominal 90%. Only observed sessions enter evaluation. Future weekdays exclude known NSE holidays when the installed calendar covers them. Verify dates against exchange notices, especially special sessions. Educational use only.
