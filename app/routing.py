from __future__ import annotations

from app.models import Route


ROUTE_LABELS: dict[Route, str] = {
    "smart_search": "IP 智能检索",
    "copyright_guardian": "版权卫士",
    "ip_steward": "IP 管家",
}

KEYWORDS: dict[Route, tuple[str, ...]] = {
    "smart_search": ("法条", "判决", "案例", "案号", "法院", "诉状", "法律依据", "检索", "裁判"),
    "copyright_guardian": ("版权", "著作权", "图片", "视频", "文章", "作品", "转载", "搬运", "抄袭", "创作者", "侵权"),
    "ip_steward": ("企业", "商标", "品牌", "专利", "年费", "续展", "到期", "资产", "合规", "监控", "预警"),
}


def route_query(query: str, role: str = "general") -> tuple[Route, dict[str, float]]:
    role_bias = {
        "lawyer": "smart_search",
        "creator": "copyright_guardian",
        "enterprise": "ip_steward",
    }.get(role)
    scores: dict[Route, float] = {route: 0.0 for route in KEYWORDS}
    for route, words in KEYWORDS.items():
        scores[route] = float(sum(1 for word in words if word in query))
        if route == role_bias:
            scores[route] += 1.25
    research_markers = ("法条", "法律依据", "规定", "原则", "条件", "范围", "后果", "何时", "是什么", "如何认定", "裁判规则", "典型案例", "查找", "检索", "哪些")
    if role == "general" and any(marker in query for marker in research_markers):
        scores["smart_search"] += 2.5
    if max(scores.values()) == 0:
        scores["smart_search"] = 0.5
    selected = max(scores, key=scores.get)
    return selected, {k: round(v, 2) for k, v in scores.items()}
