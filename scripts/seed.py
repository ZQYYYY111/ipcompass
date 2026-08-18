from app.config import ROOT, settings
from app.seed import load_seed_documents
from app.store import LegalStore


if __name__ == "__main__":
    count = load_seed_documents(LegalStore(settings.db_path), ROOT / "data" / "seed.json", reset=True)
    print(f"Seeded {count} documents into {settings.db_path}")

