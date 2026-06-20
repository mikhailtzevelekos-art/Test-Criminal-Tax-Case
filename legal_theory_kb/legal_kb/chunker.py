from __future__ import annotations

import logging
import re

from legal_kb import config
from legal_kb.schema import Chunk, ParsedDocument, Paragraph
from legal_kb.utils import estimate_tokens, stable_id, sha1_text


LOG = logging.getLogger(__name__)


def chunk_document(doc: ParsedDocument, seen_hashes: set[str] | None = None) -> list[Chunk]:
    seen_hashes = seen_hashes if seen_hashes is not None else set()
    chunks: list[Chunk] = []
    ordinal = 0
    for section in doc.sections:
        paras = section.paragraphs
        if not paras:
            continue
        start = 0
        while start < len(paras):
            selected: list[Paragraph] = []
            tokens = 0
            idx = start
            while idx < len(paras):
                next_tokens = estimate_tokens(paras[idx].text)
                if selected and tokens + next_tokens > config.MAX_TOKENS:
                    break
                selected.append(paras[idx])
                tokens += next_tokens
                idx += 1
                if tokens >= config.MIN_TOKENS:
                    break
            if not selected:
                selected = [paras[start]]
                idx = start + 1
            ordinal += 1
            text, footnote_ids = _chunk_text(doc, selected)
            content_hash = sha1_text(text)
            if content_hash in seen_hashes:
                LOG.info("Skipping duplicate chunk in %s: %s", doc.filename, content_hash)
            else:
                seen_hashes.add(content_hash)
                native_range = _native_range(selected)
                chunk = Chunk(
                    chunk_id=stable_id(doc.document_id, ordinal, content_hash),
                    document_id=doc.document_id,
                    doc_type=doc.doc_type,
                    section_id=section.section_id,
                    section_path=section.section_path,
                    paragraph_start=selected[0].para_no,
                    paragraph_end=selected[-1].para_no,
                    native_range=native_range,
                    text=text,
                    token_estimate=estimate_tokens(text),
                    footnote_ids=footnote_ids,
                    content_hash=content_hash,
                    chunk_type=_chunk_type(doc.doc_type, section.heading_text, section.section_path, ordinal),
                )
                chunks.append(chunk)
            if idx >= len(paras):
                break
            start = _overlap_start(paras, start, idx)
    return chunks


def chunk_documents(docs: list[ParsedDocument]) -> list[Chunk]:
    seen: set[str] = set()
    chunks: list[Chunk] = []
    for doc in docs:
        chunks.extend(chunk_document(doc, seen))
    return chunks


def _chunk_text(doc: ParsedDocument, paragraphs: list[Paragraph]) -> tuple[str, list[str]]:
    footnote_ids: list[str] = []
    body = "\n\n".join(p.text for p in paragraphs)
    if doc.doc_type == "research":
        for para in paragraphs:
            for footnote_id in para.footnote_ids:
                if footnote_id in doc.footnotes and footnote_id not in footnote_ids:
                    footnote_ids.append(footnote_id)
        if footnote_ids:
            notes = "\n".join(f"[^{fid}]: {doc.footnotes[fid]}" for fid in footnote_ids)
            body = f"{body}\n\n[Footnotes]\n{notes}"
    return body, footnote_ids


def _overlap_start(paras: list[Paragraph], start: int, idx: int) -> int:
    target = config.OVERLAP_TOKENS
    total = 0
    pos = idx - 1
    while pos > start:
        total += estimate_tokens(paras[pos].text)
        if total >= target:
            return pos
        pos -= 1
    return idx


def _native_range(paragraphs: list[Paragraph]) -> str | None:
    native = [p.native_no for p in paragraphs if p.native_no]
    if not native:
        return None
    return native[0] if len(native) == 1 else f"{native[0]}-{native[-1]}"


def _chunk_type(doc_type: str, heading: str, path: str, ordinal: int) -> str:
    hay = f"{heading} {path}".lower()
    if doc_type == "case_law":
        if re.search(r"πραγματ|facts?", hay):
            return "facts"
        if re.search(r"διατακ|για τους λογους|holding|held", hay):
            return "disposition"
        if re.search(r"σκεφ|reason", hay):
            return "reasoning"
        return "reasoning" if ordinal > 1 else "other"
    if "abstract" in hay or "περίληψη" in hay:
        return "abstract"
    if "intro" in hay or "εισαγω" in hay:
        return "introduction"
    if "framework" in hay or "θεωρη" in hay:
        return "framework"
    if "literature" in hay or "βιβλιογραφ" in hay:
        return "literature_review"
    if "conclu" in hay or "συμπερ" in hay:
        return "conclusion"
    if "bibliograph" in hay or "references" in hay:
        return "bibliography"
    if "argument" in hay or "analysis" in hay or "ανάλ" in hay:
        return "analysis"
    return "other"

