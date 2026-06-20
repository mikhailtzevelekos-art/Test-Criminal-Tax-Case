from __future__ import annotations

import json
import re
from pathlib import Path

from legal_kb.db import insert_citation
from legal_kb.schema import CitationModel
from legal_kb.utils import stable_id


CITATION_PATTERNS: list[tuple[str, str]] = [
    (r"\b[A-Z][A-Za-z]+ v\. [A-Z][A-Za-z]+(?: \(\d{4}\))?", "case"),
    (r"\b[A-ZΑ-Ω][^,\n]{2,60}\s+κατά\s+[A-ZΑ-Ω][^,\n]{2,60}", "case"),
    (r"\b(?:ΑΠ|ΣτΕ|Areios Pagos)\s*\d+/\d{4}\b", "case"),
    (r"\b(?:άρθρο|αρθ\.|art\.)\s*\d+[A-Za-zΑ-Ωα-ω]*(?:\s*(?:παρ\.|§)\s*\d+)?", "statute"),
    (r"\bν\.\s*\d+/\d{4}\b", "statute"),
    (r"\bRegulation\s+\(?[A-Z]{2}\)?\s*\d+/\d{4}\b", "regulation"),
    (r"\([A-ZΑ-Ω][^)]{3,80},\s*(?:19|20)\d{2}\)", "article"),
]


def extract_citations_for_chunk(chunk: dict, case_documents: dict[str, str]) -> list[CitationModel]:
    citations: list[CitationModel] = []
    location = f"{chunk['section_path']} ¶{chunk['paragraph_start']}-{chunk['paragraph_end']}"
    for pattern, citation_type in CITATION_PATTERNS:
        for match in re.finditer(pattern, chunk["text"]):
            citation_text = match.group(0).strip()
            year_match = re.search(r"\b(19|20)\d{2}\b", citation_text)
            normalized = normalize_citation(citation_text)
            target = case_documents.get(normalized) if citation_type == "case" else None
            citations.append(
                CitationModel(
                    chunk_id=chunk["chunk_id"],
                    source_location=location,
                    citation_text=citation_text,
                    normalized_name=normalized,
                    citation_type=citation_type,
                    year=int(year_match.group(0)) if year_match else None,
                    target_document_id=target,
                )
            )
    return _dedupe(citations)


def extract_citations(conn) -> int:
    case_documents = _case_document_index(conn)
    total = 0
    for chunk in conn.execute("SELECT * FROM chunks").fetchall():
        citations = extract_citations_for_chunk(dict(chunk), case_documents)
        for citation in citations:
            citation_id = stable_id(citation.chunk_id, citation.citation_text, citation.source_location)
            insert_citation(conn, citation_id, citation)
            total += 1
    conn.commit()
    return total


def normalize_citation(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip(" .;,")


def llm_residue_stub(raw_output: str, error_log: Path) -> list[CitationModel]:
    try:
        payload = json.loads(raw_output)
        return [CitationModel.model_validate(item) for item in payload]
    except Exception as exc:
        error_log.parent.mkdir(parents=True, exist_ok=True)
        with error_log.open("a", encoding="utf-8") as f:
            f.write(f"{exc}\n{raw_output}\n\n")
        return []


def _case_document_index(conn) -> dict[str, str]:
    index = {}
    for row in conn.execute("SELECT document_id, title, case_number FROM documents WHERE doc_type = 'case_law'"):
        for value in [row["title"], row["case_number"]]:
            if value:
                index[normalize_citation(value)] = row["document_id"]
    return index


def _dedupe(citations: list[CitationModel]) -> list[CitationModel]:
    seen = set()
    out = []
    for citation in citations:
        key = (citation.chunk_id, citation.citation_text, citation.source_location)
        if key not in seen:
            seen.add(key)
            out.append(citation)
    return out

