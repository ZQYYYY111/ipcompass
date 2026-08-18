from __future__ import annotations

import json
from pathlib import Path

from app.models import EvaluationResult, QueryRequest
from app.pipeline import IPCompassPipeline


def run_evaluation(pipeline: IPCompassPipeline, dataset_path: Path) -> EvaluationResult:
    tasks = json.loads(dataset_path.read_text(encoding="utf-8"))
    route_ok = citation_ok = evidence_ok = unsupported = 0
    by_route: dict[str, int] = {}
    failures = []
    for task in tasks:
        expected_route = task["route"]
        by_route[expected_route] = by_route.get(expected_route, 0) + 1
        response = pipeline.query(QueryRequest(query=task["query"], user_role=task.get("user_role", "general")))
        route_match = response.route == expected_route
        verification = response.debug.get("verification", {})
        citation_valid = not verification.get("invalid_indices") and (
            bool(response.citations) == bool(verification.get("cited_indices"))
        )
        haystack = " ".join(f"{item.title} {item.excerpt}" for item in response.citations)
        keywords = task.get("expected_evidence_keywords", [])
        hit = not keywords or any(keyword in haystack for keyword in keywords)
        is_unsupported = bool(response.citations) and verification.get("citation_coverage", 0) < 0.8
        route_ok += int(route_match)
        citation_ok += int(citation_valid)
        evidence_ok += int(hit)
        unsupported += int(is_unsupported)
        if not (route_match and citation_valid and hit) and len(failures) < 20:
            failures.append({
                "id": task["id"],
                "expected_route": expected_route,
                "actual_route": response.route,
                "citation_valid": citation_valid,
                "evidence_hit": hit,
            })
    total = len(tasks)
    divisor = total or 1
    return EvaluationResult(
        total=total,
        by_route=by_route,
        route_accuracy=round(route_ok / divisor, 4),
        citation_validity=round(citation_ok / divisor, 4),
        evidence_hit_rate=round(evidence_ok / divisor, 4),
        unsupported_conclusion_rate=round(unsupported / divisor, 4),
        failures=failures,
    )
