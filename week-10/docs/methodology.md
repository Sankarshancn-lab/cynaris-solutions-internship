# Forecasting methods

The evaluation uses expanding windows. Four sales validation origins each skip one incomplete reporting week and score the next four Sundays. Choose the lowest pooled validation MAE before measuring final test error. Refit through 24 December 2017 and skip the partial year-end week. The heatmap assigns whole weeks to their ending month and cannot reconcile to transaction-date monthly accounts.

ARIMA(0,1,1) has no drift. Differencing was a candidate evaluated by validation, not a conclusion forced by the ADF test. Nominal 90% intervals are model estimates with no guaranteed empirical coverage.

The market analysis scores two validation blocks and a final test of ten sessions each. A preliminary shorter-history experiment used the same test dates. Treat comparisons as descriptive. The trend-only Prophet scenario and the last-close benchmark are evaluated in index points. Future dates are estimated and require independent exchange-calendar confirmation.

See [technical notes](forecasting.md) for fit settings, diagnostics, isolation scores and robust thresholds.
