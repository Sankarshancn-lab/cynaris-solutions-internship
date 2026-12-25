"""Authenticated, sample-limited REST access to MetricLoom's verified analytics."""
import os
import sqlite3
import subprocess
import zipfile
from dataclasses import asdict

from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from metricloom_reporting.groq_service import generate
from metricloom_reporting.recommendations import recommend
from metricloom_reporting.report_service import PYTHON, export_pptx, make_payload
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .data import DATABASE, SOURCE, load_scope
from .schemas import (
    InsightsResponse,
    MetricsResponse,
    NarrativeRequest,
    RecommendationsResponse,
    ReportRequest,
    Scope,
    SummaryResponse,
)
from .security import RequestGuard, auth_dependency

PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def create_app(expected_key: str | None = None, max_requests: int = 60) -> FastAPI:
    key = expected_key if expected_key is not None else os.environ.get("METRICLOOM_API_KEY", "")
    auth = auth_dependency(key)
    app = FastAPI(title="MetricLoom BI API", version="1.0.0",
                  description="Read-only, governed sample analytics and executive reporting. "
                  "Cloud requests require separate explicit consent. No arbitrary SQL or file access.",
                  swagger_ui_parameters={"persistAuthorization": False})
    app.add_middleware(RequestGuard, max_requests=max_requests)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # No echo of arbitrary request-body contents.
        return JSONResponse({"detail": "Invalid request parameters or body."}, status_code=422)

    def prepared(scope: Scope):
        try:
            return load_scope(scope)
        except (OSError, ValueError, sqlite3.Error):
            raise HTTPException(status_code=503, detail="Approved sample data is unavailable.") from None

    def check_cloud(request: NarrativeRequest):
        if request.use_groq and not request.cloud_consent:
            raise HTTPException(status_code=400, detail="Explicit aggregate-data consent required.")

    @app.get("/health", tags=["System"])
    def health():
        ready = SOURCE.is_file() and DATABASE.is_file() and PYTHON.is_file() and bool(key)
        return JSONResponse({"status": "ok" if ready else "degraded", "sample_data_present": SOURCE.is_file() and DATABASE.is_file(),
                             "report_worker_present": PYTHON.is_file(), "authentication_configured": bool(key),
                             "deployment": "local-demo"}, status_code=200 if ready else 503)

    @app.get("/api/v1/metrics", response_model=MetricsResponse, dependencies=[Depends(auth)], tags=["Analytics"])
    def metrics(scope: Scope = Scope.superstore):
        context, _, _ = prepared(scope)
        return {"scope": context.scope, "metrics": [asdict(e) for e in context.evidence]}

    @app.get("/api/v1/insights", response_model=InsightsResponse, dependencies=[Depends(auth)], tags=["Analytics"])
    def insights(scope: Scope = Scope.superstore):
        context, _, _ = prepared(scope)
        return {"scope": context.scope, "evidence": [asdict(e) for e in context.evidence],
                "limitations": list(context.limitations), "cloud_allowed": context.cloud_allowed}

    @app.post("/api/v1/executive-summary", response_model=SummaryResponse, dependencies=[Depends(auth)], tags=["Reports"])
    def executive_summary(request: NarrativeRequest):
        check_cloud(request)
        context, _, _ = prepared(request.scope)
        report = generate(context, request_cloud=request.use_groq, consent=request.cloud_consent)
        return {"scope": context.scope, **asdict(report)}

    @app.post("/api/v1/recommendations", response_model=RecommendationsResponse, dependencies=[Depends(auth)], tags=["Reports"])
    def recommendations(request: NarrativeRequest):
        check_cloud(request)
        context, _, _ = prepared(request.scope)
        report = recommend(context, request_cloud=request.use_groq, consent=request.cloud_consent)
        return asdict(report)

    @app.post("/api/v1/reports/pptx", response_class=Response, dependencies=[Depends(auth)], tags=["Reports"],
              responses={200: {"content": {PPTX_MIME: {"schema": {"type": "string", "format": "binary"}}}}})
    def pptx(request: ReportRequest):
        context, frame, counts = prepared(request.scope)
        try:
            result = export_pptx(make_payload(context, frame, counts))
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired, zipfile.BadZipFile):
            raise HTTPException(status_code=503, detail="Report worker is unavailable.") from None
        return Response(result, media_type=PPTX_MIME,
                        headers={"Content-Disposition": 'attachment; filename="metricloom_executive_report.pptx"',
                                 "Cache-Control": "no-store"})

    return app


app = create_app()
