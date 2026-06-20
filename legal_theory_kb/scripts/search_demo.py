#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from legal_kb.retrieval import answer_context_pack


def main() -> int:
    if len(sys.argv) < 2:
        print('usage: python scripts/search_demo.py "<query>"')
        return 2
    pack = answer_context_pack(sys.argv[1])
    for idx, result in enumerate(pack["results"], start=1):
        print(f"\n[{idx}] {result['document_title']} ({result['doc_type']})")
        print(f"file: {result['filename']}")
        print(f"section: {result['section_path']}")
        print(f"paragraphs: {result['paragraph_range']}")
        print(f"quote: {result['source_quote']}")
        print(result["text"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
