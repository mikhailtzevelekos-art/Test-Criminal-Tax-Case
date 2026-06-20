from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from legal_kb import config
from legal_kb.schema import Chunk, CitationModel, ParsedDocument, SQL_DDL, Section


def connect(path: Path | None = None) -> sqlite3.Connection:
    db_path = path or config.DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SQL_DDL)
    conn.commit()


def clear_db(conn: sqlite3.Connection) -> None:
    for table in ["chunk_citations", "citations", "chunks_fts", "chunks", "sections", "documents"]:
        conn.execute(f"DELETE FROM {table}")
    conn.commit()


def upsert_document(conn: sqlite3.Connection, doc: ParsedDocument) -> None:
    conn.execute(
        """
        INSERT INTO documents(document_id, doc_type, filename, title, author, year, court, case_number)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(document_id) DO UPDATE SET
          doc_type=excluded.doc_type, filename=excluded.filename, title=excluded.title,
          author=excluded.author, year=excluded.year, court=excluded.court,
          case_number=excluded.case_number
        """,
        (doc.document_id, doc.doc_type, doc.filename, doc.title, doc.author, doc.year, doc.court, doc.case_number),
    )


def upsert_section(conn: sqlite3.Connection, document_id: str, section: Section) -> None:
    conn.execute(
        """
        INSERT INTO sections(section_id, document_id, level, heading_text, section_path, section_order)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(section_id) DO UPDATE SET
          level=excluded.level, heading_text=excluded.heading_text,
          section_path=excluded.section_path, section_order=excluded.section_order
        """,
        (section.section_id, document_id, section.level, section.heading_text, section.section_path, section.order),
    )


def upsert_chunk(conn: sqlite3.Connection, chunk: Chunk) -> bool:
    cur = conn.execute("SELECT 1 FROM chunks WHERE content_hash = ?", (chunk.content_hash,))
    if cur.fetchone():
        return False
    conn.execute(
        """
        INSERT INTO chunks(chunk_id, document_id, doc_type, section_id, section_path,
          paragraph_start, paragraph_end, native_range, text, token_estimate, footnote_ids,
          content_hash, chunk_type)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            chunk.chunk_id,
            chunk.document_id,
            chunk.doc_type,
            chunk.section_id,
            chunk.section_path,
            chunk.paragraph_start,
            chunk.paragraph_end,
            chunk.native_range,
            chunk.text,
            chunk.token_estimate,
            json.dumps(chunk.footnote_ids, ensure_ascii=False),
            chunk.content_hash,
            chunk.chunk_type,
        ),
    )
    rowid = conn.execute("SELECT rowid FROM chunks WHERE chunk_id = ?", (chunk.chunk_id,)).fetchone()["rowid"]
    conn.execute("INSERT INTO chunks_fts(rowid, text) VALUES (?, ?)", (rowid, chunk.text))
    return True


def insert_citation(conn: sqlite3.Connection, citation_id: str, citation: CitationModel) -> None:
    assert citation.chunk_id, "citation missing chunk_id"
    conn.execute(
        """
        INSERT OR IGNORE INTO citations(citation_id, chunk_id, source_location, citation_text,
          normalized_name, citation_type, year, target_document_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            citation_id,
            citation.chunk_id,
            citation.source_location,
            citation.citation_text,
            citation.normalized_name,
            citation.citation_type,
            citation.year,
            citation.target_document_id,
        ),
    )
    conn.execute(
        "INSERT OR IGNORE INTO chunk_citations(chunk_id, citation_id) VALUES (?, ?)",
        (citation.chunk_id, citation_id),
    )


def ingest_documents(conn: sqlite3.Connection, docs: list[ParsedDocument], chunks: list[Chunk]) -> None:
    for doc in docs:
        upsert_document(conn, doc)
        for section in doc.sections:
            upsert_section(conn, doc.document_id, section)
    for chunk in chunks:
        upsert_chunk(conn, chunk)
    conn.commit()
