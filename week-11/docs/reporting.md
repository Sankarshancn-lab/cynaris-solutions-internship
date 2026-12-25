# Historical retail review

Run these commands in Windows CMD from week-11 after setup.

```cmd
set "PYTHONPATH=%CD%\src"
.venv\Scripts\python.exe -m pytest -q tests
.venv\Scripts\python.exe -m executive_reporting.pipeline
```

The pipeline regenerates .runtime/reports. Save custom edits elsewhere before running it directly.
Open index.html alongside executive.pptx, evidence.csv and story.json.
The HTML uses offline Plotly. PowerPoint embeds editable Excel chart workbooks.
Review the source, labels, negative bars and visibility of recommendations before sharing.

## Method

The narrative moves from the executive question to historical performance, comparisons,
possible explanations, actions and monitoring. Priority 1 means review first. Priority 2
means follow up during planning. Priorities are recommendations, not model predictions.

Each row represents an order line. Revenue and profit are sums in USD. Margin is summed
profit divided by summed sales. Average order value uses distinct orders. Gross loss is
the sum of absolute negative line profits. Product losses use net profit per product ID.
Distinct counts are recalculated within each group and should not be added across groups.
The CSV stores fractions for rates. Display values are rounded after aggregation.

I01 compares the last two calendar years by revenue change divided by prior revenue.
I02 and I03 subtract the lowest margin from the highest within region and category.
I04 compares sales-weighted margins across zero, (0, 20%] and above 20% discounts.
I05 divides the largest segment gross loss by all gross losses.
Every insight includes its group totals. Filters and causal interventions need separate validation.
