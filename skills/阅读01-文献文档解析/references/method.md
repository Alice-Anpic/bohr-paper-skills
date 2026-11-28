# How the reading order and structure are recovered

Every decision below is geometric and deterministic. No document-specific tuning, no model, no
network: the same PDF always yields the same JSON, which is what makes a result reviewable.

## 1. Glyph-level text, not block-level text

`page.get_text("dict")` returns, per line, spans with a `bbox` but **no space characters** —
PDF stores glyph positions, not words. Concatenating span text therefore produces
`ofdatamodalities.Generativeadversarialnetworks`. This skill walks the per-glyph `rawdict`
instead and inserts a space when the horizontal gap between two glyphs exceeds a threshold
proportional to the font size:

- body text: `gap > 0.16 × size` — an inter-word space in a 10 pt serif face is ~2.5 pt, a
  letter gap is ~0;
- math fonts (`CM*`, `MSBM`, `Symbol`, `STIX`, …): `gap > 0.34 × size`, because math italic
  spacing is naturally wide and a text threshold would shred every formula into letters.

Ligatures (`ﬁ ﬂ ﬃ`) are decomposed. A glyph whose code point has no Unicode mapping — common
in TeX's `CMEX` extension fonts, visible as `\x14`, `\x0D` in a raw dump — is kept as a
`⟨U+XXXX⟩` marker and reported in `uncertainties`, never guessed.

## 2. Columns: zones first, then gutters

Two-column papers break any global "sort by y, then x" rule, because the left column's lines and
the right column's lines share baselines. The page is therefore cut twice:

1. **Zones.** A line wider than `0.72 ×` the text width is a *spanner*: a title, a wide figure, a
   full-width table, a long section heading. Consecutive spanners merge into a band. The bands
   split the page vertically, and a spanner is always emitted in its own position.
2. **Gutters.** Inside each zone the x-axis is projected onto a 1-pt grid; a maximal run of
   *uncovered* columns wider than 8 pt, which has at least three lines ending to its left and
   three starting to its right and spans at least 28 % of the zone height, is a gutter. Zones
   with no qualifying gutter stay single-column, which is how a single-column paper keeps one
   column and a two-column paper reports `column_count: 2`.

Order inside a zone is column-major (left column top-to-bottom, then the next), and lines within
a column sort by `(y0, x0)`. Full-width elements are ordered by their own `y`, so a figure that
straddles both columns does not drag the following prose out of order.

Page-level `column_count` is computed on non-spanner lines only: a single full-width figure would
otherwise close the gutter and make a two-column page look single-column.

## 3. Running headers and footers

A line is dropped as page furniture when **both** conditions hold: it sits in the top 10 % or
bottom 10 % band, *and* either its exact text repeats on at least 40 % of pages (minimum 3) or it
is a bare page number. Each page records how many lines were dropped
(`pages[].dropped_edge_lines`), so the removal is auditable rather than invisible.

## 4. Blocks and their types

Ordered lines merge into a block while they share a column, the vertical gap stays under
`0.45 ×` line height, and the font size is unchanged. Fragments on the *same baseline* merge only
when the horizontal gap is under `1.6 ×` font size — close enough for `1` + `Introduction`, far
enough apart to keep three author names in three centred columns apart.

Classification order: figure region → caption (`Figure 5:` / `Table 2` / `图 3`) → algorithm
listing (`1:` line numbers) → numbered heading → bold/short heading → plain paragraph. A
numbered heading requires whitespace after the number, so the pseudo-code line `5: end for` is
never promoted to a section.

## 5. Display equations

This is where a naive reader loses the most. A single displayed equation is emitted by the PDF
producer as 5–20 blocks: the operators, the numerators, the under-brace labels, and the `(N)`
that the typesetter set flush right are all separate text blocks, interleaved with the prose
around them.

Recovery proceeds in three steps:

1. A line is a **display-math candidate** when its math-font span ratio is ≥ 0.5, it contains at
   most 5 words, and its letter share is ≤ 0.62. Word count is the decisive feature: a prose line
   that merely embeds inline math still carries 6+ words and a letter share above 0.8, so it is
   never mistaken for an equation.
2. Candidates cluster by proximity (union-find over vertical and horizontal gaps). A cluster is
   **cut at every right-margin `(N)` label** inside its vertical span; each cut piece belongs to
   the nearest label by baseline. Without that cut, three consecutive equations fuse into one
   blob — the failure this skill was built to avoid.
3. Text is rejoined in baseline order with `^{}` / `_{}` kept from the extraction step.
   Under-brace artefacts (`|{z}`) and delimiter-only fragments are discarded.

`formulas[].fragment_count` states how many PDF blocks were fused, so a reviewer can see whether
a formula came from one block or fifteen.

## 6. Tables

`find_tables(strategy="lines")` first, which handles ruled grids. Booktabs-style tables carry only
horizontal rules and no vertical ones, so the alignment strategy
(`strategy="text"`) is a fallback — bounded to a table smaller than 30 % of the page with at least
3 rows and 3 columns, because the alignment strategy will happily report a whole page of
two-column prose as one giant table. `method` records which strategy produced each table, and
`cell_fill_ratio` exposes a sparse or mis-split grid.

## 7. Known ceiling

The honest boundary of this approach: geometry can tell you that a region *is* a table or an
equation, and it can preserve the glyphs, but it cannot recover semantics that were never in the
file. Merged table cells are inferred from the grid, not from `rowspan`/`colspan` attributes;
formula structure is a linearisation, not MathML; a scanned page has no geometry to reason about
at all and is reported instead of OCR'd.
