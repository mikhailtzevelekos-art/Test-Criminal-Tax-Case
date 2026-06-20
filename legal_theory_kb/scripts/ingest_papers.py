#!/usr/bin/env python3
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from legal_kb import config
from legal_kb.chunker import chunk_documents
from legal_kb.db import clear_db, connect, ingest_documents, init_db
from legal_kb.extractor import extract_citations
from legal_kb.markdown_parser import parse_corpus


def main() -> int:
    docs = parse_corpus(config.RESEARCH_DIR, config.CASE_LAW_DIR)
    chunks = chunk_documents(docs)
    conn = connect()
    init_db(conn)
    clear_db(conn)
    ingest_documents(conn, docs, chunks)
    citation_count = extract_citations(conn)
    doc_counts = Counter(doc.doc_type for doc in docs)
    chunk_counts = Counter(chunk.doc_type for chunk in chunks)
    print(f"documents: {dict(doc_counts)}")
    print(f"chunks: {dict(chunk_counts)}")
    print(f"citations: {citation_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
