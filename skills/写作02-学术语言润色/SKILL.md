---
name: polish-audit
description: >
  Rule-checked academic-language polishing with fact-drift detection. Audits a draft for
  grammar/typography defects (spacing, repeated words, run-on sentences, terminology drift,
  undefined abbreviations, mixed evidential force, uncited numeric claims, dangling "This"),
  then compares the polished version sentence by sentence and reports every way the rewrite
  changed meaning: numbers, citations, claim strength, negation, units, cross-references. Use
  when a text must be polished but must also stay factually identical. The rewriting itself is
  the agent's job; this fixes the audits and the proof that nothing was silently changed.
version: 1.0.0
license: MIT
---

# polish-audit

A polish pass is the easiest way to corrupt a paper while making it read better: `3.2%` becomes
`3.5%`, `may` becomes `will`, `[12]` disappears, "Table 2" drifts to "Table 3". Fluency improves and
nobody notices. This skill audits the draft, then diffs draft against polished and names every
semantic change — so "没改坏" is a check, not a promise.

## When to use

- A paragraph, section or full draft needs language polishing and must not change any fact.
- You need a per-change record: original, rewritten, change type, rationale.
- You suspect a rewrite strengthened or weakened a claim.

Not for: writing new content, translating, or judging scientific merit.

## Invocation

```bash
# 1. audit the draft
python3 scripts/polish_audit.py audit --before draft.md --out audit.json

# 2. after polishing, prove nothing changed
python3 scripts/polish_audit.py diff --before draft.md --after polished.md --out diff.json

# 3. both, plus status
python3 scripts/polish_audit.py report --before draft.md --after polished.md --out report.json
```

Pure standard library (plus `difflib`). No model calls, no network.

## Audit rules

| code | rule | severity |
|-|-|-|
| PL01 | sentence longer than 40 words | warning |
| PL02 | multiple spaces in text, or space before punctuation | error |
| PL03 | immediately repeated word (`the the`) | error |
| PL04 | one concept spelled two ways (`pre-training` / `pretraining`) | warning |
| PL05 | abbreviation used without a definition | warning |
| PL06 | one sentence mixing strong (`demonstrate`, `prove`) and weak (`may`, `suggest`) force | warning |
| PL07 | numeric claim about performance with no citation and no self-reference | warning |
| PL08 | sentence starts with bare `This is/shows/means` | warning |

Every finding carries `line`, `message`, `evidence` (the exact text) and `action`.

## Drift detection — the part that matters

`diff` aligns draft and polished sentences (`difflib` on sentence lists) and reports:

| code | drift | why it is silent otherwise |
|-|-|-|
| FD01 | a **data** number changed | citation brackets, `Table N` and unit suffixes are stripped first, so a real value change is not buried in noise |
| FD02 | a citation marker appeared or vanished | `[12]`, `(Author, 2020)` |
| FD03 | claim **strengthened** | `may` → `will`, `suggest` → `demonstrate` |
| FD04 | claim **weakened** | the reverse |
| FD05 | negation count changed | a `not` added or removed |
| FD06 | unit or `%` changed or dropped | `3.2%` → `3.2` |
| FD07 | cross-reference changed | `Table 2` → `Table 3` |

Each change row also carries `type` (split / merge / shorten / lengthen / wording) and a
`rationale` line. `status` becomes `partial` if any drift is detected or an error-severity rule fires,
so a clean pass is distinguishable from a silent corruption.

## Honest boundary

The detectors are pattern rules, not a grammar engine: they find the defects listed above and will
miss others. `drift` proves only that the *listed* facts are unchanged — it cannot prove a sentence
still means the same thing when the wording was reorganised. That limit is written into
`result.json` as an uncertainty instead of being glossed over.

## Failure handling

| symptom | response |
|-|-|
| `--after` missing on `diff` | exits 2 with a message; nothing is assumed |
| block replaced by a different number of sentences | compared as a block; unmatched positions are reported, not silently aligned |
| deleted sentence | reported as `*-deleted` drift, because removing a claim is a semantic change too |
| file not UTF-8 | reads with `utf-8-sig`, then fails loudly rather than mangling text |

## Minimal example (illustrative)

Draft `Accuracy improves by 3.2% on three benchmarks [12].`
Polished `Accuracy improves by 3.5% on three benchmarks [12].`

`diff` reports:

```json
{"code": "FD01", "kind": "number_changed", "detail": {"lost": ["3.2"], "added": ["3.5"]}}
```

which is exactly the edit a reviewer must approve before it ships. See `examples/` — the corpus
there is labelled, and its outputs are marked as examples.
