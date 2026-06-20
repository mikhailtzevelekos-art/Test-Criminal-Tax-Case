from __future__ import annotations

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RESEARCH_DIR = DATA_DIR / "research"
CASE_LAW_DIR = DATA_DIR / "case_law"
PROCESSED_DIR = DATA_DIR / "processed"
DB_PATH = PROCESSED_DIR / "kb.sqlite"
EMBEDDINGS_PATH = PROCESSED_DIR / "embeddings.npy"
CHUNK_IDS_PATH = PROCESSED_DIR / "chunk_ids.json"

DEFAULT_MODEL = "BAAI/bge-m3"
TARGET_TOKENS = 700
MIN_TOKENS = 500
MAX_TOKENS = 900
OVERLAP_TOKENS = 80


def get_provider():
    from legal_kb.embeddings import LocalHashEmbeddingProvider, SentenceTransformerProvider

    provider = os.getenv("LEGAL_KB_EMBEDDER", "hash").lower()
    if provider in {"sentence-transformers", "sentence_transformers", "st"}:
        try:
            return SentenceTransformerProvider(os.getenv("LEGAL_KB_MODEL", DEFAULT_MODEL))
        except Exception:
            return LocalHashEmbeddingProvider()
    return LocalHashEmbeddingProvider()

