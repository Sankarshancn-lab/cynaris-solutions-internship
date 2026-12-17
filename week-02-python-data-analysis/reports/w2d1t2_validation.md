# W2D1T2 verification checklist

Status: Implemented but unverified on the real dataset.

| Requirement | Evidence | Verification |
|---|---|---|
| Region × month heatmap | 05_region_month_heatmap.png | Revenue reconciliation and visual inspection |
| Category × subcategory treemap | 06_category_treemap.png | Revenue reconciliation and visual inspection |
| KPI bullet chart | 07_revenue_bullet.png | Prior-year historical benchmark, check labels |
| Executed notebook | 02_advanced_visualizations.ipynb | Notebook execution without errors |
| Report with embedded charts | w2d1t2_advanced_visualizations.md | Inspect links and findings |

Synthetic tests: 3 passed in authoring environment. Real dataset, Plotly PNG export and local Ruff checks pending. No official target supplied.
