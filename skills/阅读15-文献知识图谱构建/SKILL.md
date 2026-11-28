---
name: kg-kit
description: >
  Build a small, evidence-linked knowledge graph from a paper. Entities are extracted only if they
  appear in the text (never from background knowledge); relations come from a fixed verb vocabulary
  with the predicate tail parsed into object + qualifier; acronym definitions are merged into one node
  while a different entity whose name merely contains an acronym is kept separate, with conflicts
  reported. Every node and edge carries page + bbox + block id + quote, verified by substring, and the
  graph answers subject/relation/object queries with the evidence attached. Use when a paper must be
  turned into queryable triples that can be traced back to a location.
version: 1.0.0
license: MIT
---

# kg-kit

The failure that matters here is not "few triples extracted" — it is a graph that *looks* right and
is wrong: an entity invented from world knowledge, two surfaces of one entity left as duplicate
nodes, or two different entities merged because their names look alike. So every node must occur in
the text, alias handling is a separate measured step, and nothing is merged on string similarity.

## When to use

- Turning findings into queryable triples with provenance.
- Checking whether an acronym and its expansion really became one node.
- Needing to answer "what does this paper claim improves X" with quotes.

Not for: importing external ontologies, or judging whether a claim is true.

## Invocation

```bash
python3 scripts/kg_kit.py build --pdf paper.pdf --out work/ \
        --query "BERT|improve|-" --query "-|improve|-"
python3 src/reproduce.py --pdf paper.pdf --corpus corpus --out results
```

Only PyMuPDF is required. Output `kg.json` and `result.json`.

## Extraction rules

1. **Alias table**: `Full Name (ABBR)` patterns, where the connector may be `of/for/with/and/from/
   to/in/on`. The abbreviation becomes the canonical node id; the full form is recorded as a surface.
   If one acronym is defined twice with **different** expansions, no merge happens and the pair is
   reported in `conflicts`.
2. **Triples**: subject (an optional determiner, then a capitalised token, then at most one lower-case
   noun) + a relation verb from the vocabulary (`improve/reduce/increase/outperform/achieve/degrade/
   require/enable`, inflections included) + the predicate tail. The tail is split on
   `on/over/by/to` into object and qualifier, so `improves accuracy on SST-2 by 1.2%` yields object
   `accuracy`, qualifier `SST-2, 1.2%`. A relation is kept only if a metric word appears in the object
   or the sentence, which keeps method description out of the graph.
3. **Nodes**: subjects and objects, canonicalised through the alias table. Nothing else becomes a node.
4. **Evidence**: page + bbox + block id + section + quote for every edge; verified by substring against
   the anchored block, with a page check.

## What is measured

| metric | meaning |
|-|-|
| `triples` | edges extracted |
| `nodes` | distinct entities after alias resolution |
| `alias_pairs` | `Full (ABBR)` definitions found |
| `conflicts` | one acronym with two different expansions (not merged) |
| `edge_binding` | edges whose quote is verified inside the anchored block |
| `queries` | each query with hit count and the evidence rows |

Two corpus properties are scored explicitly: **did the acronym merge into one node**, and **did a
different entity that merely contains the acronym stay separate**.

## Honest boundary

Edges come from one pattern family and a fixed verb vocabulary; a relation phrased otherwise is
missed, and the edge count is the visible symptom. Nodes exist only if they appear in the text, so the
graph can be smaller than a reader expects — that is deliberate, since inventing an entity from
background knowledge is the failure this skill is built to avoid. Nothing here checks whether a claim
is true.

## Failure handling

| symptom | response |
|-|-|
| no relation verbs in the text | zero edges, reported; no edges are fabricated to fill the graph |
| acronym defined twice differently | `conflicts` entry, both surfaces kept, no silent merge |
| scanned page | no blocks → no nodes/edges from that page, reported by the layout reader |
| quote not found in its block | counted as a binding failure and listed |

## Minimal example (illustrative)

`GloVe improves accuracy on SST-2 by 1.2%.` → edge `(GloVe, improve, accuracy)` with qualifier
`SST-2, 1.2%`, verified, and `query "-|improve|-"` returns it with the quote. `BERT` defined once and
used twice yields one node; `GPT` keeps its own node even though its expansion contains
"Transformer". See `examples/` — the corpus there is generated and its outputs are marked as examples.
