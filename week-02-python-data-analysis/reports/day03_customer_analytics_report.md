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
