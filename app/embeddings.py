from __future__ import annotations

import hashlib
import math
import re
from collections import Counter


SYNONYMS = {
    "转发": "转载 传播 信息网络传播权 复制",
    "搬运": "转载 传播 复制 侵权",
    "图片": "摄影作品 美术作品 著作权",
    "视频": "视听作品 信息网络传播权",
    "抄袭": "复制权 改编权 实质性相似",
    "商标": "商标注册 近似商标 商品服务类别 在先权利",
    "品牌": "商标 商标注册 近似标志 在先权利",
    "专利": "发明 实用新型 外观设计 新颖性 创造性",
    "到期": "期限 续展 年费 终止",
    "授权": "许可 权利人 许可使用",
}


def expand_query(text: str) -> str:
    additions = [value for key, value in SYNONYMS.items() if key in text]
    return f"{text} {' '.join(additions)}".strip()


def tokens(text: str) -> list[str]:
    text = text.lower()
    latin = re.findall(r"[a-z0-9_]{2,}", text)
    cjk_runs = re.findall(r"[\u3400-\u9fff]+", text)
    cjk: list[str] = []
    for run in cjk_runs:
        cjk.extend(run)
        cjk.extend(run[i : i + 2] for i in range(len(run) - 1))
    return latin + cjk


class HashingEmbedding:
    """Dependency-free semantic-ish fallback for the zero-key demo mode."""

    def __init__(self, dimensions: int = 768):
        self.dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token, count in Counter(tokens(text)).items():
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            value = int.from_bytes(digest, "little")
            index = value % self.dimensions
            sign = -1.0 if value & 1 else 1.0
            vector[index] += sign * (1.0 + math.log(count))
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    @staticmethod
    def cosine(a: list[float], b: list[float]) -> float:
        return sum(x * y for x, y in zip(a, b))


def lexical_overlap(query: str, content: str) -> float:
    q = set(tokens(query))
    c = set(tokens(content))
    if not q:
        return 0.0
    matched = sum(2 if len(t) > 1 else 1 for t in q & c)
    total = sum(2 if len(t) > 1 else 1 for t in q)
    return min(1.0, matched / max(1, total))

