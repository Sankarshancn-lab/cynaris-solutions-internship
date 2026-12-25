<!-- MetricLoom M6 generated documentation -->
# MetricLoom BI — Week 8

**P74 | Cynaris Solutions | Sankarshan C N | M.Tech Data Science**

## Overview
A business intelligence workspace extending the preserved Week 7 Streamlit and Vanna AI system.
Business users can query datasets, explore charts, inspect data quality, generate executive
summaries and recommendations, and export editable presentation reports. The objective is
to reduce manual reporting effort while keeping business figures traceable to verified data.

## Architecture

```mermaid
flowchart TD
    S[Approved sample CSV / read-only SQLite] --> W[Week 7 analytics and SQL services]
    W --> UI[Streamlit workspace]
    S --> E[Week 8 local evidence calculation]
    E --> G[Optional consent-gated Groq evidence selection]
    G --> R[Validated summary and recommendations]
    E --> R
    R --> P[Isolated PowerPoint worker]
    E --> A[Authenticated loopback API]
    R --> A
    P --> UI
    R --> UI
```

The existing local Ollama/Vanna workflow is retained for natural-language queries.
SQL/data analytics calculate figures; Groq selects evidence and ranks approved actions.
Cloud failure uses a clearly labeled deterministic fallback. Uploaded private CSVs are local-only.

## Structure
- `app/`: integrated Streamlit entry point
- `src/metricloom_reporting/`: evidence, Groq transport, recommendations, reports and UI
- `api/`: authenticated FastAPI service
- `scripts/`: runtime workers, launchers and validation utilities
- `tests/`, `api_tests/`: application and API tests
- `requirements-locks/`: independent PowerPoint/API environment locks
- `docs/`, `deployment/`: requirements, validation, API and runbooks
- `reports/demo/`: local reviewed demo evidence (excluded from Git)
- `archive/milestone_installers/`: local installation history (excluded from Git)

## Setup and launch (Windows CMD)
Use Python 3.11 and the existing validated Week 7 environment and data. For clean reconstruction
of the two additional environments only, use the existing lock files:

```cmd
py -3.11 -m venv .venv-pptx
.venv-pptx\Scripts\python.exe -m pip install -r requirements-locks\pptx.txt
py -3.11 -m venv .venv-api
.venv-api\Scripts\python.exe -m pip install -r requirements-locks\api.txt
```

Do not upgrade Week 7 packages. See Week 7 runbooks for its app, EDA and Vanna setup.
Start Ollama separately when using the existing local model features.

```cmd
..\week-07\.venv\Scripts\python.exe -m streamlit run app/app.py --server.address 127.0.0.1 --server.port 8508
```

Open http://127.0.0.1:8508. Navigate to Executive Reports, select scope,
choose a local summary or use Groq with explicit sample-aggregate consent,
generate recommendations and export the presentation.

In a separate CMD:

```cmd
.venv-api\Scripts\python.exe scripts\start_api.py
```

Open http://127.0.0.1:8510/docs. Keep the API session token private.
See [API documentation](docs/api.md) and [local deployment](deployment/local_runbook.md).
Use a private session environment variable GROQ_API_KEY or the app/launcher credential
input where supported. Never save credentials in source, screenshots or commits.

## Validation and requirements
See [tracker](docs/requirements_tracker.md), [validation](docs/validation_summary.md),
[weekly report](docs/weekly_report.md) and [demo checklist](docs/demo_checklist.md).

## Limitations and improvements
A local internship-grade prototype, not a public SaaS or production system.
Recommendations are descriptive hypotheses, not proof of causation or forecast outcomes.
NSE is a supplied snapshot, not market-return data. Public hosting would require further
authentication, TLS, monitoring, audit, key management, access controls and deployment review.
Business impact is potential reporting time savings and evidence consistency; no measured
ROI or guaranteed improvement is claimed. Future work includes user-tested workflow,
role-based access, controlled deployment and benchmarked report accuracy.
