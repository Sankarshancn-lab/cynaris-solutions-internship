# MetricLoom BI API v1

Private loopback service: http://127.0.0.1:8510
Interactive Swagger: http://127.0.0.1:8510/docs
OpenAPI: http://127.0.0.1:8510/openapi.json

All /api/v1 routes require the X-MetricLoom-Key header. Generate a session token
with scripts/start_api.py (never include it in screenshots or Git). Health and
documentation are available on loopback without a token.

| Method | Route | Inputs |
|---|---|---|
| GET | /health | readiness of sample paths, worker and token |
| GET | /api/v1/metrics | scope query: superstore or nse500 |
| GET | /api/v1/insights | scope query |
| POST | /api/v1/executive-summary | scope, use_groq, cloud_consent |
| POST | /api/v1/recommendations | scope, use_groq, cloud_consent |
| POST | /api/v1/reports/pptx | scope; deterministic local report |

POST JSON example: {"scope":"superstore","use_groq":false,"cloud_consent":false}.
Groq requires both explicit true flags and a server-side Groq credential.
Failure falls back to a labeled deterministic report. PPTX creation never
initiates a new cloud request. Uploaded data and arbitrary SQL are not accepted.

401 = missing/invalid token; 400 = consent or malformed length; 413 = request
body exceeds 16 KiB; 422 = invalid inputs; 429 = local request rate exceeded;
503 = missing approved data/worker/authentication. Request validation errors
do not echo arbitrary contents.

The API uses a global single-process 60/minute limit and Uvicorn loopback
binding; it is not a multi-tenant production security design. Swagger UI
normally loads UI assets from a CDN; self-host and restrict those assets before
public deployment. API access logging is disabled for the local launcher.
