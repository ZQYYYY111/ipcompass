from __future__ import annotations

import re


def normalize_text(text: str) -> str:
    text = text.replace("\u3000", " ").replace("\r\n", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_legal_text(text: str, target: int = 650, overlap: int = 100) -> list[str]:
    """Rule + sentence boundary chunking matching the paper's 500-800 CJK range."""
    text = normalize_text(text)
    if len(text) <= 800:
        return [text] if text else []

    units = [u.strip() for u in re.split(r"(?<=[。！？；\n])", text) if u.strip()]
    chunks: list[str] = []
    current = ""
    for unit in units:
        if current and len(current) + len(unit) > 800:
            chunks.append(current.strip())
            tail = current[-overlap:] if overlap else ""
            current = tail + unit
        else:
            current += unit
        if len(current) >= target and re.search(r"[。！？；]$", current):
            chunks.append(current.strip())
            current = current[-overlap:] if overlap else ""
    if current.strip() and (not chunks or current.strip() != chunks[-1]):
        chunks.append(current.strip())
    return chunks

