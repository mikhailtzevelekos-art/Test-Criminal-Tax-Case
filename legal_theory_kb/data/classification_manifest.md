# Legal Data Classification Manifest

This manifest records the corpus classification used for the current KB ingest.

## Ingested as `research`

- `Research/GRI-2021-31813.md`
- `Research/GRI-2024-44733.md`
- `Research/papagevrgioufor-2021.md`
- `Research/Διπλωματική εργασία Τα φορολογικά αδικήματα στο πλαίσιο της ποινικής δίκης (1).md`

## Ingested as `case_law`

- `Research/caselaw/*.md` — 30 Areios Pagos judgments on εικονικά τιμολόγια.
- `compiled_OCR/case_file_compiled.md` copied as `data/case_law/andrianakis_case_file_compiled.md` — compiled case-file bundle from OCR pages.

## Not Separately Ingested

- `normalized_OCR/*.md` and `raws_OCR/*.md` — page-level OCR files already represented in `compiled_OCR/case_file_compiled.md`; separately ingesting them would duplicate evidence.
- `Raws/*.HEIC` — image originals, not Markdown text sources for this KB ingest.
- `legal_theory_kb/tests/fixtures/*.md` — test fixtures only.
