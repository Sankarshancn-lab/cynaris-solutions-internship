# Executive Intelligence Studio

Historical Superstore data covers 2014–2017. Both original files stay read-only.
The reporting package will validate order lines and calculate KPIs before rendering
the narrative, Plotly charts and PowerPoint slides. Compare totals with PostgreSQL
views at identical filter settings before accepting either BI dashboard.

Keep order lines at their original grain. Count distinct orders after filtering.
Calculate margin from total profit divided by total sales. Zero sales yields an
undefined margin. Round only for presentation.

Use separate read-only reporting roles for Superset and Metabase. Keep application
metadata separate from reporting data. Bind local endpoints to loopback.
Service deployment depends on the machine inventory and live connector tests.
Store generated evidence under .runtime and review it before sharing.
