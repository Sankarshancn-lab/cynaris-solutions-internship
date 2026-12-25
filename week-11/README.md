# MetricLoom BI | Executive Intelligence Studio

Week 11 of Project P74 examines where management should protect retail profit margins.
The Superstore sample covers 3 January 2014 through 30 December 2017. All figures are historical.

## Management findings

| Finding | Evidence | Proposed decision |
|---|---|---|
| Sales growth | Revenue grew 20.4% in 2017 | Compare order count and average basket by quarter |
| Regional margins | West 14.94%, Central 7.92% | Examine mix and discount bands by region |
| Category margins | Technology 17.40%, Furniture 2.49% | Investigate Furniture subcategories |
| Discounts | Margin was −37.32% above 20% discount | Pilot an approval rule on comparable products |
| Loss exposure | Consumer accounted for 54.41% of gross loss | Compare product losses relative to segment sales |

The historical data does not establish the effect of changing prices. Use a controlled pilot before forecasting impact.

## Data flow

```mermaid
flowchart TD
    A[Protected historical CSV] --> B[Validated order lines]
    B --> C[Python KPI engine]
    B --> D[PostgreSQL reporting view]
    C --> E[Plotly and PowerPoint]
    D --> F[Superset]
    D --> G[Metabase]
    E --> H[Evidence checks]
    F --> H
    G --> H
```

## Reproduction

Use Windows CMD in week-11. Python 3.11.9 and Docker Desktop with Linux containers are required.
The external installers live in %USERPROFILE%\week11-installers. The existing deployment
must retain its original .runtime/bi/studio.env and PostgreSQL volume. Never share the env files.
For initial setup the repository root uses the Week 7 interpreter with the M0 installer.
The Week 11 interpreter runs M1/M2, M3 review and the final installer. Preserve installers and
status JSON outside Git. A fresh checkout needs the original protected files and the installer bundle.

```cmd
set "PYTHONPATH=%CD%\src"
.venv\Scripts\python.exe -m pytest -q tests
.venv\Scripts\python.exe "%USERPROFILE%\week11-installers\week11_finish.py"
```

The closeout script verifies existing reports, writes the stakeholder memo under
.runtime/closeout, compares saved questions with Python totals and runs regression checks.
See the generated week11_status.json in the installer folder for actual results and any blockers.
Use docs/reporting.md for analytical definitions, docs/superset.md for the first dashboard
and docs/handbook.md for Metabase and presentation evidence.

## Repository guide

| Folder | Purpose |
|---|---|
| src/executive_reporting | Data validation, metrics, narrative and export |
| integrations | Superset and Metabase provisioning and checks |
| sql | Reporting view definition |
| infrastructure | Local container definitions |
| scripts | Cross-platform reconciliation |
| tests | Automated checks |
| requirements-locks | Direct pins and Windows dependency lock |
| .runtime | Private credentials, generated reports and backups outside version control |

The analytic view substitutes local keys for order and customer identifiers. It excludes customer
names. The SQL reader cannot select the underlying table. Both BI tools are local demonstration
services. Keep credentials, raw exports and service metadata private. Before a wider rollout,
separate viewer and administrator accounts and test access with realistic stakeholder roles.
