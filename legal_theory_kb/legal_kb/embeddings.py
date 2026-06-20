from __future__ import annotations

from abc import ABC, abstractmethod
import hashlib
import json
from pathlib import Path

import numpy as np

from legal_kb import config


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class LocalHashEmbeddingProvider(EmbeddingProvider):
    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = np.zeros(self.dim, dtype=np.float32)
            for token in text.lower().split():
                digest = hashlib.sha1(token.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "big") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vector[idx] += sign
            norm = np.linalg.norm(vector)
            if norm:
                vector /= norm
            vectors.append(vector.tolist())
        return vectors


class SentenceTransformerProvider(EmbeddingProvider):
    def __init__(self, model: str = config.DEFAULT_MODEL) -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, normalize_embeddings=True).astype("float32").tolist()


def save_embeddings(chunk_ids: list[str], vectors: list[list[float]], output_dir: Path | None = None) -> None:
    output_dir = output_dir or config.PROCESSED_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    np.save(output_dir / "embeddings.npy", np.asarray(vectors, dtype=np.float32))
    (output_dir / "chunk_ids.json").write_text(json.dumps(chunk_ids, ensure_ascii=False, indent=2), encoding="utf-8")


def load_embeddings(output_dir: Path | None = None) -> tuple[list[str], np.ndarray]:
    output_dir = output_dir or config.PROCESSED_DIR
    chunk_ids = json.loads((output_dir / "chunk_ids.json").read_text(encoding="utf-8"))
    vectors = np.load(output_dir / "embeddings.npy")
    return chunk_ids, vectors
