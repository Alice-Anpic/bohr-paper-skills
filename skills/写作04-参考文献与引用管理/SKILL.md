---
name: cite-audit
description: >
  Citation and bibliography integrity for manuscripts: detects dangling and unused references,
  duplicate keys, missing required fields, numbering that is not in first-appearance order or has
  gaps, and claims with a number but no citation; finds duplicate records of the same work
  (preprint vs published, CJK vs EN title, differing whitespace) with the evidence that matched;
  and rewrites numeric citations into contiguous first-appearance order, emitting the fixed
  manuscript. Use when references were inserted, deleted or reordered, when a bibliography may hold
  the same paper twice, or when the body numbers and the list disagree.
version: 1.0.0
license: MIT
---

# cite-audit

Editing citations is the operation most likely to leave a document internally inconsistent: a
deleted paragraph leaves numbering with a hole, a preprint and its published version sit in the
bibliography as two entries, and a number cited before it is defined makes the list unreadable.
This skill checks the three things that can be decided from the files, and fixes the numbering.

## When to use

- A paragraph or citation was inserted, deleted or moved and the numbering may now be wrong.
- The bibliography may contain the same work twice.
- A reference shows `[?]` or a number points past the end of the list.
- You need the *renumbered manuscript as a file*, not a list of complaints.

Not for: judging whether a cited paper actually supports the sentence (needs the cited paper's
content — reported as an explicit uncertainty, not guessed).

## Invocation

```bash
python3 scripts/cite_audit.py audit    --tex main.tex --bib refs.bib --out audit.json
python3 scripts/cite_audit.py dedupe   --tex main.tex --bib refs.bib --out dedupe.json
python3 scripts/cite_audit.py renumber --tex main.tex --bib refs.bib --out main.renumbered.tex
python3 scripts/cite_audit.py report   --tex main.tex --bib refs.bib --out report.json
```

Standard library only. Accepts `\cite`-style keys and numeric `[12]` / `[3-5]` styles.

## Checks

| code | defect | why it matters |
|-|-|-|
| C01 | citation key has no bibliography entry; numeric citation exceeds the entry count | prints `[?]` or points at nothing |
| C02 | bibliography entry never cited | also shifts numbering for numeric styles |
| C03 | duplicate bibliography key | one record silently shadows the other |
| C04 | entry missing a required field for its type (`author/title/journal/year`, etc.) | the printed record is incomplete |
| C05 | two entries are the same work | the list shows the paper twice, inflating the count |
| C06 | numbering facts (order, reuse) | informational, for review |
| C07 | numbering not in first-appearance order, or gaps | a reader who sees [7] before [1] cannot follow |
| C08 | citation on a very short closing sentence | likely parked at the paragraph end instead of the claim |
| C09 | sentence with a number or comparative but no citation | unsupported quantitative claim |

Duplicate detection (C05) uses evidence, not a hunch: identical DOI, or normalized-title
similarity ≥ 0.90, or similarity ≥ 0.75 **with** the same first author and year. Normalization
folds case, punctuation, CJK width and whitespace, so `Data  Augmentation under Domain Shift` and
`data augmentation under domain shift` are compared as the same string. The merge proposes a
record that prefers the version with a DOI and the fullest field set.

## Renumbering

`renumber` computes first-appearance order and rewrites every numeric group so the sequence starts
at 1 and has no gaps — including ranges (`[3-5]`) and multi-number groups (`[2,5]`). It returns the
mapping `old → new`, the list of moves, and verifies that the rewritten text's first-appearance
order is exactly `1..n`. The fixed manuscript is written as a real `.tex` file, so the deliverable
is editable source, not advice.

Verdict semantics: `status` is taken on the **renumbered** text (`audit_after`), because that is
what ships. `partial` means either a blocking defect survives the rewrite or a duplicate merge is
proposed and needs a human decision.

## Honest boundary

Placement, numbering, metadata and duplicate identity are decidable from the files. Topical fit —
whether this citation supports this claim — is not; it is reported as an uncertainty. A `success`
status means "no listed defect remains after the rewrite", not "every citation is appropriate".

## Failure handling

| symptom | response |
|-|-|
| `.bib` missing or unparsable | entries are empty, key-style citations are all reported as C01 rather than silently passed |
| manuscript has no citations | audit reports zero citations; renumber leaves the file untouched |
| mixed key + numeric styles | both are parsed and reported separately; renumber only rewrites the numeric style |
| entry type not in the required-field table | defaults to requiring `title` only |

## Minimal example (illustrative)

`main.tex`: `... embeddings [3]. ... cost [1]. ... helps [2].`
`renumber` → `... embeddings [1]. ... cost [2]. ... helps [3].`, mapping `{3:1, 1:2, 2:3}`,
`contiguous: true`. See `examples/` — the paper there is the one used for the recorded run, and
`reproduce` writes its fixed version as `results/main.renumbered.tex`.
