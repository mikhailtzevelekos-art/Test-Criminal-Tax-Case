from __future__ import annotations

from pathlib import Path

from legal_kb import config
from legal_kb.chunker import chunk_documents
from legal_kb.db import connect, ingest_documents, init_db
from legal_kb.embeddings import LocalHashEmbeddingProvider, save_embeddings
from legal_kb.markdown_parser import parse_markdown_file
from legal_kb.retrieval import answer_context_pack, hybrid_search, keyword_search, vector_search


FIXTURES = Path(__file__).parent / "fixtures"


def build_fixture_kb(tmp_path, monkeypatch):
    docs = [
        parse_markdown_file(FIXTURES / "english_research.md", "research"),
        parse_markdown_file(FIXTURES / "greek_research.md", "research"),
        parse_markdown_file(FIXTURES / "case_law.md", "case_law"),
    ]
    chunks = chunk_documents(docs)
    conn = connect(tmp_path / "kb.sqlite")
    init_db(conn)
    ingest_documents(conn, docs, chunks)
    provider = LocalHashEmbeddingProvider()
    save_embeddings([c.chunk_id for c in chunks], provider.embed_texts([c.text for c in chunks]), tmp_path)
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    return conn, provider


def test_keyword_vector_and_rrf_with_provenance(tmp_path, monkeypatch) -> None:
    conn, provider = build_fixture_kb(tmp_path, monkeypatch)
    assert keyword_search("legitimate", {}, 5, conn)
    assert vector_search("legitimate expectations", {}, 5, conn, provider)
    fused = hybrid_search("legitimate expectations", {}, 5, conn, provider)
    assert fused
    pack = answer_context_pack("legitimate expectations", 3, {}, conn, provider)
    result = pack["results"][0]
    assert result["doc_type"]
    assert result["filename"]
    assert result["section_path"]
    assert result["paragraph_range"]
    assert result["source_quote"]


def test_filters_narrow_by_doc_type(tmp_path, monkeypatch) -> None:
    conn, provider = build_fixture_kb(tmp_path, monkeypatch)
    pack = answer_context_pack("εικονικά φορολογικά στοιχεία", 5, {"doc_type": "case_law"}, conn, provider)
    assert pack["results"]
    assert {result["doc_type"] for result in pack["results"]} == {"case_law"}

