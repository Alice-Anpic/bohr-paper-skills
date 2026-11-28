---
name: translate-kit
description: >
  Paragraph-aligned, glossary-locked, verifiable translation of scientific PDFs. Segments a paper
  with column-correct reading order, pulls a term-glossary candidate list, enforces one rendering
  per locked term across the whole document, checks every translation against its source for lost
  numbers, citations, units, Greek symbols and equation numbers, and emits a bilingual table whose
  every row points back to a page and bbox. Use when a task needs a paper translated into Chinese
  (or any target language) with traceable terminology, per-paragraph source mapping and a review
  list of what a machine cannot prove. Not a general-purpose MT wrapper: it fixes the structure and
  the verification around a translator, it does not translate by itself.
version: 1.0.0
license: MIT
---

# translate-kit

Most "translate this paper" pipelines read the PDF as a text dump and hand the whole thing to a
model. That loses the column order, fuses table cells into prose, and leaves nothing to check the
output against. This skill keeps the geometry: every segment carries `seg_id`, `page` and `bbox`,
so a reviewer can click back to the exact paragraph, and every factual element that must survive
translation is machine-checked rather than hoped for.

## When to use

- A paper (or a bounded page range) must be translated paragraph by paragraph with terminology
  held constant and each paragraph traceable to the source.
- You need a bilingual table, not a translated blob.
- You need a review list saying which segments lost a number, a citation or a symbol.
- Not for: translating DOCX/HTML (already structured), or OCR of scanned pages — pages without a
  text layer are reported, never guessed.

## Invocation

```bash
# 1. segment the paper (column-aware; page range optional)
python3 scripts/translate_kit.py segments --pdf paper.pdf --out work/ --pages 1-3

# 2. glossary candidates, then a human/agent fills zh and sets locked=1
python3 scripts/translate_kit.py glossary-init --segments work/segments.jsonl \
        --out work/glossary.csv --min-count 2

# 3. the agent writes one JSON line per segment (see references/contract.md)
#    {"seg_id": "s0001", "zh": "..."}  ->  work/translations.jsonl

# 4. verify, self-test the verifier, assemble
python3 scripts/translate_kit.py check    --segments work/segments.jsonl \
        --glossary work/glossary.csv --translations work/translations.jsonl
python3 scripts/translate_kit.py selftest --segments work/segments.jsonl \
        --glossary work/glossary.csv --translations work/translations.jsonl
python3 scripts/translate_kit.py assemble --segments work/segments.jsonl \
        --glossary work/glossary.csv --translations work/translations.jsonl \
        --out work/bilingual.md --result work/result.json --case-id <case>
```

Only dependency: **PyMuPDF** (`pymupdf`, importable as `fitz`), Python 3.9+. No network, no OCR.
The translation step itself is the agent's job and is the only non-deterministic part.

## Why the segmentation is the hard part

| PDF reality | what a naive reader does | what this does |
|-|-|-|
| no space glyphs | concatenates spans | rebuilds inter-word spaces from glyph gaps |
| two columns | interleaves the columns | zones at full-width elements, then gutter detection, then column-major order |
| `apply-\ning` | keeps `apply- ing` | joins a soft hyphen **only when the joined spelling occurs elsewhere in the document** |
| `left-to-\nright` | becomes `left-toright` | token already contains a hyphen → compound, hyphen kept |
| paragraph split across a page or column | two half-paragraphs | re-joined when the first half stops mid-sentence; `spans_pages: true` records it |
| figure label soup (`E_{1}`, `[SEP]`) | translated as text | dropped as non-prose and counted in `dropped_fragments` |
| author block, footnote URLs | translated | marked `translatable: false`, kept verbatim, excluded from coverage |

When the hyphen resolution is genuinely ambiguous (no in-document evidence either way) the hyphen
is **kept**, e.g. `representa-tion`. Both halves stay literal; nothing is invented.

## Verification — what `check` proves

Per translatable segment, against its own source text:

| check | rule |
|-|-|
| coverage | every translatable `seg_id` has a non-empty translation |
| numbers | the multiset of numeric tokens in the translation equals the source's (`number_lost`, `number_invented`) |
| citations | every `[12]`, `[3-5]`, `(Author, 2020)`, `Author et al., 2020` survives |
| symbols | every Greek letter in the source appears in the translation |
| units | multi-character units and `%`/`‰` survive |
| equation numbers | parenthesised `(N)` labels are not dropped |
| glossary | for every **locked** term present in the source, the locked Chinese rendering is present |
| length | `target/source` character ratio inside 0.18–1.6 for prose segments |

`selftest` measures the verifier itself: it injects a lost number, a dropped citation and a
swapped term rendering into a copy in memory and reports how many the checks catch. A verifier that
never fails proves nothing, so the number is reported as evidence.

**What verification does not prove:** that the prose reads well, that the chosen term is the best
one for the field, or that a sentence was not mistranslated in a way that preserves all surface
tokens. Those stay on the human review list — `result.json` states this as an uncertainty instead
of implying the translation is certified.

## Glossary format

`glossary.csv` — UTF-8, header required:

| column | meaning |
|-|-|
| `term` | source-language term, matched whole-token (case-insensitive unless all-caps or Greek) |
| `zh` | the one approved rendering; empty means "not decided yet" |
| `locked` | `1` = enforced across every segment; `0` = candidate only |
| `count`, `pages` | where it came from (informational) |
| `note` | why this rendering, or a usage caveat |

Two terms may share one rendering when they are morphological variants (`pre-training` /
`pre-trained` → 预训练); anything else sharing a rendering is reported as a `collision`, because two
different source terms collapsing into one Chinese word is a terminology bug, not a style choice.

## Failure handling

| symptom | response |
|-|-|
| scanned page, no text layer | segmenter reports it; those pages yield no segments, and `status` stays honest |
| translation missing for a segment | `missing_translation` issue, `status: partial`, listed in `review_list` |
| glossary term occurs but rendering absent | `violation` with `seg_id`, `page`, term and expected rendering |
| citation kept in full-width parentheses | shows up as `author_year_citation_lost` — the rule is half-width brackets, so citations stay machine-readable |
| a segment is a figure label | dropped as non-prose; the count is in the run summary, not hidden |

Never fill a missing segment with a guess: an untranslated segment is reported, so a reviewer can
translate it, rather than silently substituted.

## Minimal example (illustrative, not a formal case result)

`segments.jsonl` line:

```json
{"seg_id":"s0002","page":1,"bbox":[89.0,130.8,492.7,423.2],"section":"","text":"BERT is conceptually simple ...","translate":true}
```

`translations.jsonl` line:

```json
{"seg_id":"s0002","zh":"BERT 在概念上简单，在实证上有力。…… 80.5%（绝对提升 7.7% 个百分点）……"}
```

`assemble` then writes a `bilingual.md` row per segment (`[s0002] p1 · bbox [...]`, source quoted,
translation below) plus `result.json` carrying `segments[]`, `glossary[]`, `checks{}`, `issues[]`,
`review_list[]` and `uncertainties[]`. See `examples/` for the exact shapes — they are marked as
examples and are not the output of any evaluation case.
