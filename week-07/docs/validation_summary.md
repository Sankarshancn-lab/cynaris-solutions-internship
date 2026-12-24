# Recorded Week 7 validation

Final technical QA on the existing local setup, followed by branding regression.
These are recorded finite benchmark results; not a production security audit.

| Check | Result |
|---|---|
| Dependency checks | Validated |
| Full tests | Validated |
| Independent security checks | Validated |
| CSV live | Validated |
| EDA live | Validated |
| Chart live | Validated |
| SQL live | Validated |
| Post-brand test suite | Validated |

- Automated tests recorded: 73.
- CSV benchmark: 6 questions, both EDA engines, 8 chart types and 9 SQL questions;
  all were validated in final QA.
- Dataset: 9994 rows, 21 columns.
- Revenue: 2297200.8603; profit: 286397.0217.
- Distinct orders: 5009; companies: 500.
- CSV median response: 0.51 seconds.
- SQL median response: 0.62 seconds.
- EDA median response: 6.595 seconds.

The new product title MetricLoom BI and dataset workspace were visually reviewed
from a user-supplied screenshot. Earlier screenshots document pre-rebrand
features; the exact NSE Automobile label retest returned 40 rows. Screenshots
and raw logs remain local/private, and screenshots of every page after
rebranding have not been independently reviewed.

Git commit, GitHub push and internship portal submission remain pending.
