# Week 11 | Data storytelling and reporting

## What I learned

I learned to turn historical sales data into five management decisions. I calculated
profit margin from total profit and revenue, compared sales across years, and separated
gross losses on individual lines from products with negative total profit. I connected
each finding to an owner, a proposed action and a measure of success.

I used Plotly for interactive exploration and python-pptx for editable charts. I published
a Superset dashboard backed by PostgreSQL and checked its headline KPIs against the
executive report. The Metabase workflow uses the same reporting view to support
query-builder exploration and SQL comparisons. Its deployment results are recorded
separately in the local validation summary.

## Challenges faced

I resolved import-sorting differences between staging and the project folders. I also
found that a presentation renderer displayed a negative margin above zero even though
the underlying value was correct. I corrected the chart settings and checked the
rendered output. A connection interruption during Superset restart highlighted the need
to verify saved charts and filters after the service becomes available again.

## Evidence and scope

The source covers 2014–2017. A pricing pilot is a proposed next step. The discount
comparison cannot establish causality. See the generated stakeholder report, validation
summary and reviewed dashboard screenshots for the evidence behind the findings.
