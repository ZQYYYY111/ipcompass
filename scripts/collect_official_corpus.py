"""Collect a compact, official-source IP corpus for Dify's free tier.

The script deliberately favors a few authoritative documents over a broad,
noisy crawl. Each generated Markdown file carries validity metadata so the
workflow can distinguish current and future-effective laws.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx
from bs4 import BeautifulSoup, Tag


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "corpus" / "ipcompass-official"


@dataclass(frozen=True)
class Source:
    filename: str
    title: str
    url: str
    selector: str
    category: str
    authority: str
    status: str
    effective_from: str
    effective_until: str = ""
    curl_only: bool = False


SOURCES = [
    Source(
        "01_copyright_law_2020.md",
        "中华人民共和国著作权法（2020年修正）",
        "https://www.ncac.gov.cn/xxfb/flfg/flfg_532/202103/t20210309_50530.html",
        ".m3nEditor",
        "copyright",
        "法律",
        "现行有效",
        "2021-06-01",
        curl_only=True,
    ),
    Source(
        "02_trademark_law_2019.md",
        "中华人民共和国商标法（2019年修正）",
        "https://www.cnipa.gov.cn/art/2019/7/30/art_95_28179.html",
        ".article-content",
        "trademark",
        "法律",
        "现行有效；将于2026-12-31后被新法替代",
        "2019-11-01",
        "2026-12-31",
    ),
    Source(
        "03_trademark_law_2026_future.md",
        "中华人民共和国商标法（2026年修订）",
        "https://www.cnipa.gov.cn/art/2026/6/26/art_95_206942.html",
        ".article-content",
        "trademark",
        "法律",
        "已公布、尚未施行；不得作为2027-01-01之前行为的现行法",
        "2027-01-01",
    ),
    Source(
        "04_patent_law_2020.md",
        "中华人民共和国专利法（2020年修正）",
        "https://www.cnipa.gov.cn/art/2020/11/23/art_524_171347.html",
        ".article-content",
        "patent",
        "法律",
        "现行有效",
        "2021-06-01",
    ),
    Source(
        "05_anti_unfair_competition_law_2025.md",
        "中华人民共和国反不正当竞争法（2025年修订）",
        "https://www.cnipa.gov.cn/art/2026/5/20/art_104_206437.html",
        ".article-content",
        "competition",
        "法律",
        "现行有效",
        "2025-10-15",
    ),
    Source(
        "06_spc_ip_interpretations_2020.md",
        "最高人民法院知识产权类司法解释修改后全文（十八件）",
        "https://www.court.gov.cn/xinshidai/xiangqing/282641.html",
        "#zoom",
        "judicial_interpretation",
        "司法解释",
        "现行参考；具体条款仍需核验后续修改",
        "2021-01-01",
    ),
    Source(
        "07_spc_ip_typical_cases_2020.md",
        "2020年度中国法院知识产权十大案例、五十件典型案例",
        "https://www.court.gov.cn/zixun/xiangqing/298141.html",
        "#zoom",
        "case",
        "最高人民法院典型案例",
        "案例参考",
        "2021-04-22",
    ),
    Source(
        "08_ip_judgment_enforcement_guide.md",
        "知识产权判决执行工作指南",
        "https://www.court.gov.cn/zixun/xiangqing/278241.html",
        "#zoom",
        "workflow_guide",
        "最高人民法院工作指南",
        "现行参考；程序事项需核验最新诉讼法及司法解释",
        "2020-12-26",
    ),
]


PDF_SOURCES = [
    (
        "09_cnipa_service_guide.pdf",
        "https://www.cnipa.gov.cn/attach/0/475ccd2967b04dabb2fdbef8a3f9e336.pdf",
    )
]


def fetch(source: Source) -> bytes:
    if source.curl_only:
        result = subprocess.run(
            ["curl.exe", "-L", "-s", "-A", "Mozilla/5.0", source.url],
            check=True,
            capture_output=True,
        )
        return result.stdout
    response = httpx.get(
        source.url,
        follow_redirects=True,
        timeout=45,
        headers={"User-Agent": "Mozilla/5.0 IPCompass academic prototype"},
    )
    response.raise_for_status()
    return response.content


def extract_blocks(html: bytes, selector: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    node = soup.select_one(selector)
    if node is None:
        raise ValueError(f"article selector not found: {selector}")
    for unwanted in node.select("script,style,noscript,.ctrl,.share"):
        unwanted.decompose()
    blocks: list[str] = []
    for element in node.find_all(["h1", "h2", "h3", "h4", "p", "li", "tr"]):
        if not isinstance(element, Tag) or element.find_parent(["p", "li", "tr"]):
            continue
        text = re.sub(r"[ \t\u3000]+", " ", element.get_text(" ", strip=True))
        text = re.sub(r"\s*\n\s*", " ", text).strip()
        if len(text) < 2:
            continue
        if element.name and element.name.startswith("h"):
            blocks.append(f"## {text}")
        elif element.name == "li":
            blocks.append(f"- {text}")
        else:
            blocks.append(text)
    raw_lines = [
        re.sub(r"[ \t\u3000]+", " ", line).strip()
        for line in node.get_text("\n", strip=True).splitlines()
    ]
    raw_lines = [line for line in raw_lines if len(line) >= 2]
    if sum(map(len, blocks)) < max(1000, sum(map(len, raw_lines)) * 0.5):
        blocks = raw_lines
    return blocks


def render(source: Source, blocks: list[str]) -> str:
    header = [
        f"# {source.title}",
        "",
        f"- 来源：{source.authority}",
        f"- 官方链接：{source.url}",
        f"- 法律领域：{source.category}",
        f"- 效力状态：{source.status}",
        f"- 施行日期：{source.effective_from}",
    ]
    if source.effective_until:
        header.append(f"- 有效截止：{source.effective_until}")
    header.extend(
        [
            f"- 采集日期：{date.today().isoformat()}",
            "- 使用要求：生成结论前核对效力状态、行为发生时间和官方原文；不得仅凭摘要作出确定判断。",
            "",
            "---",
            "",
        ]
    )
    return "\n".join(header + blocks).strip() + "\n"


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    manifest: list[str] = ["# IPCompass 官方语料清单", ""]
    for source in SOURCES:
        blocks = extract_blocks(fetch(source), source.selector)
        content = render(source, blocks)
        destination = OUTPUT / source.filename
        destination.write_text(content, encoding="utf-8")
        manifest.append(f"- `{source.filename}`：{source.title}（{len(content)} 字符）")
        print(f"created {destination.name}: {len(content)} chars")
    for filename, url in PDF_SOURCES:
        response = httpx.get(url, follow_redirects=True, timeout=60)
        response.raise_for_status()
        destination = OUTPUT / filename
        destination.write_bytes(response.content)
        manifest.append(f"- `{filename}`：国家知识产权局政务服务事项办事指南（{len(response.content)} bytes）")
        print(f"downloaded {destination.name}: {len(response.content)} bytes")
    (OUTPUT / "00_manifest.md").write_text("\n".join(manifest) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
