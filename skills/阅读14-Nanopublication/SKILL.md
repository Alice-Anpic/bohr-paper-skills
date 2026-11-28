---
name: nanopub-kit
description: >
  Decompose a paper's conclusions into atomic, evidence-anchored nanopublication claims. A conclusion
  sentence joining two results with 'and' or ';' becomes two claims; each claim carries the page, bbox
  and block of the minimal source span it came from, and that span is verified by substring against the
  block. Provenance (paper sha256, title, authors, year, tool, version) travels with every claim, and
  the export is validated against the skill's own JSON Schema, with a TriG export for RDF tooling. Use
  when conclusions must be machine-readable, individually checkable and traceable to a location.
version: 1.0.0
license: MIT
---

# nanopub-kit

A "conclusion" paragraph is not one claim, it is several, and each needs its own evidence. This skill
does the decomposition deterministically, binds every claim to a location in the source, and proves
the export parses by validating it against a schema it ships.

## When to use

- Turning a paper's findings into claims a downstream system can consume.
- Needing each claim individually checkable (one statement, one evidence span).
- Needing provenance that survives: which file, which page, which tool version.

Not for: judging whether a claim is scientifically correct, or extracting claims from a scanned page
(no text layer → no claims, reported as such).

## Invocation

```bash
python3 scripts/nanopub_kit.py build --pdf paper.pdf --out work/ \
        --title "..." --authors "..." --year 2021
python3 src/reproduce.py --pdf examples/paper.pdf --corpus corpus --out results
```

Outputs `nanopub.json` (schema-validated) and `nanopub.trig`.

## How claims are made

1. **Candidate sentences**: any sentence containing a conclusion marker (improve / reduce / achieve /
   outperform / require / degrades / fails / correlates with / 提高 / 降低 …).
2. **Atomic split**, in order, with the rule recorded per claim in `split_how`:
   - `semicolon` — independent clauses always split;
   - `coordination` — split on `and / whereas / while / but` **when both sides carry a verb or a
     number and are at least 15 characters**; otherwise the sentence stays whole;
   - `whole` — nothing to split.
3. **Deduplication** on a normalised form of the text, so the same claim stated twice does not inflate
   the count.
4. **Evidence**: page + bbox + block id + section + the quote itself.
5. **Verification**: the claim's first 60 characters are looked up in the cleaned text of the anchored
   block, and the page must match. Failures are listed, never silently kept.

## Schema and metrics

`references/nanopub-schema.json` requires `schema_version`, `assertion.claims` (≥1 item, each with
`claim_id`/`text`/`atomic`/`evidence{page,bbox,block_id,quote}`), `provenance` (sha256, title, authors,
year, tool, version) and `pubinfo` (created_at, license). The run validates its own output against it
with a built-in subset validator — no third-party dependency — and reports `schema_errors`.

| metric | meaning |
|-|-|
| `claims` | atomic claims emitted |
| `atomic_claims` | claims produced by a split (semicolon/coordination) |
| `evidence_binding` | verified claims / claims, `null` when there are none (0/0 is not 0) |
| `schema_errors` | schema violations; zero means the export parses as specified |

A paper with no conclusion markers yields zero claims, which violates `minItems: 1` — that is
reported as a schema error and `status: partial`, not hidden as success.

## Honest boundary

Atomicity is **syntactic**: semicolons and coordinating conjunctions are found, a semantically
compound claim written as one clause is not. The evidence span is the claim's own clause, which is
minimal at sentence granularity, not at phrase granularity. Neither proves the claim is true.

## Failure handling

| symptom | response |
|-|-|
| scanned page | no blocks → no claims for that page; the layout reader reports the missing text layer |
| zero claims | schema `minItems` violation reported, `status: partial` |
| evidence span not in its block | counted as a binding failure and listed |
| missing title/authors/year | the CLI takes them explicitly; when absent the export says `unknown`, it does not invent an author |

## Minimal example (illustrative)

Sentence: `Accuracy improves by 2.4% over the baseline and latency reduces by 18% on long inputs.`
→ two claims, `split_how: coordination`, each with `evidence.page` and `evidence.bbox`, both verified,
`schema_errors: 0`. The recorded corpus test covers the single-clause, two-clause and semicolon forms
plus a paper with no conclusions. See `examples/`.
