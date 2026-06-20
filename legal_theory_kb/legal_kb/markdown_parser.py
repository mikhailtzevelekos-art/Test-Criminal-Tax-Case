from __future__ import annotations

import re
from pathlib import Path

from legal_kb.schema import DocType, Paragraph, ParsedDocument, Section
from legal_kb.utils import document_id_for_filename, estimate_tokens, stable_id


FOOTNOTE_DEF_RE = re.compile(r"^\[\^([^\]]+)\]:\s*(.*)$")
FOOTNOTE_REF_RE = re.compile(r"\[\^([^\]]+)\]")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
NATIVE_RE = re.compile(r"^\s*(?:\(?(\d{1,3})\)?[.)]|([Α-ΩA-Z])\)|(?:Σκέψη|σκέψη)\s+(\d{1,3}))\s+")


def parse_corpus(research_dir: Path, case_law_dir: Path) -> list[ParsedDocument]:
    docs: list[ParsedDocument] = []
    for path in sorted(research_dir.glob("*.md")):
        docs.append(parse_markdown_file(path, "research"))
    for path in sorted(case_law_dir.glob("*.md")):
        docs.append(parse_markdown_file(path, "case_law"))
    return docs


def parse_markdown_file(path: Path, doc_type: DocType) -> ParsedDocument:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    footnotes = _extract_footnotes(lines)
    body_lines = _strip_footnote_defs(lines)
    document_id = document_id_for_filename(path.name)
    title = _title(body_lines, path)
    meta = _metadata(body_lines, doc_type)

    sections: list[Section] = []
    stack: list[tuple[int, str]] = []
    current: Section | None = None
    paragraph_buffer: list[str] = []
    para_no = 0
    order = 0

    def flush_para() -> None:
        nonlocal paragraph_buffer, para_no, current
        if current is None or not paragraph_buffer:
            paragraph_buffer = []
            return
        raw = " ".join(p.strip() for p in paragraph_buffer if p.strip()).strip()
        paragraph_buffer = []
        if not raw:
            return
        if _is_page_marker(raw):
            return
        for text in _split_long_paragraph(raw):
            para_no += 1
            native_no = _native_no(text) if doc_type == "case_law" else None
            refs = FOOTNOTE_REF_RE.findall(text)
            current.paragraphs.append(Paragraph(para_no=para_no, native_no=native_no, text=text, footnote_ids=refs))

    def start_section(level: int, heading: str) -> None:
        nonlocal current, order
        flush_para()
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, heading))
        order += 1
        section_path = " > ".join(item[1] for item in stack)
        current = Section(
            section_id=stable_id(document_id, order, heading),
            level=level,
            heading_text=heading,
            section_path=section_path,
            order=order,
            paragraphs=[],
        )
        sections.append(current)

    start_section(1, title)
    for line in body_lines:
        match = HEADING_RE.match(line)
        if match:
            if len(match.group(1)) == 1 and match.group(2).strip() == title:
                continue
            start_section(len(match.group(1)), match.group(2).strip())
            continue
        if current and current.heading_text == title and _is_title_page_metadata(line):
            continue
        if not line.strip():
            flush_para()
            continue
        paragraph_buffer.append(line)
    flush_para()

    return ParsedDocument(
        document_id=document_id,
        doc_type=doc_type,
        filename=path.name,
        title=title,
        author=meta.get("author"),
        year=meta.get("year"),
        court=meta.get("court"),
        case_number=meta.get("case_number"),
        sections=sections,
        footnotes=footnotes,
    )


def _title(lines: list[str], path: Path) -> str:
    for line in lines:
        match = re.match(r"^#\s+(.+)$", line)
        if match:
            return match.group(1).strip()
    return path.stem


def _metadata(lines: list[str], doc_type: DocType) -> dict[str, object]:
    head = "\n".join(lines[:30])
    meta: dict[str, object] = {"author": None, "year": None, "court": None, "case_number": None}
    year = re.search(r"\b(19|20)\d{2}\b", head)
    if year:
        meta["year"] = int(year.group(0))
    author = re.search(r"(?:Author|Συγγραφέας|της|του)\s*[:\-]?\s*([A-ZΑ-Ω][^\n]{3,80})", head)
    if author:
        meta["author"] = author.group(1).strip()
    if doc_type == "case_law":
        court = re.search(r"(ΤΟ ΔΙΚΑΣΤΗΡΙΟ ΤΟΥ ΑΡΕΙΟΥ ΠΑΓΟΥ|ΑΡΕΙΟΣ ΠΑΓΟΣ|Areios Pagos)", head, re.I)
        case_number = re.search(r"(?:Αριθμός|Απόφαση)\s+(\d+\s*/\s*\d{4})", head)
        meta["court"] = court.group(1) if court else None
        meta["case_number"] = case_number.group(1).replace(" ", "") if case_number else None
    return meta


def _extract_footnotes(lines: list[str]) -> dict[str, str]:
    footnotes: dict[str, str] = {}
    current: str | None = None
    for line in lines:
        match = FOOTNOTE_DEF_RE.match(line)
        if match:
            current = match.group(1)
            footnotes[current] = match.group(2).strip()
            continue
        if current and (line.startswith("    ") or line.startswith("\t")):
            footnotes[current] += " " + line.strip()
        elif line.strip():
            current = None
    return footnotes


def _strip_footnote_defs(lines: list[str]) -> list[str]:
    stripped: list[str] = []
    skipping = False
    for line in lines:
        if FOOTNOTE_DEF_RE.match(line):
            skipping = True
            continue
        if skipping and (line.startswith("    ") or line.startswith("\t")):
            continue
        skipping = False
        stripped.append(line)
    return stripped


def _native_no(text: str) -> str | None:
    match = NATIVE_RE.match(text)
    if not match:
        return None
    return next(group for group in match.groups() if group)


def _is_title_page_metadata(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if re.match(r"^(?:Author|Συγγραφέας|Date|Ημερομηνία|Court|Δικαστήριο)\s*[:\-]", stripped, re.I):
        return True
    return bool(re.fullmatch(r"(?:19|20)\d{2}", stripped))


def _is_page_marker(text: str) -> bool:
    return bool(re.fullmatch(r"\[\d{1,4}\]", text.strip()))


def _split_long_paragraph(text: str, max_tokens: int = 850) -> list[str]:
    if estimate_tokens(text) <= max_tokens:
        return [text]
    sentences = re.split(r"(?<=[.!?;;。])\s+", text)
    chunks: list[str] = []
    current: list[str] = []
    current_tokens = 0
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        sentence_tokens = estimate_tokens(sentence)
        if current and current_tokens + sentence_tokens > max_tokens:
            chunks.append(" ".join(current))
            current = []
            current_tokens = 0
        if sentence_tokens > max_tokens:
            chunks.extend(_split_by_words(sentence, max_tokens))
            continue
        current.append(sentence)
        current_tokens += sentence_tokens
    if current:
        chunks.append(" ".join(current))
    return chunks or [text]


def _split_by_words(text: str, max_tokens: int) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    current_tokens = 0
    for word in text.split():
        word_tokens = estimate_tokens(word)
        if current and current_tokens + word_tokens > max_tokens:
            parts.append(" ".join(current))
            current = []
            current_tokens = 0
        current.append(word)
        current_tokens += word_tokens
    if current:
        parts.append(" ".join(current))
    return parts
