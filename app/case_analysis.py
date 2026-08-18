from __future__ import annotations

import io
import re
import uuid
from pathlib import Path

from fastapi import HTTPException
from pypdf import PdfReader

from app.models import CaseAnalysisResponse, CaseFacts


SUPPORTED_SUFFIXES = {".pdf", ".txt", ".md"}


def extract_upload_text(filename: str, payload: bytes, max_size_mb: int = 15) -> str:
    if len(payload) > max_size_mb * 1024 * 1024:
        raise HTTPException(413, f"文件不能超过 {max_size_mb} MB")
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise HTTPException(415, "当前支持 PDF、TXT 和 Markdown")
    try:
        if suffix == ".pdf":
            reader = PdfReader(io.BytesIO(payload))
            content = "\n\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            content = payload.decode("utf-8-sig")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, f"文档解析失败：{exc}") from exc
    content = re.sub(r"\r\n?", "\n", content).strip()
    if len(content) < 20:
        raise HTTPException(400, "未提取到足够文本；扫描版 PDF 请先进行 OCR")
    return content


def _first(patterns: list[str], text: str) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, text, re.MULTILINE)
        if match:
            return re.sub(r"\s+", "", match.group(1)).strip("：:，,。 ")
    return None


def _lines_after(label: str, text: str, limit: int = 5) -> list[str]:
    match = re.search(rf"{label}[：:]?\s*(.+?)(?=\n(?:原告|被告|上诉人|被上诉人|诉讼请求|本院认为|判决如下|裁定如下)[：:]?|\Z)", text, re.S)
    if not match:
        return []
    compact = re.sub(r"\s+", " ", match.group(1)).strip()
    return [part.strip() for part in re.split(r"[；;。]\s*", compact) if len(part.strip()) >= 2][:limit]


def analyze_case(filename: str, text: str) -> CaseAnalysisResponse:
    case_number = _first([r"案号[：:]?\s*([^\s，。]+)", r"([（(]\d{4}[）)].{1,20}号)"], text)
    court = _first([r"^(.{2,30}(?:人民法院|知识产权法院|互联网法院))\s*$"], text)
    judgment_date = _first([r"(二[〇零一二三四五六七八九十]{3}年[一二三四五六七八九十〇零]{1,3}月[一二三四五六七八九十〇零]{1,3}日)", r"(\d{4}年\d{1,2}月\d{1,2}日)"], text)
    cause = _first([r"案由[：:]?\s*([^\n，。]{2,60})", r"(?:关于|审理)([^\n，。]{2,40}纠纷)"], text)
    plaintiffs = _lines_after(r"(?:原告|上诉人)", text, 4)
    defendants = _lines_after(r"(?:被告|被上诉人)", text, 4)
    claims = _lines_after("诉讼请求", text, 8)
    ruling = _lines_after(r"(?:判决如下|裁定如下)", text, 12)
    provisions = sorted(set(re.findall(r"《[^》]{2,40}》第[一二三四五六七八九十百千万零〇\d]+条(?:第[一二三四五六七八九十百千万零〇\d]+款)?", text)))[:20]
    issues = []
    for pattern in (r"争议焦点(?:是|为|如下)?[：:]?\s*(.+?)(?=\n\n|本院认为)", r"本案[^。\n]{0,20}焦点[^：:]*[：:]?\s*(.+?)(?=\n\n|本院认为)"):
        match = re.search(pattern, text, re.S)
        if match:
            issues = [p.strip() for p in re.split(r"[；;。]\s*", re.sub(r"\s+", " ", match.group(1))) if p.strip()][:8]
            break
    trial_level = None
    if case_number:
        if "初" in case_number:
            trial_level = "一审"
        elif "终" in case_number:
            trial_level = "二审"
        elif "再" in case_number or "申" in case_number:
            trial_level = "再审/审判监督"
    missing_map = {
        "案号": case_number,
        "法院": court,
        "裁判日期": judgment_date,
        "案由": cause,
        "当事人": plaintiffs or defendants,
        "裁判结果": ruling,
    }
    missing = [name for name, value in missing_map.items() if not value]
    risk_notes = []
    if missing:
        risk_notes.append("部分字段未能从文本中可靠提取，需对照原件人工复核。")
    if not provisions:
        risk_notes.append("未识别出明确法条引文，不应据此推断裁判依据。")
    risk_notes.append("规则抽取不会补造缺失信息；扫描件需先 OCR，复杂表格和印章可能丢失。")
    return CaseAnalysisResponse(
        request_id=uuid.uuid4().hex,
        filename=filename,
        extraction_mode="rules",
        facts=CaseFacts(
            case_number=case_number,
            court=court,
            trial_level=trial_level,
            judgment_date=judgment_date,
            cause_of_action=cause,
            plaintiffs=plaintiffs,
            defendants=defendants,
            claims=claims,
            disputed_issues=issues,
            ruling=ruling,
            cited_provisions=provisions,
        ),
        risk_notes=risk_notes,
        missing_information=missing,
        source_excerpt=re.sub(r"\s+", " ", text)[:800],
    )
