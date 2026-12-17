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
