# Data contracts

Three files, all UTF-8, all under the work directory.

## 1. `segments.jsonl` — produced by `segments`, never hand-edited

One JSON object per line:

| field | type | meaning |
|-|-|-|
| `seg_id` | string | stable id `s0001`…; the key every other file refers to |
| `page` | int | 1-based page number in the source PDF |
| `bbox` | [x0,y0,x1,y1] | PDF points, origin top-left — the evidence locator |
| `pages` | [int] | present only when the paragraph spans a page break |
| `spans_pages` | bool | true when a continuation was re-joined across pages |
| `section` | string | nearest preceding heading, `""` for front matter |
| `type` | string | `paragraph` \| `caption` \| `table_text` \| `algorithm` |
| `order` | int | reading-order index of the block on its page |
| `text` | string | source text with line breaks resolved |
| `n_chars`, `n_words`, `n_sent` | int | sizes, used by the length sanity check |
| `translate` | bool | false for author blocks and footnote URLs (kept verbatim) |

## 2. `translations.jsonl` — the only file the translator writes

```json
{"seg_id": "s0002", "zh": "……"}
```

Rules that the checker enforces, so follow them while translating:

1. **One line per translatable `seg_id`.** No extra ids, no duplicates.
2. **Numbers verbatim.** `80.5%` stays `80.5%`; don't convert `4.6%` to `4.6 percent`, don't
   round, don't drop a stray `0`.
3. **Citations in half-width brackets.** `[12]`, `[3-5]`, `(Author, 2020)`, `Author et al., 2020`.
   Full-width `（）` around a citation breaks machine reading and is reported as lost.
4. **Greek letters and units survive.** `α`, `β`, `σ²`, `%`, `nm`, `eV` are not words.
5. **Equation numbers survive.** `(5)` in the source must appear as `(5)`.
6. **Superscript footnote markers survive** as `^{1}`, exactly as they appear in the source.
7. **Locked terms.** Every term with `locked=1` must use its `zh` rendering in every segment whose
   source contains that term. The glossary is enforced, not suggested.
8. **No summary, no abridgement.** A shorter translation is fine if nothing factual is dropped; the
   length check flags ratios outside 0.18–1.6 but does not rewrite you.

## 3. `glossary.csv`

See `SKILL.md` → Glossary format. `locked=1` is the switch that turns a suggestion into a rule.

## Output files

| file | content |
|-|-|
| `bilingual.md` | per segment: `[seg_id] p<page> · bbox`, source quoted, translation below; sections in order |
| `result.json` | `segments[]`, `glossary[]`, `checks{}`, `issues[]`, `review_list[]`, `uncertainties[]`, `status` |
| `verify.json` | the raw check report (same numbers as `result.checks`) |
| `selftest.json` | fault-injection results for the verifier |

`status` is `success` only when every translatable segment is translated **and** no check failed;
`partial` when some are missing; `failed` when nothing was produced. A partial result names its
limits instead of hiding them.
