from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path(os.getenv("IPCOMPASS_DATA_DIR", ROOT / "data"))
    recall_limit: int = _int("IPCOMPASS_RECALL_LIMIT", 20)
    rerank_limit: int = _int("IPCOMPASS_RERANK_LIMIT", 5)
    score_threshold: float = _float("IPCOMPASS_SCORE_THRESHOLD", 0.45)
    llm_base_url: str = os.getenv("IPCOMPASS_LLM_BASE_URL", "").rstrip("/")
    llm_api_key: str = os.getenv("IPCOMPASS_LLM_API_KEY", "")
    llm_model: str = os.getenv("IPCOMPASS_LLM_MODEL", "qwen-plus")
    pkulaw_access_token: str = os.getenv("IPCOMPASS_PKULAW_ACCESS_TOKEN", os.getenv("IPCOMPASS_PKULAW_API_KEY", ""))
    pkulaw_law_url: str = os.getenv("IPCOMPASS_PKULAW_LAW_URL", "").rstrip("/")
    pkulaw_case_url: str = os.getenv("IPCOMPASS_PKULAW_CASE_URL", "").rstrip("/")
    pkulaw_law_tool: str = os.getenv("IPCOMPASS_PKULAW_LAW_TOOL", "search_article")
    pkulaw_case_tool: str = os.getenv("IPCOMPASS_PKULAW_CASE_TOOL", "search_case")
    pkulaw_query_arg: str = os.getenv("IPCOMPASS_PKULAW_QUERY_ARG", "query")

    @property
    def db_path(self) -> Path:
        return self.data_dir / "ipcompass.db"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url)

    @property
    def pkulaw_enabled(self) -> bool:
        return bool(self.pkulaw_access_token and (self.pkulaw_law_url or self.pkulaw_case_url))


settings = Settings()
