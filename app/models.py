from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


Route = Literal["smart_search", "copyright_guardian", "ip_steward"]


class QueryRequest(BaseModel):
    query: str = Field(min_length=2, max_length=4000)
    user_role: Literal["lawyer", "creator", "enterprise", "general"] = "general"
    route: Route | None = None


class Citation(BaseModel):
    index: int
    title: str
    locator: str = ""
    source_url: str = ""
    excerpt: str
    score: float
    source_type: str
    verified: bool = True


class QueryResponse(BaseModel):
    request_id: str
    route: Route
    route_label: str
    answer: str
    citations: list[Citation]
    confidence: Literal["high", "medium", "low"]
    uncertainty_notice: str | None = None
    timings_ms: dict[str, float]
    debug: dict[str, Any] = Field(default_factory=dict)


class VerificationReport(BaseModel):
    cited_indices: list[int] = Field(default_factory=list)
    invalid_indices: list[int] = Field(default_factory=list)
    substantive_claims: int = 0
    supported_claims: int = 0
    citation_coverage: float = 0.0
    passed: bool = False


class CaseFacts(BaseModel):
    case_number: str | None = None
    court: str | None = None
    trial_level: str | None = None
    judgment_date: str | None = None
    cause_of_action: str | None = None
    plaintiffs: list[str] = Field(default_factory=list)
    defendants: list[str] = Field(default_factory=list)
    claims: list[str] = Field(default_factory=list)
    disputed_issues: list[str] = Field(default_factory=list)
    ruling: list[str] = Field(default_factory=list)
    cited_provisions: list[str] = Field(default_factory=list)


class CaseAnalysisResponse(BaseModel):
    request_id: str
    filename: str
    extraction_mode: Literal["rules", "llm+rules"]
    facts: CaseFacts
    risk_notes: list[str]
    missing_information: list[str]
    source_excerpt: str


class CopyrightRiskRequest(BaseModel):
    work_type: Literal["article", "image", "video", "music", "software", "other"]
    intended_use: str = Field(min_length=2, max_length=2000)
    source: str = Field(default="", max_length=1000)
    authorization_status: Literal["authorized", "unclear", "unauthorized", "public_domain_claimed"] = "unclear"
    commercial_use: bool = False
    modifications: str = Field(default="", max_length=1000)
    publication_scope: str = Field(default="", max_length=1000)


class CopyrightRiskResponse(BaseModel):
    request_id: str
    risk_level: Literal["low", "medium", "high"]
    score: int = Field(ge=0, le=100)
    factors: list[str]
    recommendations: list[str]
    legal_analysis: QueryResponse


AssetType = Literal["trademark", "patent", "copyright", "domain", "trade_secret", "other"]
AssetStatus = Literal["active", "pending", "expired", "disputed", "unknown"]


class AssetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    asset_type: AssetType
    registration_number: str = Field(default="", max_length=200)
    owner: str = Field(default="", max_length=300)
    jurisdiction: str = Field(default="CN", max_length=100)
    status: AssetStatus = "unknown"
    expiration_date: date | None = None
    next_fee_date: date | None = None
    responsible_person: str = Field(default="", max_length=200)
    notes: str = Field(default="", max_length=2000)


class AssetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=300)
    status: AssetStatus | None = None
    expiration_date: date | None = None
    next_fee_date: date | None = None
    responsible_person: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)


class AssetResponse(AssetCreate):
    id: str
    created_at: datetime
    updated_at: datetime


class AssetAlert(BaseModel):
    id: str
    asset_id: str
    level: Literal["info", "warning", "critical"]
    kind: str
    message: str
    due_date: date | None = None
    created_at: datetime
    acknowledged: bool = False


class MonitorRunResponse(BaseModel):
    checked_assets: int
    generated_alerts: int
    alerts: list[AssetAlert]


class FeedbackCreate(BaseModel):
    request_id: str = Field(min_length=1, max_length=100)
    rating: int = Field(ge=1, le=5)
    correct: bool | None = None
    comment: str = Field(default="", max_length=3000)
    reviewer: str = Field(default="", max_length=200)


class FeedbackResponse(FeedbackCreate):
    id: str
    created_at: datetime


class EvaluationResult(BaseModel):
    total: int
    by_route: dict[str, int]
    route_accuracy: float
    citation_validity: float
    evidence_hit_rate: float
    unsupported_conclusion_rate: float
    failures: list[dict[str, Any]] = Field(default_factory=list)


class IngestTextRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=20)
    source_url: str = ""
    source_type: str = "user_upload"
    legal_domain: str = "general"
    effective_level: str = "reference"
    applicable_module: str = "all"
    locator: str = ""


class IngestResponse(BaseModel):
    document_id: str
    chunks: int
    title: str
