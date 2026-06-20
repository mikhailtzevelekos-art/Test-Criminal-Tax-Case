# Legal Theory KB

`legal_theory_kb` builds a citation-grounded retrieval system over Markdown legal sources.
It ingests two document types:

- `data/research/`: academic and theoretical papers.
- `data/case_law/`: judgments and decisions.

Every retrieved chunk carries provenance: document type, filename, section path, paragraph
range, and a short source quote.

## Not In V1

This version does not implement proposition extraction, argument relation graphs, a human
review queue, a vector database, or a RAG framework. Phase-2 files contain stubs only.

## Setup

```bash
pip install -r requirements.txt
```

## Add Sources

Drop Markdown files into:

```text
data/research/
data/case_law/
```

Files in `research` are parsed with academic chunk labels and footnote attachment. Files in
`case_law` are treated as authorities; native numbering is preserved when present.

## Build

```bash
python scripts/ingest_papers.py
python scripts/build_embeddings.py
python scripts/search_demo.py "εικονικά τιμολόγια"
pytest -q
```

The database and vectors are written to `data/processed/`:

- `kb.sqlite`
- `embeddings.npy`
- `chunk_ids.json`

## Schema

Core tables are `documents`, `sections`, `chunks`, `chunks_fts`, `citations`, and
`chunk_citations`. SQLite FTS5 backs keyword search. Vectors are stored outside SQLite as
a float32 NumPy matrix.

## Retrieval

Use `legal_kb.retrieval.answer_context_pack(query)` to produce an LLM-ready context pack.
The pack labels each result as `research` or `case_law`, so downstream prompts can separate
academic claims from authorities.

