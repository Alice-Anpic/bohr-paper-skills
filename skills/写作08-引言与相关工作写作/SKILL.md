---
name: related-work-synth
description: >
  Evidence-first analysis and drafting support for introduction / related-work sections. Binds every
  citation to the sentence that uses it and to the cited work's title, groups the cited works into
  research routes from shared title terms (not from impression), checks whether a stated research gap
  is preceded by cited literature, flags generic "much attention" filler, detects the one-paper-per-
  sentence chain that looks like a review but contains no comparison, and requires contribution
  statements to carry a figure/table/section anchor. Emits a route-by-route outline with the evidence
  per work. Use when related work must be grouped and compared rather than summarised.
version: 1.0.0
license: MIT
---

# related-work-synth

The failure this addresses is specific: a related-work section that reads like a literature list —
one sentence per paper, each summarising, no comparison, a "however, no prior work…" bolted on at the
end. It passes a spell check and fails a reviewer. Nothing here writes prose for you; it builds the
evidence table that makes grouping and gap derivation decidable, then reports where they are missing.

## When to use

- Writing or revising an introduction / related-work section.
- Suspect the section is a per-paper summary chain.
- Need to show a research gap is derived from cited work, not asserted.
- Need contributions to point at the figure/table/section that proves them.

Not for: judging whether your paraphrase of a cited paper is faithful (needs that paper's text).

## Invocation

```bash
python3 scripts/related_synth.py matrix --section related.md --bib refs.bib --out matrix.json
python3 scripts/related_synth.py audit  --section related.md --bib refs.bib --out audit.json
python3 scripts/related_synth.py report --section related.md --bib refs.bib --out report.json
# or emit the Markdown outline directly:
python3 scripts/related_synth.py report --section related.md --bib refs.bib --out outline.md
```

Standard library only. Citation styles: numeric `[12]` / `[3-5]` and key `\cite{...}`.

## How grouping is decided

Route words are **title words shared by at least two cited works**. Each work joins the route word it
shares with the most works (ties alphabetical); works with no shared word are reported as
`__ungrouped__` instead of being forced into a route. Every group carries `shared_words` and its
member titles, so a reviewer can see why "contrastive" and "attention" are two routes and not one.
This is deterministic: the same bibliography always yields the same grouping.

Numeric citations are mapped to works through the reference-list order — entry *n* is reference *n*
— and only when the bibliography has at least as many entries as the highest cited number. Otherwise
numbers stay opaque ids and grouping is not claimed, rather than guessed.

## Checks

| code | defect | severity |
|-|-|-|
| RW01 | generic "has attracted much attention" framing with no citation | error |
| RW02 | ≥4 sentences cite exactly one work with no contrast marker, outnumbering comparison sentences 2:1 | warning |
| RW03 | gap asserted with no cited work in the two preceding sentences and none in the sentence itself | error |
| RW04 | contribution/claim with no figure/table/section anchor and no citation | warning |
| RW05 | ≥2 multi-work routes exist but fewer comparison sentences than routes | warning |
| RW06 | no citation anywhere in the section | error |

## Honest boundary

RW03 checks **adjacency of cited literature**, not logical entailment: two cited sentences before a
gap sentence do not prove the gap follows from them. RW02 counts sentence shapes, so a legitimately
per-paper survey will also be flagged. Grouping is title-term evidence, so a route named by a word
that never appears in a title will be missed. All three are stated as limits; the tool narrows the
review to the sentences that matter instead of certifying the section.

## Failure handling

| symptom | response |
|-|-|
| bibliographies absent | works stay `ref-N`, grouping is skipped and reported as unavailable |
| section has no citations | RW06 (error) plus RW03 where applicable, not a silent pass |
| numeric citations exceed the bibliography | numbers kept opaque; no false mapping |
| mixed styles | both parsed; the evidence table shows which style produced each row |

## Minimal example (illustrative)

Section: `Contrastive objectives align embeddings [1], whereas hard negatives sharpen the same
objective [2].` → one comparison sentence, both works bound to titles, grouping puts `li2021` and
`zhao2022` in route `contrastive` (shared title term), outline suggests one route paragraph. See
`examples/` — the section there is the one used for the recorded run; its outline is
`results/related_work_outline.md`.
