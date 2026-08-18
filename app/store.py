from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from app.chunking import chunk_legal_text
from app.embeddings import HashingEmbedding, expand_query, lexical_overlap


@dataclass
class SearchHit:
    chunk_id: str
    document_id: str
    title: str
    content: str
    metadata: dict[str, Any]
    vector_score: float
    lexical_score: float
    score: float


class LegalStore:
    def __init__(self, path: Path, embedding: HashingEmbedding | None = None):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.embedding = embedding or HashingEmbedding()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
                    metadata TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY, document_id TEXT NOT NULL, position INTEGER NOT NULL,
                    content TEXT NOT NULL, metadata TEXT NOT NULL, vector TEXT NOT NULL,
                    FOREIGN KEY(document_id) REFERENCES documents(id)
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);
                CREATE TABLE IF NOT EXISTS assets (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, asset_type TEXT NOT NULL,
                    registration_number TEXT NOT NULL DEFAULT '', owner TEXT NOT NULL DEFAULT '',
                    jurisdiction TEXT NOT NULL DEFAULT 'CN', status TEXT NOT NULL DEFAULT 'unknown',
                    expiration_date TEXT, next_fee_date TEXT, responsible_person TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY, asset_id TEXT NOT NULL, level TEXT NOT NULL,
                    kind TEXT NOT NULL, message TEXT NOT NULL, due_date TEXT,
                    created_at TEXT NOT NULL, acknowledged INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(asset_id, kind, due_date), FOREIGN KEY(asset_id) REFERENCES assets(id)
                );
                CREATE TABLE IF NOT EXISTS feedback (
                    id TEXT PRIMARY KEY, request_id TEXT NOT NULL, rating INTEGER NOT NULL,
                    correct INTEGER, comment TEXT NOT NULL DEFAULT '', reviewer TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    def count_documents(self) -> int:
        with self._connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0])

    def list_documents(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT d.id,d.title,d.metadata,d.created_at,COUNT(c.id) chunks "
                "FROM documents d LEFT JOIN chunks c ON c.document_id=d.id "
                "GROUP BY d.id ORDER BY d.created_at DESC"
            ).fetchall()
        return [
            {
                "id": row["id"],
                "title": row["title"],
                "metadata": json.loads(row["metadata"]),
                "created_at": row["created_at"],
                "chunks": row["chunks"],
            }
            for row in rows
        ]

    def add_document(self, title: str, content: str, metadata: dict[str, Any]) -> tuple[str, int]:
        document_id = uuid.uuid4().hex
        chunks = chunk_legal_text(content)
        if not chunks:
            raise ValueError("文档没有可入库的文本")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO documents(id,title,content,metadata) VALUES(?,?,?,?)",
                (document_id, title, content, json.dumps(metadata, ensure_ascii=False)),
            )
            for position, chunk in enumerate(chunks):
                chunk_meta = {**metadata, "position": position, "title": title}
                conn.execute(
                    "INSERT INTO chunks(id,document_id,position,content,metadata,vector) VALUES(?,?,?,?,?,?)",
                    (
                        uuid.uuid4().hex,
                        document_id,
                        position,
                        chunk,
                        json.dumps(chunk_meta, ensure_ascii=False),
                        json.dumps(self.embedding.embed(chunk)),
                    ),
                )
        return document_id, len(chunks)

    def delete_all(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chunks")
            conn.execute("DELETE FROM documents")

    def search(self, query: str, route: str, limit: int = 20) -> list[SearchHit]:
        expanded = expand_query(query)
        query_vector = self.embedding.embed(expanded)
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM chunks").fetchall()
        hits: list[SearchHit] = []
        for row in rows:
            metadata = json.loads(row["metadata"])
            module = metadata.get("applicable_module", "all")
            # Scenario-specific routes only admit their own corpus plus shared
            # legal sources. Smart Search remains intentionally cross-domain.
            if route != "smart_search" and module not in ("all", route):
                continue
            raw_cosine = self.embedding.cosine(query_vector, json.loads(row["vector"]))
            vector_score = max(0.0, min(1.0, 0.5 + raw_cosine / 2))
            lexical = lexical_overlap(expanded, row["content"])
            module_bonus = 1.0 if module in ("all", route) else 0.0
            authority = 1.0 if metadata.get("effective_level") == "law" else 0.75
            score = 0.55 * vector_score + 0.30 * lexical + 0.10 * module_bonus + 0.05 * authority
            hits.append(
                SearchHit(
                    chunk_id=row["id"],
                    document_id=row["document_id"],
                    title=metadata.get("title", "未命名来源"),
                    content=row["content"],
                    metadata=metadata,
                    vector_score=vector_score,
                    lexical_score=lexical,
                    score=score,
                )
            )
        return sorted(hits, key=lambda hit: hit.score, reverse=True)[:limit]

    def create_asset(self, data: dict[str, Any]) -> dict[str, Any]:
        asset_id = uuid.uuid4().hex
        now = self._now()
        values = {**data, "id": asset_id, "created_at": now, "updated_at": now}
        for key in ("expiration_date", "next_fee_date"):
            if isinstance(values.get(key), date):
                values[key] = values[key].isoformat()
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO assets(id,name,asset_type,registration_number,owner,jurisdiction,status,
                expiration_date,next_fee_date,responsible_person,notes,created_at,updated_at)
                VALUES(:id,:name,:asset_type,:registration_number,:owner,:jurisdiction,:status,
                :expiration_date,:next_fee_date,:responsible_person,:notes,:created_at,:updated_at)""",
                values,
            )
        return values

    def list_assets(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM assets ORDER BY updated_at DESC").fetchall()
        return [dict(row) for row in rows]

    def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM assets WHERE id=?", (asset_id,)).fetchone()
        return dict(row) if row else None

    def update_asset(self, asset_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
        current = self.get_asset(asset_id)
        if not current:
            return None
        allowed = {"name", "status", "expiration_date", "next_fee_date", "responsible_person", "notes"}
        clean = {key: value for key, value in changes.items() if key in allowed}
        for key in ("expiration_date", "next_fee_date"):
            if isinstance(clean.get(key), date):
                clean[key] = clean[key].isoformat()
        clean["updated_at"] = self._now()
        assignments = ",".join(f"{key}=?" for key in clean)
        with self._connect() as conn:
            conn.execute(f"UPDATE assets SET {assignments} WHERE id=?", (*clean.values(), asset_id))
        return self.get_asset(asset_id)

    def delete_asset(self, asset_id: str) -> bool:
        with self._connect() as conn:
            conn.execute("DELETE FROM alerts WHERE asset_id=?", (asset_id,))
            cursor = conn.execute("DELETE FROM assets WHERE id=?", (asset_id,))
        return bool(cursor.rowcount)

    def acknowledge_alert(self, alert_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            conn.execute("UPDATE alerts SET acknowledged=1 WHERE id=?", (alert_id,))
            row = conn.execute("SELECT * FROM alerts WHERE id=?", (alert_id,)).fetchone()
        return {**dict(row), "acknowledged": True} if row else None

    def create_alert(self, asset_id: str, level: str, kind: str, message: str, due_date: str | None) -> dict[str, Any] | None:
        alert = {
            "id": uuid.uuid4().hex,
            "asset_id": asset_id,
            "level": level,
            "kind": kind,
            "message": message,
            "due_date": due_date,
            "created_at": self._now(),
            "acknowledged": 0,
        }
        with self._connect() as conn:
            cursor = conn.execute(
                """INSERT OR IGNORE INTO alerts(id,asset_id,level,kind,message,due_date,created_at,acknowledged)
                VALUES(:id,:asset_id,:level,:kind,:message,:due_date,:created_at,:acknowledged)""",
                alert,
            )
        return alert if cursor.rowcount else None

    def list_alerts(self, asset_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if asset_id:
                rows = conn.execute("SELECT * FROM alerts WHERE asset_id=? ORDER BY created_at DESC", (asset_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM alerts ORDER BY created_at DESC").fetchall()
        return [{**dict(row), "acknowledged": bool(row["acknowledged"])} for row in rows]

    def add_feedback(self, data: dict[str, Any]) -> dict[str, Any]:
        item = {**data, "id": uuid.uuid4().hex, "created_at": self._now()}
        if item.get("correct") is not None:
            item["correct"] = int(item["correct"])
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO feedback(id,request_id,rating,correct,comment,reviewer,created_at)
                VALUES(:id,:request_id,:rating,:correct,:comment,:reviewer,:created_at)""",
                item,
            )
        item["correct"] = None if item.get("correct") is None else bool(item["correct"])
        return item

    def feedback_summary(self) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) count, COALESCE(AVG(rating),0) avg_rating, "
                "SUM(CASE WHEN correct=1 THEN 1 ELSE 0 END) correct_count FROM feedback"
            ).fetchone()
        return {"count": row["count"], "average_rating": round(row["avg_rating"], 2), "correct_count": row["correct_count"]}
