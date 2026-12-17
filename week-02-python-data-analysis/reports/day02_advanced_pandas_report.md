# Day 2 - Advanced Pandas and Seasonal Analysis

## 1. Objectives

- Build region-category revenue pivot tables.
- Perform daily time-series aggregation.
- Calculate trailing seven-day rolling average revenue.
- Decompose monthly revenue into four components.
- Identify recurring seasonal revenue patterns.

## 2. Dataset

- Dataset: Superstore Sales
- Records: 9,994
- Total revenue: 2,297,200.8603
- First order date: 2014-01-03
- Last order date: 2017-12-30
- Daily observations: 1458
- Monthly observations: 48

Revenue is measured in original dataset units.

## 3. W2D2T1 - Pivot Tables and Time Series

The revenue pivot uses pandas.pivot_table() with
region as rows and category as columns.

### Revenue reconciliation

| Aggregation | Revenue |
|---|---:|
| Source dataset | 2,297,200.8603 |
| Pivot grand total | 2,297,200.8603 |
| Daily revenue | 2,297,200.8603 |
| Monthly revenue | 2,297,200.8603 |

All aggregation totals reconcile successfully.

### Rolling average methodology

Transactions are aggregated into consecutive calendar days.

Days without recorded orders receive zero recorded revenue.

The rolling average uses seven consecutive daily observations.
The first six rolling values remain undefined because a full
seven-day window is not yet available.

### Business findings

- Highest recorded daily revenue: 2014-03-18
- Daily revenue: 28,106.72
- Highest seven-day average date: 2014-03-23
- Seven-day average: 5,453.83

![Daily Revenue](../outputs/figures/day_02/08_daily_rolling_revenue.png)

## 4. W2D2T2 - Seasonal Decomposition

Monthly revenue is derived from the daily revenue series.

Classical additive decomposition is applied with a
12-month seasonal period.

Observed = Trend + Seasonal + Residual

A 12-month period represents an annual seasonal cycle.
The additive model expresses seasonal effects in absolute
revenue units and does not require strictly positive values.

This is a descriptive modeling choice, not a claim that
the additive model is superior to every alternative.

Boundary trend and residual values are intentionally
left undefined rather than fabricated or extrapolated.

### Business findings

- Highest observed month: November 2017
- Highest observed monthly revenue: 118,447.82
- Strongest estimated seasonal month: Dec
- Seasonal contribution: 34,994.88
- Weakest estimated seasonal month: Feb
- Seasonal contribution: -28,141.54
- Missing boundary trend values: 12

The highest observed revenue month is distinguished from
the strongest recurring seasonal contribution.

![Decomposition](../outputs/figures/day_02/09_seasonal_decomposition.png)

![Seasonal Pattern](../outputs/figures/day_02/10_monthly_seasonal_pattern.png)

## 5. Validation

| Check | Result |
|---|---|
| Pivot reconciliation | PASS |
| Daily revenue reconciliation | PASS |
| Monthly revenue reconciliation | PASS |
| Regular monthly frequency | PASS |
| Minimum seasonal history | PASS |
| Additive reconstruction | PASS |

## 6. Deliverables

- revenue_pivot.csv
- daily_rolling_revenue.csv
- seasonal_components.csv
- Three high-resolution PNG visualizations
- Two executable notebooks

## 7. Limitations

Missing transaction dates represent zero recorded revenue.
This assumes the source dataset is complete within its
observed date range.

The first and last calendar months have partial observed
date coverage, which may influence seasonal estimates.

Seasonal decomposition describes historical patterns.
It is not a validated forecasting model.

## 8. Conclusion

The analysis provides reconciled revenue summaries,
smoothed daily trends and interpretable monthly
seasonal patterns.

Final approval requires automated tests, notebook execution
and visual inspection.
