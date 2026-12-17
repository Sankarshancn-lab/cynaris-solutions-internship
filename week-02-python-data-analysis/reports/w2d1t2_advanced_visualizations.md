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
