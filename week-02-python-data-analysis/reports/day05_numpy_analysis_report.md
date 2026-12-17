# Day 5 - NumPy Time-Series Analysis

## 1. Objectives

- Calculate monthly revenue growth with NumPy.
- Compute a trailing four-week moving average.
- Identify maximum and minimum revenue months.
- Append retrospective analytical features.
- Preserve original transaction records.

## 2. Dataset

- Input: Day 4 clean_data.csv
- Input rows: 9,994
- Input columns: 21
- Total revenue: 2,297,200.8603
- Total profit: 286,397.0217

Revenue is expressed in original dataset units.

## 3. Monthly Revenue Growth

Monthly revenue is calculated using calendar-month sales totals.

NumPy np.diff() computes consecutive monthly differences.

Growth percentage equals the current revenue minus previous
revenue, divided by previous revenue, multiplied by 100.

The initial month and periods with zero previous-month revenue
have undefined growth values rather than fabricated percentages.

### Results

| Metric | Result |
|---|---:|
| Monthly observations | 48 |
| Highest monthly growth | +1132.13% |
| Lowest monthly growth | -75.25% |
| Undefined growth values | 1 |

![Monthly growth](../outputs/figures/day_05/18_monthly_revenue_growth.png)

## 4. Four-Week Moving Average

Weekly revenue is aggregated into Monday-start,
Sunday-end calendar weeks.

NumPy sliding_window_view() creates four-observation windows.

The average is calculated from the current week and
the preceding three weeks.

The initial three moving-average values remain undefined
because complete four-week histories are unavailable.

### Results

| Metric | Result |
|---|---:|
| Weekly observations | 209 |
| Moving-average window | 4 weeks |
| Highest moving average | 27,948.30 |
| Undefined moving averages | 3 |

![Weekly average](../outputs/figures/day_05/19_weekly_moving_average.png)

## 5. Revenue Extremes

NumPy argmax() and argmin() identify the recorded revenue
extremes. Ties return the first chronological occurrence.

| Metric | Result |
|---|---|
| Maximum revenue month | November 2017 |
| Maximum monthly revenue | 118,447.82 |
| Minimum revenue month | February 2014 |
| Minimum monthly revenue | 4,519.89 |

## 6. Dataset Enrichment

Six additional fields are appended:

- revenue_month
- week_start
- monthly_revenue
- monthly_growth_pct
- weekly_revenue
- moving_average_4_weeks

Monthly features are joined using calendar-month keys.
Weekly features are joined using Monday-start week keys.

Both joins enforce many-to-one relationships.

### Reconciliation

| Validation | Result |
|---|---:|
| Input rows | 9,994 |
| Output rows | 9,994 |
| Output columns | 27 |
| Appended columns | 6 |
| Original revenue | 2,297,200.8603 |
| Enriched revenue | 2,297,200.8603 |
| Original profit | 286,397.0217 |
| Enriched profit | 286,397.0217 |

All original transaction-level fields are preserved.

## 7. Validation

| Check | Status |
|---|---|
| Monthly revenue reconciliation | PASS |
| Weekly revenue reconciliation | PASS |
| Feature-key alignment | PASS |
| Original row-count preservation | PASS |
| Revenue preservation | PASS |
| Profit preservation | PASS |
| Original field preservation | PASS |

## 8. Limitations

These features are retrospective descriptive analytics.

Monthly and weekly aggregates are repeated across matching
transaction rows. They must not be summed at transaction level.

Full-period revenue features include information from later
transactions within the same period. They would cause temporal
data leakage if directly used as forecasting inputs.

Days or periods without transactions are interpreted as
zero recorded revenue within the observation range.

Boundary weeks and months may contain partial date coverage.

Undefined growth and moving-average values are intentional.

## 9. Deliverables

- monthly_revenue_growth.csv
- weekly_moving_average.csv
- numpy_enriched_data.csv
- Two high-resolution PNG visualizations
- Executed NumPy notebook
- Automated tests

## 10. Conclusion

The NumPy implementation provides vectorized revenue-growth
calculations, smoothed weekly revenue patterns and auditable
transaction-level feature enrichment.

Final verification requires successful notebook execution,
automated testing and deliverable inspection.
