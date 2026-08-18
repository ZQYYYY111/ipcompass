from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Any

from app.config import Settings


@dataclass
class ExternalEvidence:
    title: str
    content: str
    source_url: str
    locator: str = ""
    source_type: str = "pkulaw"


class PKULawAdapter:
    """Authorized Streamable HTTP / JSON-RPC adapter for PKULaw MCP tools.

    Tool names and endpoints remain configurable because enabled services and
    their schemas depend on the user's PKULaw subscription.
    """

    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return self.settings.pkulaw_enabled

    def search(self, query: str, limit: int = 5) -> list[ExternalEvidence]:
        if not self.enabled:
            return []
        calls = []
        if self.settings.pkulaw_law_url:
            calls.append((self.settings.pkulaw_law_url, self.settings.pkulaw_law_tool, "pkulaw_law"))
        if self.settings.pkulaw_case_url and len(calls) < 2:
            calls.append((self.settings.pkulaw_case_url, self.settings.pkulaw_case_tool, "pkulaw_case"))
        evidence: list[ExternalEvidence] = []
        per_call = max(1, limit // len(calls)) if calls else limit
        for url, tool, source_type in calls:
            payload = self._call_tool(url, tool, query, per_call)
            evidence.extend(self._normalize(payload, source_type, per_call))
        return evidence[:limit]

    def _call_tool(self, url: str, tool: str, query: str, limit: int) -> Any:
        body = {
            "jsonrpc": "2.0",
            "id": uuid.uuid4().hex,
            "method": "tools/call",
            "params": {"name": tool, "arguments": {self.settings.pkulaw_query_arg: query}},
        }
        request = urllib.request.Request(
            url,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.pkulaw_access_token}",
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                raw = response.read().decode("utf-8", errors="replace")
            if raw.lstrip().startswith("data:"):
                events = [line[5:].strip() for line in raw.splitlines() if line.startswith("data:") and line[5:].strip() != "[DONE]"]
                raw = events[-1] if events else "{}"
            return json.loads(raw)
        except (urllib.error.URLError, TimeoutError, ValueError):
            return {}

    def _normalize(self, payload: Any, source_type: str, limit: int) -> list[ExternalEvidence]:
        if isinstance(payload, dict) and (payload.get("error") or payload.get("isError")):
            return []
        value = payload.get("result", payload) if isinstance(payload, dict) else payload
        if isinstance(value, dict) and value.get("isError"):
            return []
        if isinstance(value, dict) and isinstance(value.get("content"), list):
            blocks = value["content"]
            texts = [block.get("text", "") for block in blocks if isinstance(block, dict) and block.get("type") == "text"]
            parsed = []
            for text in texts:
                try:
                    parsed.append(json.loads(text))
                except (TypeError, ValueError):
                    parsed.append({"content": text})
            value = parsed
        items = self._find_items(value)
        output = []
        for item in items:
            if isinstance(item, str):
                item = {"content": item}
            if not isinstance(item, dict):
                continue
            content = str(item.get("content") or item.get("text") or item.get("Content") or item.get("FullText") or "").strip()
            if not content:
                content = json.dumps(item, ensure_ascii=False)
            if len(content) < 8:
                continue
            url = str(item.get("url") or item.get("Url") or item.get("source_url") or "")
            title = str(item.get("title") or item.get("Title") or item.get("name") or "北大法宝检索结果")
            locator = str(item.get("article") or item.get("Article") or item.get("locator") or item.get("DocumentNO") or "")
            output.append(ExternalEvidence(title, re.sub(r"\s+", " ", content), url, locator, source_type))
        return output[:limit]

    @staticmethod
    def _find_items(value: Any) -> list[Any]:
        if isinstance(value, list):
            flattened = []
            for item in value:
                if isinstance(item, (list, dict)):
                    flattened.extend(PKULawAdapter._find_items(item))
                else:
                    flattened.append(item)
            return flattened
        if isinstance(value, dict):
            for key in ("items", "results", "data", "list", "records", "Rows"):
                if key in value:
                    return PKULawAdapter._find_items(value[key])
            return [value]
        return [value] if value else []
