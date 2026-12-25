<!-- MetricLoom M6 generated documentation -->
# Week 8 internship report — MetricLoom BI

**Intern:** Sankarshan C N | **Organization:** Cynaris Solutions Pvt Ltd

## Objective and work completed
1. Integrated Groq for evidence-constrained executive summaries.
2. Generated nine evidence-linked business recommendations using approved aggregate metrics.
3. Built editable PowerPoint reporting for Superstore and NSE snapshot data.
4. Documented and validated authenticated local FastAPI endpoints.
5. Demonstrated an integrated platform with safe local fallback and upload privacy.
6. Performed final lint, dependency, regression and source-integrity checks.

## Actual demonstration
Superstore: 9,994 rows; revenue $2,297,200.86; net profit $286,397.02;
margin 12.47%. Reports: 13 slides / 3 charts for Superstore, 7 slides / 1 chart
for NSE. Live M5 validated Groq in 6.72 seconds. Regression: 27 app + 7 API + 73 prior-week tests.

## What I learned this week
I learned how to integrate an LLM with a BI workflow without allowing it to invent
business figures. I implemented evidence-linked summaries and recommendations, editable
PowerPoint reports, authenticated API endpoints, consent-gated cloud processing, and
regression validation while preserving the prior application.

## Challenges faced
Groq initially returned HTTP 403 using the earlier transport. I isolated the issue
by comparing an authenticated Requests call, updated the transport and validated it
with the live provider. I also isolated PowerPoint/API dependencies and checked
fallback, report generation and original dataset integrity.

## Limitations
Local deployment is validated; public hosting is not demonstrated. No commercial
production readiness, causal findings or financial forecasts are claimed.
