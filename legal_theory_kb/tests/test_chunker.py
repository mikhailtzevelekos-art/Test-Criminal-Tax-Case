from __future__ import annotations

from pathlib import Path

from legal_kb.chunker import chunk_document, chunk_documents
from legal_kb.markdown_parser import parse_markdown_file


FIXTURES = Path(__file__).parent / "fixtures"


def test_chunks_never_cross_headings_and_attach_footnotes() -> None:
    doc = parse_markdown_file(FIXTURES / "english_research.md", "research")
    chunks = chunk_document(doc)
    intro_chunk = next(chunk for chunk in chunks if chunk.section_path.endswith("Introduction"))
    analysis_chunk = next(chunk for chunk in chunks if chunk.section_path.endswith("Analysis"))
    assert intro_chunk.section_id != analysis_chunk.section_id
    assert "[Footnotes]" in intro_chunk.text
    assert "Smith v. Revenue" in intro_chunk.text
    assert intro_chunk.footnote_ids == ["1"]
    assert intro_chunk.chunk_type == "introduction"


def test_case_chunk_type_and_native_range() -> None:
    doc = parse_markdown_file(FIXTURES / "case_law.md", "case_law")
    chunks = chunk_document(doc)
    reasoning = next(chunk for chunk in chunks if "ΣΚΕΦΘΗΚΕ" in chunk.section_path)
    assert reasoning.chunk_type == "reasoning"
    assert reasoning.native_range == "1-2"
    assert reasoning.chunk_type not in {"analysis", "argument", "literature_review"}


def test_dedup_skips_exact_duplicate_chunks() -> None:
    doc = parse_markdown_file(FIXTURES / "english_research.md", "research")
    chunks = chunk_documents([doc, doc])
    hashes = [chunk.content_hash for chunk in chunks]
    assert len(hashes) == len(set(hashes))

