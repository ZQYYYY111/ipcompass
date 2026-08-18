from __future__ import annotations

import uuid
from datetime import date

from app.models import (
    CopyrightRiskRequest,
    CopyrightRiskResponse,
    MonitorRunResponse,
    QueryRequest,
)
from app.pipeline import IPCompassPipeline


def assess_copyright(request: CopyrightRiskRequest, pipeline: IPCompassPipeline) -> CopyrightRiskResponse:
    score = 10
    factors: list[str] = []
    if request.authorization_status == "unauthorized":
        score += 50
        factors.append("未获得授权")
    elif request.authorization_status in {"unclear", "public_domain_claimed"}:
        score += 30
        factors.append("授权链或公有领域状态尚未核验")
    else:
        factors.append("已声明获得授权，但仍需保存授权凭证并核对授权范围")
    if request.commercial_use:
        score += 15
        factors.append("拟用于商业场景")
    if any(word in request.intended_use for word in ("转载", "复制", "传播", "发布", "训练", "改编")):
        score += 10
        factors.append("使用方式可能涉及著作权专有权利")
    if not request.source.strip():
        score += 10
        factors.append("来源信息缺失")
    if request.modifications.strip():
        score += 5
        factors.append("存在修改或改编，需核对改编权及保护作品完整权")
    score = min(score, 100)
    level = "high" if score >= 65 else "medium" if score >= 35 else "low"
    recommendations = ["保存作品来源、作者、首次发表和授权凭证", "将用途、媒介、地区、期限和再许可范围写入授权文件"]
    if level != "low":
        recommendations.append("发布前由权利人或专业人员复核；在确认前暂停公开传播")
    if request.authorization_status == "public_domain_claimed":
        recommendations.append("核验保护期、作者身份、首次发表地及是否存在邻接权或素材权利")
    question = (
        f"对{request.work_type}作品进行版权风险评估。拟使用方式：{request.intended_use}；"
        f"来源：{request.source or '未提供'}；授权状态：{request.authorization_status}；"
        f"商业用途：{'是' if request.commercial_use else '否'}；修改：{request.modifications or '无'}。"
    )
    legal = pipeline.query(QueryRequest(query=question, user_role="creator", route="copyright_guardian"))
    return CopyrightRiskResponse(
        request_id=uuid.uuid4().hex,
        risk_level=level,
        score=score,
        factors=factors,
        recommendations=recommendations,
        legal_analysis=legal,
    )


def run_asset_monitor(pipeline: IPCompassPipeline, as_of: date | None = None) -> MonitorRunResponse:
    today = as_of or date.today()
    assets = pipeline.store.list_assets()
    generated = []
    for asset in assets:
        for field, kind, label in (
            ("expiration_date", "expiration", "权利期限"),
            ("next_fee_date", "fee", "缴费期限"),
        ):
            raw_due = asset.get(field)
            if not raw_due:
                continue
            due = date.fromisoformat(raw_due)
            days = (due - today).days
            if days > 180:
                continue
            if days < 0:
                level, message = "critical", f"{asset['name']}的{label}已逾期 {-days} 天，请立即核验官方状态。"
            elif days <= 30:
                level, message = "critical", f"{asset['name']}的{label}将在 {days} 天后到期。"
            elif days <= 90:
                level, message = "warning", f"{asset['name']}的{label}将在 {days} 天后到期。"
            else:
                level, message = "info", f"{asset['name']}的{label}将在 {days} 天后到期。"
            alert = pipeline.store.create_alert(asset["id"], level, kind, message, raw_due)
            if alert:
                alert["acknowledged"] = False
                generated.append(alert)
    return MonitorRunResponse(checked_assets=len(assets), generated_alerts=len(generated), alerts=generated)
