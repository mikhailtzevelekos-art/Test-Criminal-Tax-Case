from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


DocType = Literal["research", "case_law"]
ResearchChunkType = Literal[
    "abstract",
    "introduction",
    "framework",
    "analysis",
    "literature_review",
    "argument",
    "conclusion",
    "bibliography",
    "other",
]
CaseChunkType = Literal["facts", "holding", "reasoning", "disposition", "other"]
ChunkType = ResearchChunkType | CaseChunkType
CitationType = Literal["case", "statute", "article", "book", "report", "treaty", "regulation", "other"]


class Paragraph(BaseModel):
    para_no: int
    native_no: str | None = None
    text: str
    footnote_ids: list[str] = Field(default_factory=list)


class Section(BaseModel):
    section_id: str
    level: int
    heading_text: str
    section_path: str
    order: int
    paragraphs: list[Paragraph] = Field(default_factory=list)


class ParsedDocument(BaseModel):
    document_id: str
    doc_type: DocType
    filename: str
    title: str
    author: str | None = None
    year: int | None = None
    court: str | None = None
    case_number: str | None = None
    sections: list[Section] = Field(default_factory=list)
    footnotes: dict[str, str] = Field(default_factory=dict)


class Chunk(BaseModel):
    chunk_id: str
    document_id: str
    doc_type: DocType
    section_id: str
    section_path: str
    paragraph_start: int
    paragraph_end: int
    native_range: str | None = None
    text: str
    token_estimate: int
    footnote_ids: list[str] = Field(default_factory=list)
    content_hash: str
    chunk_type: ChunkType


class CitationModel(BaseModel):
    chunk_id: str
    source_location: str
    citation_text: str
    normalized_name: str
    citation_type: CitationType
    year: int | None = None
    target_document_id: str | None = None


SQL_DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
  document_id TEXT PRIMARY KEY,
  doc_type TEXT NOT NULL CHECK (doc_type IN ('research', 'case_law')),
  filename TEXT NOT NULL,
  title TEXT NOT NULL,
  author TEXT,
  year INTEGER,
  court TEXT,
  case_number TEXT
);

CREATE TABLE IF NOT EXISTS sections (
  section_id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
  level INTEGER NOT NULL,
  heading_text TEXT NOT NULL,
  section_path TEXT NOT NULL,
  section_order INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
  rowid INTEGER PRIMARY KEY AUTOINCREMENT,
  chunk_id TEXT UNIQUE NOT NULL,
  document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
  doc_type TEXT NOT NULL,
  section_id TEXT NOT NULL REFERENCES sections(section_id) ON DELETE CASCADE,
  section_path TEXT NOT NULL,
  paragraph_start INTEGER NOT NULL,
  paragraph_end INTEGER NOT NULL,
  native_range TEXT,
  text TEXT NOT NULL,
  token_estimate INTEGER NOT NULL,
  footnote_ids TEXT NOT NULL DEFAULT '[]',
  content_hash TEXT UNIQUE NOT NULL,
  chunk_type TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts
USING fts5(text, content='chunks', content_rowid='rowid');

CREATE TABLE IF NOT EXISTS citations (
  citation_id TEXT PRIMARY KEY,
  chunk_id TEXT NOT NULL REFERENCES chunks(chunk_id) ON DELETE CASCADE,
  source_location TEXT NOT NULL,
  citation_text TEXT NOT NULL,
  normalized_name TEXT NOT NULL,
  citation_type TEXT NOT NULL,
  year INTEGER,
  target_document_id TEXT REFERENCES documents(document_id)
);

CREATE TABLE IF NOT EXISTS chunk_citations (
  chunk_id TEXT NOT NULL REFERENCES chunks(chunk_id) ON DELETE CASCADE,
  citation_id TEXT NOT NULL REFERENCES citations(citation_id) ON DELETE CASCADE,
  PRIMARY KEY (chunk_id, citation_id)
);
"""

