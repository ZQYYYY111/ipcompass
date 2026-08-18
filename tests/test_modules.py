from __future__ import annotations

import json
from datetime import date, timedelta

from app.case_analysis import analyze_case
from app.config import ROOT
from app.models import AssetCreate, CopyrightRiskRequest
from app.pipeline import build_test_pipeline
from app.seed import load_seed_documents
from app.services import assess_copyright, run_asset_monitor


def seeded_pipeline(tmp_path):
    pipeline = build_test_pipeline(tmp_path)
    load_seed_documents(pipeline.store, ROOT / "data" / "seed.json")
    return pipeline


def test_case_analysis_extracts_core_fields():
    text = """北京市知识产权法院
案号：（2025）京73民初123号
原告：甲科技有限公司。
被告：乙网络有限公司。
案由：侵害计算机软件著作权纠纷
诉讼请求：停止侵权；赔偿经济损失十万元。
争议焦点：被告是否实施复制行为；损失如何计算。
本院认为应当依据《中华人民共和国著作权法》第十条审理。
判决如下：一、被告停止侵权；二、赔偿原告经济损失十万元。
二〇二五年六月十日
"""
    result = analyze_case("sample.txt", text)
    assert result.facts.case_number == "（2025）京73民初123号"
    assert result.facts.trial_level == "一审"
    assert "著作权法" in result.facts.cited_provisions[0]
    assert result.facts.ruling


def test_copyright_assessment_is_evidence_grounded(tmp_path):
    pipeline = seeded_pipeline(tmp_path)
    response = assess_copyright(
        CopyrightRiskRequest(
            work_type="image",
            intended_use="复制到商品海报并公开发布",
            authorization_status="unauthorized",
            commercial_use=True,
        ),
        pipeline,
    )
    assert response.risk_level == "high"
    assert response.legal_analysis.citations
    assert response.legal_analysis.debug["verification"]["invalid_indices"] == []


def test_asset_monitor_is_idempotent(tmp_path):
    pipeline = build_test_pipeline(tmp_path)
    due = date.today() + timedelta(days=20)
    asset = AssetCreate(name="核心商标", asset_type="trademark", expiration_date=due)
    saved = pipeline.store.create_asset(asset.model_dump())
    first = run_asset_monitor(pipeline)
    second = run_asset_monitor(pipeline)
    assert saved["name"] == "核心商标"
    assert first.generated_alerts == 1
    assert first.alerts[0].level == "critical"
    assert second.generated_alerts == 0


def test_evaluation_dataset_has_paper_distribution():
    tasks = json.loads((ROOT / "data" / "evaluation_60.json").read_text(encoding="utf-8"))
    assert len(tasks) == 60
    assert sum(task["route"] == "smart_search" for task in tasks) == 25
    assert sum(task["route"] == "copyright_guardian" for task in tasks) == 20
    assert sum(task["route"] == "ip_steward" for task in tasks) == 15
