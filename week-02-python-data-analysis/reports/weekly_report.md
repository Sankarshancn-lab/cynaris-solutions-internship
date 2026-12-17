# Week 2 - Consolidated Technical Report

## Internship Information

- Company: Cynaris Solutions
- Project: SQL Business Intelligence with Vanna AI
- Assignment: Python for Data Analysis

## Executive Summary

Week 2 implements a reproducible business analytics workflow
using the validated Superstore Sales dataset.

The completed work covers visualization, advanced Pandas,
statistical analysis, customer analytics, data cleaning,
automated data quality and NumPy feature engineering.

## Verified Achievements

| Metric | Result |
|---|---:|
| Confirmed tasks verified | 9 |
| Executed notebooks | 7 |
| Professional visualizations | 19 |
| Automated tests passed | 84 |
| Data quality checks passed | 74 |
| Failed tests | 0 |
| Test warnings | 0 |
| Ruff violations | 0 |
| Original records preserved | 9,994 |
| Original revenue | 2,297,200.8603 |
| Original profit | 286,397.0217 |

## Skills Demonstrated

- Python modular programming
- Pandas aggregation and time-series processing
- NumPy vectorized calculations
- Statistical exploratory analysis
- Business intelligence visualization
- Customer retention and segmentation
- Data cleaning and quality assurance
- Automated notebook execution
- Unit and regression testing
- Technical documentation

## Scope Note

Nine confirmed tasks have been verified.

W2D5T2 remains pending official confirmation and is not
represented as completed.

The following sections contain the individual technical
reports generated during task execution.

---

# W2D1T1 - Initial KPI Visualizations

## 1. Objective

Analyze Superstore revenue trends, regional performance,
category distribution and product subcategory performance
using four business intelligence visualizations.

## 2. Dataset

- Dataset: Superstore Sales
- Records analyzed: 9,994
- Total revenue: 2,297,200.8603
- Revenue unit: Original dataset units
- Monthly observations: 48
- Regions: 4
- Categories: 3
- Category-subcategory combinations: 17

Revenue is calculated as the sum of order-line sales.
Quantity and discounts are not applied a second time.

## 3. Monthly Revenue Trend

![Monthly Revenue](../outputs/figures/day_01/01_monthly_revenue_trend.png)

The highest revenue month was November 2017,
with recorded revenue of 118,447.82.

Missing months represent zero recorded revenue.

## 4. Revenue by Region

![Regional Revenue](../outputs/figures/day_01/02_regional_revenue.png)

The leading region was West,
generating 725,457.82, equivalent to
31.58% of total revenue.

The lowest revenue region was South,
generating 391,721.91.

## 5. Category Distribution

![Category Distribution](../outputs/figures/day_01/03_category_distribution.png)

The leading category was Technology,
generating 836,154.03, or
36.40% of total revenue.

The pie chart measures revenue contribution,
not transaction count or product quantity.

## 6. Additional Subcategory Visualization

![Subcategory Revenue](../outputs/figures/day_01/04_subcategory_revenue.png)

The leading category-subcategory combination was
Technology / Phones, generating 330,007.05.

This is the additional fourth visualization required
by the task deliverable.

## 7. Revenue Reconciliation

| Aggregation | Total Revenue |
|---|---:|
| Source dataset | 2,297,200.8603 |
| Monthly revenue | 2,297,200.8603 |
| Regional revenue | 2,297,200.8603 |
| Category revenue | 2,297,200.8603 |
| Subcategory revenue | 2,297,200.8603 |

All four aggregation totals reconciled successfully.

## 8. Conclusion

The four visualizations provide complementary views
of revenue performance and product contribution.

These results describe historical business performance
and do not establish causal relationships.

Submission verification requires executed notebook,
passing automated tests and inspected PNG outputs.

---

# W2D1T2 — Advanced Visualizations

## 1. Objective

Develop advanced business intelligence visualizations using
Seaborn and Plotly to analyze regional revenue trends,
product hierarchy and annual revenue performance.

## 2. Dataset

- Dataset: Superstore Sales
- Records analyzed: 9,994
- Total revenue: 2,297,200.8603
- Revenue unit: Original dataset units

Revenue is calculated by summing order-line sales.
No additional quantity or discount multiplication is applied.

## 3. Regional Revenue Heatmap

![Heatmap](../outputs/figures/day_01/05_region_month_heatmap.png)

### Business interpretation

- Highest revenue region-month: East, 2017-11
- Recorded revenue: 45,633.64
- Darker colors indicate higher recorded monthly revenue.
- Calendar-year separators improve chronological comparison.

Missing region-month combinations represent zero recorded revenue.

## 4. Category and Subcategory Treemap

![Treemap](../outputs/figures/day_01/06_category_treemap.png)

### Business interpretation

- Leading category: Technology
- Category revenue: 836,154.03
- Leading category/subcategory pair:
  Technology / Phones
- Subcategory revenue: 330,007.05

Rectangle areas represent revenue contributions.
Larger rectangles indicate higher recorded revenue.

## 5. Revenue Benchmark Bullet Chart

![Bullet Chart](../outputs/figures/day_01/07_revenue_bullet.png)

| KPI | Value |
|---|---:|
| Actual revenue (2017) | 733,215.26 |
| Historical benchmark (2016) | 609,205.60 |
| Revenue difference | 124,009.66 |
| Year-over-year change | +20.36% |
| Historical benchmark achievement | 120.36% |

The historical benchmark is previous-year recorded revenue.
It is not an official company KPI target.
The comparison does not adjust for differences in date coverage.

## 6. Calculation Validation

| Validation | Status |
|---|---|
| Regional-month revenue reconciliation | PASS |
| Category-subcategory revenue reconciliation | PASS |
| Positive historical benchmark | PASS |
| Required data completeness | PASS |

Reconciled total revenue: 2,297,200.8603.

## 7. Conclusion

The visualizations demonstrate regional revenue patterns,
product revenue concentration and annual performance
relative to a historical benchmark.

Final submission approval requires notebook execution,
automated testing and visual inspection of the exported charts.

---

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

---

# Day 3 - EDA and Customer Analytics

## 1. Objectives

- Analyze numerical distributions.
- Identify statistical outliers using IQR.
- Examine numerical correlations.
- Measure monthly customer cohort retention.
- Build three revenue-based customer tiers.
- Analyze customer value and category preferences.

## 2. Dataset

- Records: 9,994
- Unique customers: 793
- Unique orders: 5,009
- Total revenue: 2,297,200.8603
- Total profit: 286,397.0217
- Revenue unit: Original dataset units

## 3. W2D3T1 - Comprehensive EDA

Numerical analysis uses sales, quantity, discount and profit.
Identifiers and postal codes are excluded.

![Distributions](../outputs/figures/day_03/11_numerical_distributions.png)

![Regional boxplots](../outputs/figures/day_03/12_regional_boxplots.png)

![Correlation](../outputs/figures/day_03/13_correlation_heatmap.png)

### Outlier methodology

IQR = Q3 - Q1

Lower bound = Q1 - 1.5 * IQR

Upper bound = Q3 + 1.5 * IQR

Observations outside these bounds are flagged,
not automatically removed.

### Three business insights

1. Sales contains 1,167 IQR-flagged observations,
   demonstrating the presence of unusually sized order lines.

2. There are 1,871 negative-profit order lines.
   These legitimate business observations warrant investigation
   rather than automatic deletion.

3. Discount-profit Pearson correlation is
   -0.2195. This describes a linear association,
   not a causal effect of discounts on profit.

All original records are retained.

## 4. W2D3T2 - Cohort Retention

Cohort month is each customer's first recorded purchase month
within the available dataset.

Cohort age is the number of calendar months since that purchase.

Retention = Distinct active customers at cohort age /
Initial distinct cohort customers * 100.

- Cohorts: 42
- Total initial cohort customers: 793
- Initial retention: 100%
- Weighted month-one retention: 9.96%

Weighted retention includes only cohorts with an observable
month-one period.

Observed periods without active customers are zero.
Unavailable future periods remain blank.

![Cohort retention](../outputs/figures/day_03/14_cohort_retention_heatmap.png)

## 5. Revenue-Based Customer Segmentation

Customer tiers use historical total customer revenue.

Thresholds:

- Low value: revenue <= 1,455.04
- Medium value: revenue > 1,455.04
  and <= 3,127.96
- High value: revenue > 3,127.96

Thresholds are calculated at the one-third and two-thirds
revenue quantiles. Displayed thresholds are rounded only
for reporting.

These tiers are separate from the original Superstore
Consumer, Corporate and Home Office segments.

Average order value equals total tier revenue divided
by the number of customer-specific distinct orders.

### Business findings

- Total segmented customers: 793
- High-value customer count: 265
- High-value revenue: 1,489,378.55
- High-value revenue share: 64.83%
- High-value average order value: 723.00
- Low-value average order value: 176.67

![Segment profiles](../outputs/figures/day_03/15_customer_segment_profiles.png)

![Regional reach](../outputs/figures/day_03/16_segment_regional_distribution.png)

![Category preferences](../outputs/figures/day_03/17_segment_category_preferences.png)

Regional distribution counts distinct customers within each region.
Customers may purchase in multiple regions, so regional customer
counts are not necessarily additive.

Category preferences measure the share of recorded tier revenue
attributed to each category.

## 6. Validation

| Check | Status |
|---|---|
| Original records preserved | PASS |
| Distinct cohort customers reconciled | PASS |
| Cohort age-zero retention | PASS |
| Future cohort periods masked | PASS |
| Three customer tiers generated | PASS |
| Customer count reconciliation | PASS |
| Segment revenue reconciliation | PASS |
| Category preference reconciliation | PASS |

## 7. Limitations

Customer first purchase means first recorded purchase, not
necessarily the customer's first-ever purchase.

The final observation month has incomplete date coverage.

IQR flags are statistical indicators, not proof of data errors.

Customer segmentation is retrospective and does not predict
future customer lifetime value.

Correlations do not establish causality.

## 8. Conclusion

The analysis identifies transaction characteristics,
historical customer retention and customer revenue concentration.

Final verification requires executed notebooks,
automated tests and inspected visualization files.

---

# Day 4 - Data Cleaning and Data Quality

## 1. Objectives

- Develop a reusable data cleaning pipeline.
- Normalize column names and data types.
- Remove exact duplicate records.
- Impute missing numerical business values.
- Generate automated data quality reports.
- Identify statistical outliers using z-scores.

## 2. W2D4T1 - Cleaning Pipeline

The existing Week 1 processed dataset is used as input.

Neither the original raw dataset nor the Week 1 processed
dataset is overwritten.

### Cleaning methodology

1. Normalize column names.
2. Validate the required schema.
3. Strip whitespace from text fields.
4. Remove exact duplicates.
5. Impute missing numerical values using medians.
6. Convert date columns.
7. Correct numerical and identifier data types.
8. Preserve five-digit postal-code formatting.
9. Validate business rules.
10. Export the cleaned dataset and cleaning audit.

Missing identifiers and dates are rejected rather than invented.

Missing quantity values use the median rounded to the nearest
integer, with half values rounded upward.

### Cleaning results

| Metric | Result |
|---|---:|
| Input rows | 9,994 |
| Output rows | 9,994 |
| Output columns | 21 |
| Missing values before | 0 |
| Missing values after | 0 |
| Duplicates removed | 0 |
| Duplicates after | 0 |
| Numerical imputations | 0 |

The production dataset was already cleaned during Week 1.
No artificial missing values or duplicate records are introduced.

Cleaning behavior is demonstrated using separate synthetic
test fixtures.

## 3. W2D4T2 - Automated Data Quality

| Metric | Result |
|---|---:|
| Quality checks | 74 |
| Passed checks | 74 |
| Failed checks | 0 |
| Overall status | PASS |

The checks cover missing values, duplicate records, schema,
data types, financial validity, shipping dates and identifiers.

## 4. Three-Standard-Deviation Outlier Analysis

Population z-score:

z = (value - mean) / population standard deviation

Observations with absolute z-score greater than 3 are flagged.

Constant columns produce no statistical outlier flags.

| Variable | Flagged observations | Percentage |
|---|---:|---:|
| sales | 127 | 1.27% |
| quantity | 113 | 1.13% |
| discount | 300 | 3.00% |
| profit | 107 | 1.07% |

Statistical outliers are advisory findings.

They are not automatically classified as data errors
and are not removed.

The distribution of sales and profit is highly skewed,
so z-score flags should be interpreted alongside the
IQR analysis performed on Day 3.

## 5. Financial Reconciliation

| Metric | Result |
|---|---:|
| Revenue | 2,297,200.8603 |
| Profit | 286,397.0217 |
| Unique orders | 5,009 |
| Unique customers | 793 |
| Negative-profit records | 1,871 |

Legitimate negative-profit transactions are preserved.

## 6. Deliverables

- clean_data.csv
- cleaning_audit.json
- dq_report.csv
- zscore_outliers.csv
- Reusable cleaning script
- Automated quality validation script
- Automated tests

## 7. Conclusion

The cleaning pipeline produces an auditable dataset and
the automated data quality process distinguishes invalid
business records from legitimate statistical anomalies.

Final submission readiness is established after automated
tests and deliverable verification.

---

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

---

# Overall Conclusion

The verified Week 2 implementation demonstrates reliable
historical business analytics, reusable Python components,
financial reconciliation and automated quality validation.

The nine confirmed analytical tasks are complete.

Final submission requires repository inspection, screenshot
evidence and Git remote verification.
