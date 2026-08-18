from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from app.config import Settings
from app.models import Route
from app.store import SearchHit


SYSTEM_PROMPT = """你是 IPCompass 知识产权法律辅助系统。必须遵守：
1. 只能依据<EVIDENCE>中的材料形成法律判断，每个实质性法律结论后标注[数字]；
2. 证据不足时明确说“现有材料不足”，不得补造法条、案号或来源；
3. 区分事实、初步分析和行动建议；不得声称替代律师或司法判断；
4. 输出中文 Markdown，保持简洁、可核验。"""


def _excerpt(text: str, limit: int = 240) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    return compact if len(compact) <= limit else compact[:limit].rstrip() + "…"


class EvidenceGenerator:
    def __init__(self, settings: Settings):
        self.settings = settings

    def generate(self, query: str, route: Route, hits: list[SearchHit]) -> tuple[str, str]:
        if self.settings.llm_enabled:
            llm_answer = self._call_llm(query, route, hits)
            if llm_answer and self._citations_valid(llm_answer, len(hits)):
                return llm_answer, "llm"
        return self._deterministic_answer(query, route, hits), "evidence-template"

    def _call_llm(self, query: str, route: Route, hits: list[SearchHit]) -> str | None:
        evidence = "\n\n".join(
            f"[{index}] 标题：{hit.title}\n定位：{hit.metadata.get('locator','')}\n内容：{hit.content}"
            for index, hit in enumerate(hits, 1)
        )
        body = {
            "model": self.settings.llm_model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"场景：{route}\n问题：{query}\n<EVIDENCE>\n{evidence}\n</EVIDENCE>"},
            ],
        }
        request = urllib.request.Request(
            f"{self.settings.llm_base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.settings.llm_api_key}" if self.settings.llm_api_key else "Bearer local",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                payload = json.load(response)
            return str(payload["choices"][0]["message"]["content"]).strip()
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError):
            return None

    @staticmethod
    def _citations_valid(answer: str, count: int) -> bool:
        cited = [int(value) for value in re.findall(r"\[(\d+)]", answer)]
        return bool(cited) and all(1 <= value <= count for value in cited)

    def _deterministic_answer(self, query: str, route: Route, hits: list[SearchHit]) -> str:
        if not hits:
            return "## 现有材料不足\n\n知识库中没有达到相关性门槛的可核验证据。请补充作品、行为时间、使用方式或权利状态等材料后再分析。"
        evidence_lines = [
            f"- **{hit.title}**{('（' + hit.metadata.get('locator', '') + '）') if hit.metadata.get('locator') else ''}：{_excerpt(hit.content)} [{i}]"
            for i, hit in enumerate(hits, 1)
        ]
        if route == "copyright_guardian":
            heading = "版权风险初筛"
            analysis = (
                "转载、复制或网络传播是否构成侵权，通常需要结合权利归属、作品类型、是否取得许可、具体使用方式以及法定限制情形逐项判断。"
                "现有证据仅能支持初步筛查，不能据此直接作出确定侵权结论。[1]"
            )
            actions = ["保留原始文件、首次发表时间和传播页面", "核对授权链条及平台规则", "必要时由专业人员结合完整事实复核"]
        elif route == "ip_steward":
            heading = "企业 IP 合规提示"
            analysis = (
                "应先确认权利类型、权利状态、商品或服务范围以及关键期限，再决定检索、续展、年费或风险处置动作。"
                "当前结果是基于已入库材料的流程提示，不等同于官方权利状态查询。[1]"
            )
            actions = ["到官方系统核验当前权利状态", "建立权利人、期限和责任人的资产台账", "对高风险事项设置人工复核与到期提醒"]
        else:
            heading = "知识产权检索摘要"
            analysis = (
                "以下材料与问题在语义和法律领域上较为相关，可作为进一步检索和分析的起点。"
                "在没有完整事实和最新权威数据库核验前，不应把检索摘要视为最终法律意见。[1]"
            )
            actions = ["核对法条现行有效状态", "补充争议事实与时间线", "对关键结论查阅完整原文并进行人工复核"]
        return (
            f"## {heading}\n\n### 初步分析\n\n{analysis}\n\n"
            f"### 可核验证据\n\n" + "\n".join(evidence_lines) + "\n\n"
            "### 建议下一步\n\n" + "\n".join(f"{i}. {action}" for i, action in enumerate(actions, 1)) +
            "\n\n### 适用边界\n\n本结果仅用于信息检索和风险提示，不构成法律意见。"
        )
