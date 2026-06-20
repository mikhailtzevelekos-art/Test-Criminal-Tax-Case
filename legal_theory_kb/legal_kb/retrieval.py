from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from typing import Any

import numpy as np

from legal_kb import config
from legal_kb.db import connect
from legal_kb.embeddings import EmbeddingProvider, load_embeddings
from legal_kb.utils import sentences


Filters = dict[str, str]


def keyword_search(query: str, filters: Filters | None = None, top_k: int = 10, conn: sqlite3.Connection | None = None) -> list[dict[str, Any]]:
    own_conn = conn is None
    conn = conn or connect()
    where, params = _filters_sql(filters)
    sql = f"""
      SELECT chunks.*, bm25(chunks_fts) AS score
      FROM chunks_fts JOIN chunks ON chunks_fts.rowid = chunks.rowid
      WHERE chunks_fts MATCH ? {where}
      ORDER BY score
      LIMIT ?
    """
    try:
        rows = [dict(row) for row in conn.execute(sql, [query, *params, top_k]).fetchall()]
    except sqlite3.OperationalError:
        safe_query = _fts_query(query)
        rows = [dict(row) for row in conn.execute(sql, [safe_query, *params, top_k]).fetchall()] if safe_query else []
    if own_conn:
        conn.close()
    return rows


def vector_search(
    query: str,
    filters: Filters | None = None,
    top_k: int = 10,
    conn: sqlite3.Connection | None = None,
    provider: EmbeddingProvider | None = None,
) -> list[dict[str, Any]]:
    own_conn = conn is None
    conn = conn or connect()
    chunk_ids, vectors = load_embeddings()
    if len(chunk_ids) == 0:
        return []
    provider = provider or config.get_provider()
    query_vec = np.asarray(provider.embed_texts([query])[0], dtype=np.float32)
    query_norm = np.linalg.norm(query_vec)
    if query_norm:
        query_vec = query_vec / query_norm
    scores = vectors @ query_vec
    id_to_score = dict(zip(chunk_ids, scores.tolist()))
    placeholders = ",".join("?" for _ in chunk_ids)
    where, params = _filters_sql(filters)
    rows = conn.execute(f"SELECT * FROM chunks WHERE chunk_id IN ({placeholders}) {where}", [*chunk_ids, *params]).fetchall()
    ranked = [dict(row) | {"score": id_to_score[row["chunk_id"]]} for row in rows]
    ranked.sort(key=lambda row: row["score"], reverse=True)
    if own_conn:
        conn.close()
    return ranked[:top_k]


def hybrid_search(
    query: str,
    filters: Filters | None = None,
    top_k: int = 10,
    conn: sqlite3.Connection | None = None,
    provider: EmbeddingProvider | None = None,
) -> list[dict[str, Any]]:
    own_conn = conn is None
    conn = conn or connect()
    keyword = keyword_search(query, filters, top_k * 4, conn)
    vector = vector_search(query, filters, top_k * 4, conn, provider)
    scores: dict[str, float] = defaultdict(float)
    rows: dict[str, dict[str, Any]] = {}
    for result_set in (keyword, vector):
        for rank, row in enumerate(result_set, start=1):
            cid = row["chunk_id"]
            scores[cid] += 1.0 / (60 + rank)
            rows[cid] = row
    fused = [rows[cid] | {"rrf_score": score} for cid, score in scores.items()]
    fused.sort(key=lambda row: row["rrf_score"], reverse=True)
    if own_conn:
        conn.close()
    return fused[:top_k]


def get_chunk_with_neighbors(chunk_id: str, window: int = 1, conn: sqlite3.Connection | None = None) -> list[dict[str, Any]]:
    own_conn = conn is None
    conn = conn or connect()
    row = conn.execute("SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
    if not row:
        return []
    rows = conn.execute(
        """
        SELECT * FROM chunks
        WHERE document_id = ? AND section_id = ?
          AND paragraph_end >= ? AND paragraph_start <= ?
        ORDER BY paragraph_start
        """,
        (row["document_id"], row["section_id"], row["paragraph_start"] - window, row["paragraph_end"] + window),
    ).fetchall()
    if own_conn:
        conn.close()
    return [dict(r) for r in rows]


def get_document_context(document_id: str, conn: sqlite3.Connection | None = None) -> dict[str, Any]:
    own_conn = conn is None
    conn = conn or connect()
    doc = conn.execute("SELECT * FROM documents WHERE document_id = ?", (document_id,)).fetchone()
    chunks = conn.execute("SELECT * FROM chunks WHERE document_id = ? ORDER BY rowid", (document_id,)).fetchall()
    if own_conn:
        conn.close()
    return {"document": dict(doc) if doc else None, "chunks": [dict(c) for c in chunks]}


def answer_context_pack(
    query: str,
    top_k: int = 8,
    filters: Filters | None = None,
    conn: sqlite3.Connection | None = None,
    provider: EmbeddingProvider | None = None,
) -> dict[str, Any]:
    own_conn = conn is None
    conn = conn or connect()
    rows = hybrid_search(query, filters, top_k, conn, provider)
    results = []
    docs: dict[str, dict[str, Any]] = {}
    for row in rows:
        doc = conn.execute("SELECT * FROM documents WHERE document_id = ?", (row["document_id"],)).fetchone()
        citations = get_citations_for_document(row["document_id"], conn)
        para_range = f"{row['paragraph_start']}-{row['paragraph_end']}"
        if row["native_range"]:
            para_range = f"{para_range} (native {row['native_range']})"
        item = {
            "chunk_id": row["chunk_id"],
            "doc_type": row["doc_type"],
            "document_title": doc["title"],
            "filename": doc["filename"],
            "section_path": row["section_path"],
            "paragraph_range": para_range,
            "chunk_type": row["chunk_type"],
            "text": row["text"],
            "source_quote": _source_quote(query, row["text"]),
            "citations": citations,
        }
        _assert_provenance(item)
        results.append(item)
        docs[row["document_id"]] = {"title": doc["title"], "filename": doc["filename"], "doc_type": doc["doc_type"]}
    if own_conn:
        conn.close()
    return {"query": query, "results": results, "documents": docs}


def get_citations_for_document(document_id: str, conn: sqlite3.Connection | None = None) -> list[dict[str, Any]]:
    own_conn = conn is None
    conn = conn or connect()
    rows = conn.execute(
        """
        SELECT citations.* FROM citations
        JOIN chunks ON chunks.chunk_id = citations.chunk_id
        WHERE chunks.document_id = ?
        ORDER BY citations.citation_text
        """,
        (document_id,),
    ).fetchall()
    if own_conn:
        conn.close()
    return [dict(r) for r in rows]


def validate_kb(conn: sqlite3.Connection | None = None) -> list[str]:
    own_conn = conn is None
    conn = conn or connect()
    warnings: list[str] = []
    dupes = conn.execute("SELECT content_hash, COUNT(*) c FROM chunks GROUP BY content_hash HAVING c > 1").fetchall()
    assert not dupes, "duplicate chunks by content_hash"
    bad_citations = conn.execute("SELECT COUNT(*) c FROM citations WHERE chunk_id IS NULL OR chunk_id = ''").fetchone()["c"]
    assert bad_citations == 0, "citation without chunk_id"
    for row in conn.execute("SELECT chunk_id, token_estimate FROM chunks").fetchall():
        if row["token_estimate"] < 50 or row["token_estimate"] > 1500:
            warnings.append(f"chunk {row['chunk_id']} has {row['token_estimate']} tokens")
    if own_conn:
        conn.close()
    return warnings


def _filters_sql(filters: Filters | None) -> tuple[str, list[str]]:
    if not filters:
        return "", []
    clauses: list[str] = []
    params: list[str] = []
    for key, value in filters.items():
        if key == "section_path":
            clauses.append("AND chunks.section_path LIKE ?")
            params.append(f"{value}%")
        elif key in {"doc_type", "document_id", "chunk_type"}:
            clauses.append(f"AND chunks.{key} = ?")
            params.append(value)
    return " ".join(clauses), params


def _source_quote(query: str, text: str) -> str:
    terms = {t.lower() for t in query.split() if len(t) > 2}
    ranked = []
    for sentence in sentences(text):
        score = sum(1 for term in terms if term in sentence.lower())
        ranked.append((score, sentence))
    ranked.sort(key=lambda item: item[0], reverse=True)
    selected = [sentence for score, sentence in ranked[:3] if score > 0] or [s for _, s in ranked[:1]]
    return " ".join(selected)


def _fts_query(query: str) -> str:
    terms = re.findall(r"[\wΑ-Ωα-ωΆΈΉΊΌΎΏάέήίόύώϊΐϋΰ]+", query, flags=re.UNICODE)
    return " OR ".join(f'"{term}"' for term in terms if len(term) > 1)


def _assert_provenance(item: dict[str, Any]) -> None:
    required = ["doc_type", "filename", "section_path", "paragraph_range", "source_quote"]
    missing = [key for key in required if not item.get(key)]
    assert not missing, f"result lacks provenance: {missing}"
