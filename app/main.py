from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.case_analysis import analyze_case, extract_upload_text
from app.config import ROOT, settings
from app.evaluation import run_evaluation
from app.models import (
    AssetAlert,
    AssetCreate,
    AssetResponse,
    AssetUpdate,
    CaseAnalysisResponse,
    CopyrightRiskRequest,
    CopyrightRiskResponse,
    EvaluationResult,
    FeedbackCreate,
    FeedbackResponse,
    IngestResponse,
    IngestTextRequest,
    MonitorRunResponse,
    QueryRequest,
    QueryResponse,
)
from app.pipeline import IPCompassPipeline
from app.seed import load_seed_documents
from app.services import assess_copyright, run_asset_monitor


app = FastAPI(
    title="IPCompass",
    version="1.0.0",
    description="可核验、带来源的知识产权检索、版权风控与企业资产管理系统",
)
pipeline = IPCompassPipeline(settings)


@app.on_event("startup")
def startup() -> None:
    load_seed_documents(pipeline.store, ROOT / "data" / "seed.json")


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "documents": pipeline.store.count_documents(),
        "llm_mode": "openai-compatible" if settings.llm_enabled else "evidence-template",
        "pkulaw": "connected" if settings.pkulaw_enabled else "disabled",
        "threshold": settings.score_threshold,
    }


@app.post("/api/query", response_model=QueryResponse)
def query(request: QueryRequest) -> QueryResponse:
    return pipeline.query(request)


@app.get("/api/documents")
def documents() -> list[dict]:
    return pipeline.store.list_documents()


@app.post("/api/ingest/text", response_model=IngestResponse)
def ingest_text(request: IngestTextRequest) -> IngestResponse:
    metadata = request.model_dump(exclude={"title", "content"})
    document_id, chunks = pipeline.store.add_document(request.title, request.content, metadata)
    return IngestResponse(document_id=document_id, chunks=chunks, title=request.title)


@app.post("/api/ingest/file", response_model=IngestResponse)
async def ingest_file(file: UploadFile = File(...)) -> IngestResponse:
    name = file.filename or "uploaded-document"
    payload = await file.read()
    content = extract_upload_text(name, payload)
    metadata = {
        "source_url": "",
        "source_type": "user_upload",
        "legal_domain": "general",
        "effective_level": "reference",
        "applicable_module": "all",
        "locator": name,
    }
    document_id, chunks = pipeline.store.add_document(name, content, metadata)
    return IngestResponse(document_id=document_id, chunks=chunks, title=name)


@app.post("/api/cases/analyze", response_model=CaseAnalysisResponse)
async def analyze_case_file(file: UploadFile = File(...)) -> CaseAnalysisResponse:
    name = file.filename or "case-document"
    content = extract_upload_text(name, await file.read())
    return analyze_case(name, content)


@app.post("/api/copyright/assess", response_model=CopyrightRiskResponse)
def copyright_assess(request: CopyrightRiskRequest) -> CopyrightRiskResponse:
    return assess_copyright(request, pipeline)


@app.post("/api/assets", response_model=AssetResponse, status_code=201)
def create_asset(request: AssetCreate) -> dict:
    return pipeline.store.create_asset(request.model_dump())


@app.get("/api/assets", response_model=list[AssetResponse])
def list_assets() -> list[dict]:
    return pipeline.store.list_assets()


@app.get("/api/assets/{asset_id}", response_model=AssetResponse)
def get_asset(asset_id: str) -> dict:
    item = pipeline.store.get_asset(asset_id)
    if not item:
        raise HTTPException(404, "资产不存在")
    return item


@app.patch("/api/assets/{asset_id}", response_model=AssetResponse)
def update_asset(asset_id: str, request: AssetUpdate) -> dict:
    item = pipeline.store.update_asset(asset_id, request.model_dump(exclude_unset=True))
    if not item:
        raise HTTPException(404, "资产不存在")
    return item


@app.delete("/api/assets/{asset_id}", status_code=204)
def delete_asset(asset_id: str) -> None:
    if not pipeline.store.delete_asset(asset_id):
        raise HTTPException(404, "资产不存在")


@app.post("/api/assets/monitor/run", response_model=MonitorRunResponse)
def monitor_assets() -> MonitorRunResponse:
    return run_asset_monitor(pipeline)


@app.get("/api/alerts", response_model=list[AssetAlert])
def alerts(asset_id: str | None = None) -> list[dict]:
    return pipeline.store.list_alerts(asset_id)


@app.post("/api/alerts/{alert_id}/acknowledge", response_model=AssetAlert)
def acknowledge_alert(alert_id: str) -> dict:
    alert = pipeline.store.acknowledge_alert(alert_id)
    if not alert:
        raise HTTPException(404, "提醒不存在")
    return alert


@app.post("/api/feedback", response_model=FeedbackResponse, status_code=201)
def add_feedback(request: FeedbackCreate) -> dict:
    return pipeline.store.add_feedback(request.model_dump())


@app.get("/api/feedback/summary")
def feedback_summary() -> dict:
    return pipeline.store.feedback_summary()


@app.post("/api/evaluation/run", response_model=EvaluationResult)
def evaluate() -> EvaluationResult:
    dataset = ROOT / "data" / "evaluation_60.json"
    if not dataset.exists():
        raise HTTPException(500, "评测集不存在")
    return run_evaluation(pipeline, dataset)


@app.post("/api/reseed")
def reseed() -> dict:
    count = load_seed_documents(pipeline.store, ROOT / "data" / "seed.json", reset=True)
    return {"documents": count, "status": "reset"}


STATIC = ROOT / "static"
app.mount("/assets", StaticFiles(directory=STATIC), name="assets")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
