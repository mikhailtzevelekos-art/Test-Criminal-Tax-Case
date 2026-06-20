#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from legal_kb import config
from legal_kb.db import connect
from legal_kb.embeddings import save_embeddings


def main() -> int:
    conn = connect()
    rows = conn.execute("SELECT chunk_id, text FROM chunks ORDER BY rowid").fetchall()
    provider = config.get_provider()
    vectors = provider.embed_texts([row["text"] for row in rows])
    save_embeddings([row["chunk_id"] for row in rows], vectors)
    print(f"embedded {len(rows)} chunks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
