---
name: latex-doctor
description: >
  Diagnose LaTeX build failures from the source and drive a multi-pass build. Locates defects to
  file:line:column with a root cause and a fix, explains cascades instead of repeating the first
  TeX error, checks braces, environment pairing, math delimiters, undefined references, duplicate
  labels, missing citation keys, package ordering, tabular column counts, missing graphics and CJK
  font setup, then runs the documented compile rounds and maps log errors back to source. Use when
  a .tex project fails to compile, when a fix "breaks something else", or when a build must be made
  reproducible across machines. Static diagnosis works without a TeX engine; compilation is reported
  as unavailable rather than claimed.
version: 1.0.0
license: MIT
---

# latex-doctor

TeX stops at the first fatal error, so the line in the error message is usually a **symptom**. A
missing brace on line 12 produces "Missing $ inserted" on line 87. This skill decides what is
decidable from the source — balance, pairing, references, citations, column counts, package order —
so the fix plan starts at the cause, then it drives the compiler and maps the log back to lines.

## When to use

- `! Missing $ inserted` / `Runaway argument` / `! Undefined control sequence` and the reported line
  looks innocent.
- "I added a package and something else broke" — package order and preamble placement are checked.
- References print `??`, or the bibliography shows `[?]`.
- A table renders shifted by one column, or an image path is wrong.
- A build must be repeatable: which engine, how many passes, when it converged.

Not for: writing the paper's content, or choosing a journal template.

## Invocation

```bash
# static diagnosis only (works with no TeX installed)
python3 scripts/latex_doctor.py scan --project ./paper --out scan.json

# build attempt + log parsing (needs latexmk/pdflatex/xelatex/lualatex on PATH)
python3 scripts/latex_doctor.py build --project ./paper --main main.tex --passes 3

# both, plus the fix order
python3 scripts/latex_doctor.py report --project ./paper --out report.json

# reproduce the recorded run, including corpus scoring
python3 src/reproduce.py --project examples/paper --corpus examples/corpus --out results
```

No third-party Python packages. Only a TeX engine is optional, and its absence is reported.

## What `scan` decides, and why each one matters

| code | defect | why the TeX error lies about its location |
|-|-|-|
| LAT001 / LAT002 | extra or unclosed brace group | the group swallows following arguments; the error appears much later |
| LAT003 / LAT004 / LAT005 | `\end` without `\begin`, crossing environments, unclosed environment | content leaks into the enclosing environment |
| LAT006 | unpaired `$`, `$$`, `\[`, `\(` | everything after it is parsed as math |
| LAT007 | duplicate `\label` | references silently resolve to the last one |
| LAT008 | `\ref` to a label that does not exist | prints `??` only after the second pass |
| LAT009 | `\cite` key absent from the `.bib` | prints `[?]`, entry missing from the bibliography |
| LAT010 | `\usepackage` after `\begin{document}` | options silently ignored or a hard error |
| LAT011 | CJK text with no CJK package/engine | pdfLaTeX drops or garbles the characters |
| LAT012 | tabular row cell count ≠ declared columns | every later cell shifts one column right |
| LAT013 | `\includegraphics` target missing | build stops with `File not found` |
| LAT014 / LAT015 | fragment without `\documentclass`; `\begin{document}` with no `\end` | compiling the wrong file entirely |

Each finding carries `file`, `line`, `col`, `message`, `root_cause` and `fix`. `fix_order` returns
them sorted by causal depth (braces → environments → math → preamble → tables/graphics → refs), so
fixing the first item usually removes several later errors.

## What `build` does

1. Detects the engine (`latexmk` → `pdflatex` → `xelatex` → `lualatex`, first found wins).
2. Runs passes up to `--passes`, parsing the `.log` each time: errors with file/line/snippet, plus
   warnings.
3. Stops early when a pass reports no error and no `Rerun to get cross-references right` warning;
   reports `converged: true` and how many passes it took.
4. If no engine exists, returns `status: "unavailable"` with the reason. It does **not** pretend a
   PDF was produced.

Log errors are translated into causes: math-shift imbalance, brace imbalance, undefined control
sequence (missing package), missing file, undefined environment, runaway argument.

## Honest boundary

Static analysis is exhaustive over the 15 rules above and verified against a labelled corpus
(`recall` and clean-case false positives are printed by `reproduce`). It is **not** a TeX
interpreter: it cannot decide whether a macro expands to valid typesetting, and a defect outside
the 15 rules is reported as "no blocking defect found", never as "the document is correct".
Compilation proves that much — which is why the two layers are reported separately.

## Failure handling

| symptom | response |
|-|-|
| no TeX engine | `status: "unavailable"`, reason named; static layer still runs |
| build fails on an error not matched by a rule | reported with raw message + snippet, `root_cause` says "check the fix order first" |
| project has no `.tex` | `status: "failed"`, nothing invented |
| `.bib` missing | citation check is skipped, and that is recorded rather than silently passing |
| encoding issues | files are read as utf-8-sig → utf-8 → gb18030 → latin-1, first that decodes |

## Minimal example (illustrative)

```json
{"code": "LAT006", "severity": "error", "file": "main.tex", "line": 42, "col": 18,
 "message": "math mode opened with '$' is never closed",
 "root_cause": "an unclosed math delimiter makes TeX read the rest of the paragraph as math, so the first error appears much later",
 "fix": "close it with '$'"}
```

`report` output: `findings[]`, `fix_order[]`, `summary{errors,warnings,by_code,uncited_bib_entries}`,
`build{compiler,compiler_available,status,passes,converged,errors}`. `examples/` holds a clean paper
and the fault corpus used for scoring; outputs there are marked as examples.
