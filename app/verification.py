from __future__ import annotations

import re

from app.models import VerificationReport


CLAIM_MARKERS = ("应当", "不得", "可以", "属于", "构成", "侵权", "责任", "期限", "有效", "无效", "风险")


def verify_answer(answer: str, citation_count: int) -> VerificationReport:
    """Apply a conservative, deterministic citation gate to generated text."""
    cited = [int(value) for value in re.findall(r"\[(\d+)]", answer)]
    invalid = sorted({value for value in cited if value < 1 or value > citation_count})
    claims = []
    for segment in answer.splitlines():
        text = segment.strip(" -*#\t")
        if "不构成法律意见" in text:
            continue
        if re.match(r"^\d+[.、]", text):
            continue
        if len(text) >= 8 and any(marker in text for marker in CLAIM_MARKERS):
            claims.append(text)
    supported = sum(bool(re.search(r"\[\d+]", claim)) for claim in claims)
    coverage = supported / len(claims) if claims else (1.0 if not answer.strip() else 0.0)
    return VerificationReport(
        cited_indices=sorted(set(cited)),
        invalid_indices=invalid,
        substantive_claims=len(claims),
        supported_claims=supported,
        citation_coverage=round(coverage, 4),
        passed=not invalid and bool(cited) and coverage >= 0.8,
    )
