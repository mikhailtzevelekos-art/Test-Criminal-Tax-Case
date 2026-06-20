from __future__ import annotations

from pathlib import Path

from legal_kb.markdown_parser import parse_markdown_file


FIXTURES = Path(__file__).parent / "fixtures"


def test_research_heading_paths_and_footnotes() -> None:
    doc = parse_markdown_file(FIXTURES / "english_research.md", "research")
    paths = [section.section_path for section in doc.sections]
    assert "Legitimate Expectations and Tax Procedure > Introduction" in paths
    intro = next(section for section in doc.sections if section.heading_text == "Introduction")
    assert intro.paragraphs[0].para_no == 1
    assert intro.paragraphs[0].footnote_ids == ["1"]
    assert doc.footnotes["1"].startswith("See Smith")
    assert doc.author == "Jane Scholar"
    assert doc.year == 2021


def test_case_law_native_numbering_and_metadata() -> None:
    doc = parse_markdown_file(FIXTURES / "case_law.md", "case_law")
    paras = [p for s in doc.sections for p in s.paragraphs]
    assert [p.native_no for p in paras if p.native_no] == ["1", "2"]
    assert doc.doc_type == "case_law"
    assert doc.case_number == "1/2024"
    assert doc.court == "ΤΟ ΔΙΚΑΣΤΗΡΙΟ ΤΟΥ ΑΡΕΙΟΥ ΠΑΓΟΥ"

