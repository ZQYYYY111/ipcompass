from __future__ import annotations

from app.config import ROOT
from app.models import QueryRequest
from app.pipeline import build_test_pipeline
from app.seed import load_seed_documents


def seeded_pipeline(tmp_path):
    pipeline = build_test_pipeline(tmp_path)
    load_seed_documents(pipeline.store, ROOT / "data" / "seed.json")
    return pipeline


def test_creator_question_routes_and_cites(tmp_path):
    pipeline = seeded_pipeline(tmp_path)
    result = pipeline.query(QueryRequest(query="别人未经许可转载我的摄影图片，我应该怎么维权？", user_role="creator"))
    assert result.route == "copyright_guardian"
    assert result.citations
    assert "[1]" in result.answer
    assert not any("商标法" in citation.title for citation in result.citations)
    assert not any("企业知识产权" in citation.title for citation in result.citations)
    assert all(citation.source_url.startswith("https://") or not citation.source_url for citation in result.citations)


def test_enterprise_question_uses_steward(tmp_path):
    pipeline = seeded_pipeline(tmp_path)
    result = pipeline.query(QueryRequest(query="公司的注册商标快到期了，续展需要注意什么？", user_role="enterprise"))
    assert result.route == "ip_steward"
    assert any("商标法" in citation.title for citation in result.citations)


def test_force_route_and_high_threshold_returns_uncertainty(tmp_path):
    pipeline = build_test_pipeline(tmp_path, score_threshold=0.99)
    load_seed_documents(pipeline.store, ROOT / "data" / "seed.json")
    result = pipeline.query(QueryRequest(query="一个与知识产权完全无关的问题", route="smart_search"))
    assert result.route == "smart_search"
    assert result.confidence == "low"
    assert result.citations == []
    assert "材料不足" in result.answer


def test_ingested_document_is_retrievable(tmp_path):
    pipeline = build_test_pipeline(tmp_path, score_threshold=0.4)
    pipeline.store.add_document(
        "内部品牌授权规范",
        "品牌素材对外授权必须记录被许可人、地域、期限、渠道和是否允许转授权。合同到期后应停止使用并归档确认。",
        {"source_type": "internal", "applicable_module": "ip_steward", "effective_level": "reference"},
    )
    result = pipeline.query(QueryRequest(query="品牌素材授权需要记录哪些信息", user_role="enterprise"))
    assert any(citation.title == "内部品牌授权规范" for citation in result.citations)
