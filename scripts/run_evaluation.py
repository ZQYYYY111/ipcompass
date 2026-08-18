from __future__ import annotations

import json

from app.config import ROOT, settings
from app.evaluation import run_evaluation
from app.pipeline import IPCompassPipeline
from app.seed import load_seed_documents


def main() -> None:
    pipeline = IPCompassPipeline(settings)
    load_seed_documents(pipeline.store, ROOT / "data" / "seed.json")
    result = run_evaluation(pipeline, ROOT / "data" / "evaluation_60.json")
    print(json.dumps(result.model_dump(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
