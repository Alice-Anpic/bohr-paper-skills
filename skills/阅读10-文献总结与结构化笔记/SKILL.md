---
name: note-kit
description: >
  Structured literature notes whose skeleton comes from the paper itself: the section tree is read
  from the document's own headings, and every note is matched to one of six roles (question, data,
  method, finding, limitation, condition) with a page + bbox + block anchor. Each anchor is verified
  by substring against the block it claims to come from, so an unverifiable note is reported instead
  of trusted. Emits a per-section role matrix showing which role is missing where, plus a Markdown
  note file. Use when a paper must be turned into notes that can be re-read, compared and cited back
  to a location.
version: 1.0.0
license: MIT
---

# note-kit

Two things make notes unusable later: a fixed summary template that ignores the paper's own
argument order, and claims that cannot be traced back to a page. This skill builds the skeleton from
the paper's headings and gives every note a locator that is **verified**, not merely recorded.

## When to use

- Reading a paper and needing notes that survive: question, data, method, findings, limitations.
- Comparing several papers on the same roles.
- Needing a "where does it say that" link for each note.

Not for: summarising without evidence, or OCR of scanned pages (those pages yield no blocks and are
reported as such).

## Invocation

```bash
python3 scripts/note_kit.py notes --pdf paper.pdf --out work/
python3 src/reproduce.py --pdf paper.pdf --corpus corpus --out results
```

Only PyMuPDF is required. Output: `notes.md` (skeleton + notes + role matrix) and `result.json`.

## How the notes are built

1. **Skeleton**: headings and titles in reading order, with their level and page. No template is
   imposed; if a paper has 35 sections, the notes have 35 sections.
2. **Roles**: each sentence in a prose block is tested against six patterns:
   `question` (we ask / whether / ?), `data` (dataset, N examples, benchmark names),
   `method` (we propose / train / use, architecture, objective), `finding` (improve/achieve/reduce
   with a number or percentage), `limitation` (limitation, remains open, future work, cannot),
   `condition` (under the assumption, when, if, provided that).
   A sentence may match several roles and is recorded under each — that is how the text is, not a bug.
3. **Anchor**: every note carries `page`, `bbox`, `block_id` and the section path.
4. **Verification**: for each note the anchored block's text is re-read, normalised the same way the
   note text was (line-break joining, end-of-line hyphen resolution), and the note's first 60
   characters must appear in it, and the block's page must equal the note's page. Every note is
   checked; failures are listed in `verify.failures`.

## What is measured

| metric | meaning |
|-|-|
| `sections` | size of the skeleton taken from the document |
| `notes` | role-matched notes, deduplicated per (role, section, block) |
| `anchor_fidelity` | verified notes / total notes — 1.0 means every note really is inside its block |
| `roles_present` / `roles_missing` | which of the six roles the document actually contains |
| `sections_without_notes` | sections the role patterns found nothing in (visible gaps, not hidden) |

Role detection is also scored on a small corpus of generated mini-papers where one role is removed
on purpose, so "the matrix notices an absent role" is a measured property.

## Honest boundary

Roles are pattern matches. A finding phrased without a comparative verb or a number is not captured;
the role matrix then shows a gap rather than inventing a note. A sentence that matches two roles is
recorded twice, so role counts are not sentence counts. Anchor fidelity proves the note text is in
the block it points at — it does not prove the note is the *right* excerpt for that role.

## Failure handling

| symptom | response |
|-|-|
| scanned page (no text layer) | no blocks, so no notes; the page appears in the layout reader's uncertainties |
| note text not found in its block | counted as an anchor failure and listed, never silently kept |
| a role never matches | listed in `roles_missing`; nothing is fabricated to fill the row |
| very short sentences | skipped (< 20 chars) to avoid footnote fragments entering the notes |

## Minimal example (illustrative)

A four-section mini paper with `We ask whether ...` (question), `We train on the SST-2 dataset with
67k examples` (data), `We propose an encoder ...` (method), `improves accuracy by 2.4%` (finding)
yields 9 notes with `anchor_fidelity: 1.0` and `roles_present: [data, finding, method, question]`.
Remove the limitations section and `limitation`/`condition` disappear from the matrix — that is the
recorded corpus test. See `examples/`; outputs there are marked as examples.
