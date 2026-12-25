"""Strict request and response contracts for the approved sample scopes."""
from enum import Enum

from pydantic import BaseModel, ConfigDict, StrictBool


class Scope(str, Enum):
    superstore = "superstore"
    nse500 = "nse500"


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Scope = Scope.superstore


class NarrativeRequest(ReportRequest):
    use_groq: StrictBool = False
    cloud_consent: StrictBool = False


class Metric(BaseModel):
    id: str
    label: str
    value: int | float
    unit: str


class Insight(Metric):
    finding: str
    implication: str
    risk: bool


class MetricsResponse(BaseModel):
    scope: str
    metrics: list[Metric]


class InsightsResponse(BaseModel):
    scope: str
    evidence: list[Insight]
    limitations: list[str]
    cloud_allowed: bool


class SummaryResponse(BaseModel):
    scope: str
    source: str
    model: str
    text: str
    status: str


class Action(BaseModel):
    id: str
    evidence_id: str
    title: str
    finding: str
    supporting_metric: str
    implication: str
    action: str
    priority: str
    monitor: str
    limitation: str


class RecommendationsResponse(BaseModel):
    scope: str
    source: str
    model: str
    status: str
    actions: list[Action]
