#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""latex-doctor: static diagnosis and multi-pass build driver for LaTeX projects.

Subcommands
    scan     analyse a project directory, emit findings with file:line:col + root cause + fix
    build    drive the compiler over the documented round sequence, parse the .log, map errors
    report   scan + build -> one JSON report

Why static analysis first: a TeX log stops at the first fatal error, so "the error is on line 87"
is often a *symptom*. Balance, environment pairing, reference and citation resolution are all
decidable from source without running TeX, and they explain most first-error cascades.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict

SEVERITY = {"E": "error", "W": "warning", "I": "info"}

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
ENV_BEGIN = re.compile(r"\\begin\s*\{([^}]+)\}")
ENV_END = re.compile(r"\\end\s*\{([^}]+)\}")
LABEL = re.compile(r"\\label\s*\{([^}]+)\}")
REF = re.compile(r"\\(?:ref|eqref|autoref|cref|Cref|pageref)\s*\{([^}]+)\}")
CITE = re.compile(r"\\(?:cite|citep|citet|parencite|textcite)\*?\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}")
USEPKG = re.compile(r"\\usepackage\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}")
GRAPHIC = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}")
TABULAR = re.compile(r"\\begin\s*\{(tabular|tabular\*|longtable|tabularx)\}\s*(?:\{[^}]*\})?\s*\{([^}]*)\}")
BIB_ENTRY = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,")
LOG_ERROR = re.compile(r"^! (.+)$")
LOG_LINE = re.compile(r"^l\.(\d+)\s*(.*)$")
LOG_FILE = re.compile(r"^\((.+?\.(?:tex|sty|cls|def))")


def read(path: str) -> str:
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def strip_comments(text: str) -> str:
    """Blank out comments while preserving line numbers and columns."""
    out = []
    for line in text.split("\n"):
        res, i = [], 0
        while i < len(line):
            ch = line[i]
            if ch == "\\" and i + 1 < len(line):
                res.append(line[i:i + 2])
                i += 2
                continue
            if ch == "%":
                break
            res.append(ch)
            i += 1
        out.append("".join(res))
    return "\n".join(out)


def finding(code, sev, path, line, col, message, root, fix):
    return {"code": code, "severity": SEVERITY[sev], "file": os.path.basename(path),
            "line": line, "col": col, "message": message, "root_cause": root, "fix": fix}


# ------------------------------------------------------------------ checks

def check_braces(path, text, raw_lines):
    out, depth = [], 0
    line, col = 1, 0
    stack = []
    for i, ch in enumerate(text):
        if ch == "\n":
            line += 1
            col = 0
            continue
        col += 1
        if ch == "{":
            depth += 1
            stack.append((line, col))
        elif ch == "}":
            depth -= 1
            if depth < 0:
                out.append(finding("LAT001", "E", path, line, col,
                                   "unmatched closing brace",
                                   "an extra '}' closes a group that was never opened; TeX reports "
                                   "a downstream 'Missing } inserted' far from this line",
                                   "delete this brace, or open the group with '{' earlier"))
                depth = 0
    if depth > 0:
        ln, cl = stack[-1] if stack else (line, col)
        out.append(finding("LAT002", "E", path, ln, cl,
                           f"{depth} unclosed brace group(s)",
                           "a group opened here is never closed, so every following argument is "
                           "consumed by the wrong command",
                           "close the group, or check for a missing '}' near this line"))
    return out


def check_environments(path, text):
    out, stack = [], []
    line_of = lambda pos: text.count("\n", 0, pos) + 1
    for m in ENV_BEGIN.finditer(text):
        stack.append((m.group(1), line_of(m.start())))
    ends = list(ENV_END.finditer(text))
    # walk in order so nesting is checked, not just counts
    events = sorted([(m.start(), "b", m.group(1)) for m in ENV_BEGIN.finditer(text)] +
                    [(m.start(), "e", m.group(1)) for m in ends])
    stack = []
    for pos, kind, name in events:
        ln = line_of(pos)
        if kind == "b":
            stack.append((name, ln))
        else:
            if not stack:
                out.append(finding("LAT003", "E", path, ln, 1,
                                   f"\\end{{{name}}} without a matching \\begin",
                                   "the environment is closed but never opened here",
                                   f"remove it or add \\begin{{{name}}}"))
                continue
            if stack[-1][0] == name:
                stack.pop()
            else:
                # tolerate: search deeper for the matching opener
                idx = next((k for k in range(len(stack) - 1, -1, -1) if stack[k][0] == name), None)
                if idx is None:
                    out.append(finding("LAT003", "E", path, ln, 1,
                                       f"\\end{{{name}}} without a matching \\begin",
                                       "the environment is closed but never opened",
                                       f"remove it or add \\begin{{{name}}}"))
                else:
                    unclosed = stack[idx + 1:]
                    out.append(finding("LAT004", "E", path, stack[idx][1], 1,
                                       f"\\begin{{{stack[idx][0]}}} closed by \\end{{{name}}}",
                                       "environments cross: the inner one is not closed before the "
                                       "outer one ends",
                                       "close the inner environment first; "
                                       + ", ".join(f"{n} (line {l})" for n, l in unclosed)))
                    # name the environments that were never closed, not just the crossing
                    for inner_name, inner_line in unclosed:
                        out.append(finding("LAT005", "E", path, inner_line, 1,
                                           f"\\begin{{{inner_name}}} is left open inside "
                                           f"{stack[idx][0]}",
                                           "the inner environment is never closed, so its content "
                                           "runs into the outer environment",
                                           f"add \\end{{{inner_name}}} before "
                                           f"\\end{{{stack[idx][0]}}}"))
                    del stack[idx:]
    for name, ln in stack:
        out.append(finding("LAT005", "E", path, ln, 1,
                           f"\\begin{{{name}}} is never closed",
                           "the environment runs to end of file, swallowing the rest of the document",
                           f"add \\end{{{name}}}"))
    return out


def check_math(path, text):
    """$ / $$ / \\[ \\] / \\( \\) pairing, ignoring escaped dollars."""
    out = []
    line, col = 1, 0
    mode = None
    start = (1, 1)
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\n":
            line += 1
            col = 0
            i += 1
            continue
        col += 1
        two = text[i:i + 2]
        if two in ("\\[", "\\("):
            if mode is None:
                mode, start = two, (line, col)
            i += 2
            col += 1
            continue
        if two in ("\\]", "\\)"):
            if mode in ("\\[", "\\("):
                mode = None
            i += 2
            col += 1
            continue
        if ch == "$":
            if two == "$$":
                if mode == "$$":
                    mode = None
                elif mode is None:
                    mode, start = "$$", (line, col)
                i += 2
                col += 1
                continue
            if mode in (None, "$"):
                mode = None if mode == "$" else "$"
                if mode == "$":
                    start = (line, col)
            i += 1
            continue
        i += 1
    if mode is not None:
        closer = {"$": "$", "$$": "$$", "\\[": "\\]", "\\(": "\\)"}.get(mode, "$")
        out.append(finding("LAT006", "E", path, start[0], start[1],
                           f"math mode opened with '{mode}' is never closed",
                           "an unclosed math delimiter makes TeX read the rest of the paragraph "
                           "as math, so the first error appears much later",
                           "close it with '" + closer + "'"))
    return out


def check_refs_and_labels(path, text):
    out = []
    labels = defaultdict(list)
    for m in LABEL.finditer(text):
        labels[m.group(1)].append(text.count("\n", 0, m.start()) + 1)
    for key, lines in labels.items():
        if len(lines) > 1:
            out.append(finding("LAT007", "W", path, lines[1], 1,
                               f"label '{key}' defined {len(lines)} times (lines "
                               + ", ".join(map(str, lines)) + ")",
                               "duplicate labels: references resolve to the last one, so the PDF "
                               "shows the wrong number",
                               "keep the first, rename the others"))
    for m in REF.finditer(text):
        key = m.group(1).strip()
        if key and key not in labels:
            ln = text.count("\n", 0, m.start()) + 1
            out.append(finding("LAT008", "E", path, ln, 1,
                               f"reference to undefined label '{key}'",
                               "the label does not exist, so the PDF prints '??' after two passes",
                               f"add \\label{{{key}}} or fix the spelling"))
    return out


def check_citations(path, text, project_dir):
    out = []
    bib_keys, bib_file = set(), None
    for root, _dirs, files in os.walk(project_dir):
        for f in files:
            if f.endswith(".bib"):
                bib_file = os.path.join(root, f)
                for m in BIB_ENTRY.finditer(read(bib_file)):
                    bib_keys.add(m.group(1))
    cited = set()
    for m in CITE.finditer(text):
        for key in m.group(1).split(","):
            key = key.strip()
            if not key:
                continue
            cited.add(key)
            if bib_file and key not in bib_keys:
                ln = text.count("\n", 0, m.start()) + 1
                out.append(finding("LAT009", "E", path, ln, 1,
                                   f"citation key '{key}' is not in {os.path.basename(bib_file)}",
                                   "bibtex cannot resolve the key, so the PDF shows [?] and the "
                                   "bibliography entry is missing",
                                   "add the entry to the .bib or correct the key"))
    return out, bib_keys, cited


def check_packages(path, text):
    out = []
    body_at = text.find("\\begin{document}")
    for m in USEPKG.finditer(text):
        if body_at != -1 and m.start() > body_at:
            ln = text.count("\n", 0, m.start()) + 1
            out.append(finding("LAT010", "E", path, ln, 1,
                               "\\usepackage after \\begin{document}",
                               "options must be declared before the document body starts; the load "
                               "silently does nothing or errors on the option",
                               "move the \\usepackage line into the preamble"))
    if CJK_RE.search(text):
        pkgs = {p.strip() for m in USEPKG.finditer(text) for p in m.group(1).split(",")}
        if not ({"ctex", "ctexart", "xeCJK", "CJKutf8", "luatexja"} & pkgs):
            out.append(finding("LAT011", "W", path, 1, 1,
                               "CJK text without a CJK-capable package",
                               "pdfLaTeX will drop or garble Chinese characters; a CJK package or "
                               "XeLaTeX/LuaLaTeX with a CJK font is required",
                               "add \\usepackage{ctex} (or \\usepackage{xeCJK}) and compile with "
                               "XeLaTeX"))
    return out


def check_tabular(path, text):
    out = []
    for m in TABULAR.finditer(text):
        spec = m.group(2) or ""
        # resolve *{n}{spec} and drop column separators / widths
        expanded = re.sub(r"\*\{(\d+)\}\{([^}]*)\}", lambda g: g.group(2) * int(g.group(1)), spec)
        expanded = re.sub(r"p\{[^}]*\}|m\{[^}]*\}|b\{[^}]*\}|@\{[^}]*\}|>\{[^}]*\}", "c", expanded)
        ncols = len(re.findall(r"[lcrX]", expanded))
        start = text.find("\\end{" + m.group(1) + "}", m.end())
        body = text[m.end():start if start != -1 else len(text)]
        base_line = text.count("\n", 0, m.start()) + 1
        for rowoff, row in enumerate(body.split("\\\\")):
            if "&" in row or "\\\\" in row:
                cells = len([c for c in row.split("&")])
                if cells != ncols:
                    ln = base_line + body[:body.find(row)].count("\n") if row else base_line
                    out.append(finding("LAT012", "E", path, ln, 1,
                                       f"table row has {cells} cells but {ncols} columns are declared",
                                       "column count mismatch shifts every later cell one column "
                                       "right and overflows the page",
                                       "fix the row or the column specification"))
    return out


def check_graphics(path, text, project_dir):
    out = []
    for m in GRAPHIC.finditer(text):
        target = m.group(1).strip()
        if not target or "\\" in target:
            continue
        found = False
        for ext in ("", ".pdf", ".png", ".jpg", ".jpeg", ".eps", ".PDF", ".PNG"):
            if os.path.isfile(os.path.join(project_dir, target + ext)):
                found = True
                break
        if not found:
            ln = text.count("\n", 0, m.start()) + 1
            out.append(finding("LAT013", "E", path, ln, 1,
                               f"image '{target}' not found in the project",
                               "the file is missing or the path is relative to the wrong directory; "
                               "the build stops with 'File not found'",
                               "add the file or use \\graphicspath{{figures/}}"))
    return out


def check_document_skeleton(path, text):
    out = []
    if "\\documentclass" not in text and "\\begin{document}" not in text:
        out.append(finding("LAT014", "W", path, 1, 1,
                           "no \\documentclass and no \\begin{document} (fragment, not a document)",
                           "this file is a fragment to be \\input from a main file; compiling it "
                           "directly cannot work",
                           "compile the main file that includes it"))
    if "\\begin{document}" in text and "\\end{document}" not in text:
        ln = text.count("\n", 0, text.find("\\begin{document}")) + 1
        out.append(finding("LAT015", "E", path, ln, 1,
                           "\\begin{document} without \\end{document}",
                           "TeX runs off the end of the file after the body",
                           "add \\end{document}"))
    return out


# ------------------------------------------------------------------ driver

def scan(project_dir: str) -> dict:
    tex_files = []
    for root, _dirs, files in os.walk(project_dir):
        for f in files:
            if f.endswith(".tex"):
                tex_files.append(os.path.join(root, f))
    tex_files.sort()
    findings, per_file = [], {}
    bib_keys_all, cited_all = set(), set()
    for path in tex_files:
        raw = read(path)
        text = strip_comments(raw)
        f = []
        f += check_document_skeleton(path, text)
        f += check_braces(path, text, raw.split("\n"))
        f += check_environments(path, text)
        f += check_math(path, text)
        f += check_refs_and_labels(path, text)
        cites, bib_keys, cited = check_citations(path, text, project_dir)
        f += cites
        bib_keys_all |= bib_keys
        cited_all |= cited
        f += check_packages(path, text)
        f += check_tabular(path, text)
        f += check_graphics(path, text, project_dir)
        per_file[os.path.basename(path)] = len(f)
        findings += f
    uncited = sorted(bib_keys_all - cited_all) if bib_keys_all else []
    errors = sum(1 for x in findings if x["severity"] == "error")
    warnings = sum(1 for x in findings if x["severity"] == "warning")
    return {
        "project": os.path.basename(os.path.abspath(project_dir)),
        "tex_files": [os.path.basename(p) for p in tex_files],
        "findings": findings,
        "findings_by_file": per_file,
        "summary": {
            "errors": errors,
            "warnings": warnings,
            "bib_entries": len(bib_keys_all),
            "cited_keys": len(cited_all),
            "uncited_bib_entries": uncited[:20],
            "by_code": dict(sorted((c, sum(1 for x in findings if x["code"] == c))
                                   for c in {x["code"] for x in findings})),
        },
        "fix_order": order_fixes(findings),
    }


FIX_ORDER = ["LAT001", "LAT002", "LAT014", "LAT015", "LAT003", "LAT004", "LAT005",
             "LAT006", "LAT010", "LAT012", "LAT013", "LAT008", "LAT009", "LAT007",
             "LAT011"]


def order_fixes(findings):
    """Root causes first: a stray brace or an unclosed environment explains most later errors."""
    steps = []
    for code in FIX_ORDER:
        for f in findings:
            if f["code"] == code:
                steps.append({"code": code, "file": f["file"], "line": f["line"],
                              "why_first": f["root_cause"], "fix": f["fix"]})
    return steps


def find_compiler():
    for name in ("latexmk", "pdflatex", "xelatex", "lualatex"):
        p = shutil.which(name)
        if p:
            return name, p
    return None, None


def build(project_dir: str, main: str | None, max_passes: int = 3) -> dict:
    """Run the documented pass sequence and parse the log, or say honestly that it cannot."""
    name, path = find_compiler()
    tex = [f for f in os.listdir(project_dir) if f.endswith(".tex")] if os.path.isdir(project_dir) else []
    main = main or next((f for f in tex if "\\documentclass" in read(os.path.join(project_dir, f))),
                        tex[0] if tex else None)
    if not name:
        return {
            "compiler": None,
            "compiler_available": False,
            "status": "unavailable",
            "reason": "no TeX engine on this machine (latexmk/pdflatex/xelatex/lualatex all missing); "
                      "static diagnosis ran, compilation was not attempted and is not claimed",
            "main": main,
            "passes": 0,
        }
    if not main:
        return {"compiler": name, "compiler_available": True, "status": "failed",
                "reason": "no .tex file found in the project", "passes": 0}

    passes, log_tail, converged = [], "", False
    for i in range(1, max_passes + 1):
        cmd = [path, "-interaction=nonstopmode", "-halt-on-error", main]
        proc = subprocess.run(cmd, cwd=project_dir, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        log_path = os.path.join(project_dir, os.path.splitext(main)[0] + ".log")
        log = read(log_path) if os.path.isfile(log_path) else (proc.stdout or "")
        errors, warnings = parse_log(log)
        passes.append({"pass": i, "exit_code": proc.returncode,
                       "errors": len(errors), "warnings": len(warnings)})
        log_tail = "\n".join(log.strip().splitlines()[-40:])
        if errors:
            return {"compiler": name, "compiler_available": True, "status": "failed",
                    "main": main, "passes": passes, "converged": False,
                    "errors": errors, "warnings": warnings, "log_tail": log_tail}
        if not any("Rerun" in w["message"] for w in warnings):
            converged = True
            break
    return {"compiler": name, "compiler_available": True,
            "status": "success" if converged else "partial",
            "main": main, "passes": passes, "converged": converged,
            "warnings": warnings if passes else [], "log_tail": log_tail}


def parse_log(log: str) -> tuple[list, list]:
    errors, warnings = [], []
    lines = log.splitlines()
    current_file = None
    for i, line in enumerate(lines):
        m = LOG_FILE.match(line.strip())
        if m:
            current_file = os.path.basename(m.group(1))
        em = LOG_ERROR.match(line.strip())
        if em:
            line_no, snippet = None, ""
            for j in range(i + 1, min(i + 6, len(lines))):
                lm = LOG_LINE.match(lines[j].strip())
                if lm:
                    line_no, snippet = int(lm.group(1)), lm.group(2)[:80]
                    break
            errors.append({"file": current_file, "line": line_no,
                           "message": em.group(1)[:200], "snippet": snippet,
                           "root_cause": classify_error(em.group(1))})
        if "Warning" in line:
            warnings.append({"file": current_file, "message": line.strip()[:200]})
    return errors, warnings


def classify_error(msg: str) -> str:
    m = msg.lower()
    if "missing $ inserted" in m or "math shift" in m:
        return "math-mode imbalance: a $ or \\[ is unpaired, so text is parsed as math"
    if "missing }" in m or "extra }" in m or "unbalanced" in m:
        return "brace-group imbalance: a group is opened or closed in the wrong place"
    if "undefined control sequence" in m:
        return "unknown macro: the package that defines it is missing or misspelled"
    if "file `" in m and "not found" in m:
        return "missing file: image, bib or included .tex is not at the expected path"
    if "environment" in m and "undefined" in m:
        return "environment not defined: the package providing it was not loaded"
    if "runaway argument" in m:
        return "runaway argument: a closing brace is missing, so the argument never ends"
    return "see the message; the reported line is often a symptom, so check the fix order first"


def main(argv=None):
    ap = argparse.ArgumentParser(description="latex-doctor")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("scan"); p.add_argument("--project", required=True)
    p.add_argument("--out", default=None)

    p = sub.add_parser("build"); p.add_argument("--project", required=True)
    p.add_argument("--main", default=None); p.add_argument("--passes", type=int, default=3)
    p.add_argument("--out", default=None)

    p = sub.add_parser("report"); p.add_argument("--project", required=True)
    p.add_argument("--main", default=None); p.add_argument("--out", required=True)

    a = ap.parse_args()
    if a.cmd == "scan":
        rep = scan(a.project)
        if a.out:
            json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps(rep["summary"], ensure_ascii=False))
        return 0 if rep["summary"]["errors"] == 0 else 1
    if a.cmd == "build":
        rep = build(a.project, a.main, a.passes)
        if a.out:
            json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps({k: rep.get(k) for k in ("compiler", "compiler_available", "status",
                                                 "main", "passes", "converged", "reason")},
                         ensure_ascii=False))
        return 0 if rep.get("status") in ("success", "unavailable") else 1
    if a.cmd == "report":
        rep = scan(a.project)
        rep["build"] = build(a.project, a.main)
        json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps({"errors": rep["summary"]["errors"],
                          "warnings": rep["summary"]["warnings"],
                          "build": rep["build"].get("status")}, ensure_ascii=False))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
