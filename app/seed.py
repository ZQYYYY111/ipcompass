from __future__ import annotations

import json
from pathlib import Path

from app.store import LegalStore


def load_seed_documents(store: LegalStore, seed_path: Path, reset: bool = False) -> int:
    if reset:
        store.delete_all()
    if store.count_documents() and not reset:
        return 0
    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    for document in payload:
        store.add_document(document["title"], document["content"], document["metadata"])
    return len(payload)

