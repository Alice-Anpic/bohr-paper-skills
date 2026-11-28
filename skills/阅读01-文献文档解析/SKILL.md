---
name: pdf-layout-reader
description: >
  Restore layout-faithful structure from scientific PDFs: column-correct reading order for
  single/two/multi-column papers, section hierarchy, table cell structure, display-equation
  reassembly with sub/superscripts, figure-text separation, and page-level evidence
  (page + bbox) for every emitted block. Use when a task needs the *structure* of a paper PDF
  (reading order, sections, tables, formulas, page/paragraph locators) rather than a plain text
  dump, and when results must be traceable back to a page region. Not an OCR tool: scanned
  pages without a text layer are reported as such, never guessed.
version: 1.1.0
license: MIT
---

# PDF layout reader

Reads a scientific PDF and returns one JSON document that keeps the *page geometry* attached to
every piece of text, so a later answer, translation or summary can cite `page 3, block p3-b7,
bbox [...]` instead of "somewhere in the paper".

## When to use

- The task asks for reading order, section structure, tables, formulas or page/paragraph
  locators from a paper.
- A plain `pdftotext`/`get_text` dump interleaves columns, drops inter-word spaces, fuses
  sub/superscripts into the baseline, or splits a single displayed equation into a dozen
  fragments. This skill exists for exactly those failures.
- Do **not** use it when you only need the raw characters and nothing about layout, or when the
  input is already structured (`.md`, `.html`, `.docx`).

## Invocation

Two entry points; prefer the case driver when the platform supplies `/input/case.json`.

```bash
# 1. case driver (recommended in evaluation harnesses)
python3 scripts/run_case.py --input /input --output /app/output

# 2. direct parse of one PDF
python3 scripts/pdf_layout_read.py --pdf paper.pdf --out out/ --render
```

`run_case.py` discovers the PDF(s) referenced by `/input/case.json` (or the single `*.pdf` in
`/input`), runs the parser, maps the result onto the case's `output_contract` fields, writes
`<output>/result.json`, then calls `verify_result.py` and exits non-zero if the self-check fails.

Both scripts need only **PyMuPDF** (`pymupdf`, also importable as `fitz`) on Python 3.9+.
No OCR engine, no ML model, no network. `--render` additionally writes per-page PNG overlays
that mark every block box and its reading-order index, for visual confirmation.

## Input and output

`result.json` (schema `pdf-layout-reader/result/v1`):

| field | meaning |
|-|-|
| `case_id` | from `case.json`, or the PDF basename |
| `status` | `success` \| `partial` \| `failed`, with `status_reason` |
| `input` | path, sha256, bytes, page count — lets a reviewer confirm the same file |
| `document` | page size, detected `layout` (single/two/multi-column), body font size, per-page column counts |
| `pages[]` | per page: `column_count`, `gutters[]` (the whitespace bands between columns), text x-range, blocks dropped as running header/footer, figure regions |
| `blocks[]` | the reading-order spine. Each has `id`, `page`, `type`, `order`, `bbox`, `text`, `line_boxes`, `font`, `size`, `bold`, `math_ratio` |
| `sections[]` | heading hierarchy: level, section number, title, page, `block_id`, bbox |
| `tables[]` | bbox, row/col counts, cell text with row/col ownership, detection method, fill ratio |
| `formulas[]` | label `(N)`, bbox, reassembled text, fragment count, math-font ratio |
| `evidence` | counts proving every unit carries a locator |
| `uncertainties[]` | page-scoped statements of what could **not** be read, with the reason |
| `change_log[]` | what changed and why |

`blocks[].type` is one of `title`, `heading`, `paragraph`, `caption`, `table_text`,
`figure_text`, `formula_fragment`, `algorithm`, `reference`.

Text conventions: inter-word spaces are rebuilt from glyph gaps (PDFs store no space
characters); ligatures are decomposed (`ﬁ` → `fi`); sub/superscripts become `_{…}` / `^{…}`;
a code point with no Unicode mapping becomes `⟨U+XXXX⟩` and is also listed in `uncertainties`.

## What it fixes, and why it is not a wrapper

| PDF reality | naive `get_text("text")` | this skill |
|-|-|-|
| no space glyphs | depends on the library's own heuristic | gaps measured per glyph against the font size, with a wider threshold for math fonts |
| two columns | left/right fragments adjacent in a line | page is cut into zones at full-width elements, then each zone is split at detected gutters; order is column-major inside a zone |
| running header/footer | repeated in the middle of the prose | detected by repetition across pages *and* edge band, then dropped and counted |
| one displayed equation | 5–20 separate blocks | math-font fragments clustered by proximity, chain cut at each right-margin `(N)` label, text rejoined |
| TeX sub/superscripts | flattened into the baseline | decided from the span's distance to the line baseline, adjacent runs of the same direction merged |
| vector figure labels | mixed into body text | blocks whose centre falls in an image/drawing cluster are typed `figure_text` |
| booktabs tables (horizontal rules only) | invisible | ruled-line strategy first, alignment strategy as a bounded fallback |
| scanned page | empty text, no warning | reported as `partial` + a per-page `no_text_layer` uncertainty |

The ordering logic is deliberately deterministic: no thresholds are tuned per document, so the
same input always produces the same output and a reviewer can re-run it.

## Limits — read before trusting a field

- **Scanned PDFs are out of scope.** A page with almost no text layer is flagged, not OCR'd.
  `status` becomes `partial` and each such page appears in `uncertainties`.
- **Formula text is a best-effort reassembly.** Fragment order follows the page baseline; the
  symbols are whatever the embedded TeX fonts map to Unicode. `⟨U+…⟩` markers mean the font had
  no mapping — MathML/LaTeX cannot be recovered from those glyphs. Treat `formulas[].text` as
  evidence of *which* equation sits *where*, not as a machine-readable formula.
- **Table cells come from a grid detector.** Merged cells and multi-level headers are only as
  good as the detected grid; `cell_fill_ratio` and `method` are reported so a low-confidence
  table is visible rather than silently wrong.
- **Reading order across a page break is not inferred.** Each page is ordered independently;
  cross-page paragraph continuation is left to the caller, which is why every block keeps its
  page number.
- CJK text works because ordering is geometric, but line-break conventions differ: a CJK line
  break needs no space, so text is kept verbatim rather than de-hyphenated.

## Failure handling

| symptom | response |
|-|-|
| `status: "failed"`, encrypted PDF | password is not guessed; the reason names encryption |
| `status: "partial"` + `no_text_layer` | report the page range that could not be read; do not fill in from context |
| `tables: []` but the page clearly has a table | the grid was not detected; use the `page_records[].figure_regions` bbox and the surrounding blocks as evidence instead |
| `unmapped_glyph` uncertainty | quote the formula with the marker visible rather than inventing the symbol |
| PyMuPDF import error | stop and report the missing dependency; no pure-python fallback is attempted |

Never repair a gap with plausible text. A missing page is reported as missing.

## Verification

```bash
python3 scripts/verify_result.py --result out/result.json [--pdf paper.pdf]
```

Checks: JSON parses; every block has a page and a 4-number bbox inside the page box; `order`
indices are dense and ascending; every section/table/formula references an existing block; page
records cover the analysed range; when `--pdf` is given, block count and page count are compared
against the source. Exit code 0 means the structure is self-consistent — not that the reading
order is scientifically right; use `--render` overlays for that.

## Minimal example

Input `input/case.json` (`{"case_id": "demo-01", "pdf": "paper.pdf"}`) → run
`python3 scripts/run_case.py --input input --output out` → `out/result.json` with
`case_id: "demo-01"`, `document.layout: "two_column"`, 40+ blocks each carrying
`page` and `bbox`, and `sections` beginning with the paper title. See
`examples/result.example.json` for a trimmed **illustrative** excerpt — it is a shape reference,
not the output of a specific paper.
