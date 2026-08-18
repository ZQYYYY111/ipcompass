from __future__ import annotations

import time
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any

from app.config import Settings
from app.external import PKULawAdapter
from app.generation import EvidenceGenerator
from app.models import Citation, QueryRequest, QueryResponse
from app.routing import ROUTE_LABELS, route_query
from app.store import LegalStore, SearchHit
from app.verification import verify_answer


class IPCompassPipeline:
    def __init__(self, settings: Settings, store: LegalStore | None = None):
        self.settings = settings
        self.store = store or LegalStore(settings.db_path)
        self.external = PKULawAdapter(settings)
        self.generator = EvidenceGenerator(settings)

    def query(self, request: QueryRequest) -> QueryResponse:
        started = time.perf_counter()
        routed_at = time.perf_counter()
        selected, route_scores = route_query(request.query, request.user_role)
        route = request.route or selected
        retrieval_started = time.perf_counter()
        candidates = self.store.search(request.query, route, self.settings.recall_limit)

        external_hits: list[SearchHit] = []
        for item in self.external.search(request.query):
            external_hits.append(
                SearchHit(
                    chunk_id=uuid.uuid4().hex,
                    document_id="external",
                    title=item.title,
                    content=item.content,
                    metadata={
                        "source_url": item.source_url,
                        "locator": item.locator,
                        "source_type": item.source_type,
                        "effective_level": "law",
                    },
                    vector_score=1.0,
                    lexical_score=1.0,
                    score=0.95,
                )
            )
        candidates = sorted(candidates + external_hits, key=lambda hit: hit.score, reverse=True)
        admitted = [hit for hit in candidates if hit.score >= self.settings.score_threshold][
            : self.settings.rerank_limit
        ]
        retrieved_at = time.perf_counter()

        answer, generation_mode = self.generator.generate(request.query, route, admitted)
        verification = verify_answer(answer, len(admitted))
        if admitted and not verification.passed and generation_mode == "llm":
            answer = self.generator._deterministic_answer(request.query, route, admitted)
            generation_mode = "evidence-template-after-verification"
            verification = verify_answer(answer, len(admitted))
        generated_at = time.perf_counter()
        citations = [
            Citation(
                index=index,
                title=hit.title,
                locator=hit.metadata.get("locator", ""),
                source_url=hit.metadata.get("source_url", ""),
                excerpt=hit.content[:360].strip(),
                score=round(hit.score, 4),
                source_type=hit.metadata.get("source_type", "private_kb"),
                verified=True,
            )
            for index, hit in enumerate(admitted, 1)
        ]
        top_score = admitted[0].score if admitted else 0.0
        confidence = "high" if len(admitted) >= 3 and top_score >= 0.68 else "medium" if admitted else "low"
        uncertainty = None
        if not admitted:
            uncertainty = "没有证据达到检索门槛，请补充材料或接入权威法律数据库。"
        elif confidence != "high":
            uncertainty = "检索证据有限；请核验法条时效与完整原文，并对关键结论进行人工复核。"

        return QueryResponse(
            request_id=uuid.uuid4().hex,
            route=route,
            route_label=ROUTE_LABELS[route],
            answer=answer,
            citations=citations,
            confidence=confidence,
            uncertainty_notice=uncertainty,
            timings_ms={
                "routing": round((retrieval_started - routed_at) * 1000, 2),
                "retrieval_rerank": round((retrieved_at - retrieval_started) * 1000, 2),
                "generation_verification": round((generated_at - retrieved_at) * 1000, 2),
                "total": round((generated_at - started) * 1000, 2),
            },
            debug={
                "route_scores": route_scores,
                "candidate_count": len(candidates),
                "admitted_count": len(admitted),
                "threshold": self.settings.score_threshold,
                "generation_mode": generation_mode,
                "pkulaw_enabled": self.external.enabled,
                "verification": verification.model_dump(),
            },
        )


def build_test_pipeline(tmp_path: Path, **overrides: Any) -> IPCompassPipeline:
    base = Settings(data_dir=tmp_path)
    configured = replace(base, **overrides)
    return IPCompassPipeline(configured)
