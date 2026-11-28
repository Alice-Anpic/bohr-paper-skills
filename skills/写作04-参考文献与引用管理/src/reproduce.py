#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for cite-audit.

    python3 src/reproduce.py --tex examples/paper/main.tex --bib examples/paper/refs.bib \
            --corpus corpus --out results

Produces results/result.json, results/main.renumbered.tex (the deliverable requested by the topic:
a manuscript whose numbering is consistent) and results/run.log.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import cite_audit as ca  # noqa: E402


def score_corpus(root: str) -> dict:
    rows, exp_total, caught, clean_fp = [], 0, 0, None
    d_total = d_ok = r_total = r_ok = 0
    if not os.path.isdir(root):
        return {}
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        tex = ca.read(os.path.join(d, "main.tex"))
        bib = ca.read(os.path.join(d, "refs.bib"))
        exp = json.load(open(os.path.join(d, "expected.json"), encoding="utf-8"))
        entries, order = ca.parse_bib(bib)
        rep = ca.audit(tex, entries, order, "main.tex", "refs.bib")
        got = {f["code"] for f in rep["findings"]}
        hit = sorted(set(exp["codes"]) & got)
        exp_total += len(exp["codes"])
        caught += len(hit)
        if not exp["codes"]:
            clean_fp = len([f for f in rep["findings"] if f["severity"] in ("error", "warning")])
        groups = ca.dedupe(entries, order)
        expect_groups = exp.get("expect_dedupe")
        if expect_groups is not None:
            d_total += 1
            ok = (sorted(sorted(g["members"]) for g in groups) ==
                  sorted(sorted(g) for g in expect_groups))
            d_ok += 1 if ok else 0
        new_tex, mapping, moves = ca.renumber(tex)
        nums = [c["number"] for c in ca.find_citations(new_tex) if c["style"] == "numeric"]
        first_seen = []
        for n in nums:
            if n not in first_seen:
                first_seen.append(n)
        if nums:
            r_total += 1
            r_ok += 1 if first_seen == list(range(1, len(first_seen) + 1)) else 0
        rows.append({"case": name, "expected": exp["codes"], "detected": hit,
                     "missed": sorted(set(exp["codes"]) - got),
                     "dedupe_groups": [g["members"] for g in groups],
                     "renumber_first_seen": first_seen})
    return {"cases": len(rows), "rule_expected": exp_total, "rule_detected": caught,
            "rule_recall": round(caught / exp_total, 4) if exp_total else None,
            "rule_clean_false_positives": clean_fp,
            "dedupe_cases": d_total, "dedupe_correct": d_ok,
            "dedupe_accuracy": round(d_ok / d_total, 4) if d_total else None,
            "renumber_cases": r_total, "renumber_contiguous": r_ok,
            "renumber_accuracy": round(r_ok / r_total, 4) if r_total else None,
            "per_case": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tex", required=True)
    ap.add_argument("--bib", required=True)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    tex = ca.read(args.tex)
    entries, order = ca.parse_bib(ca.read(args.bib))
    audit_rep = ca.audit(tex, entries, order, os.path.basename(args.tex),
                         os.path.basename(args.bib))
    groups = ca.dedupe(entries, order)
    new_tex, mapping, moves = ca.renumber(tex)
    renumbered_path = os.path.join(args.out, "main.renumbered.tex")
    open(renumbered_path, "w", encoding="utf-8").write(new_tex)
    corpus = score_corpus(args.corpus) if args.corpus else None

    nums_after = [c["number"] for c in ca.find_citations(new_tex) if c["style"] == "numeric"]
    first_seen = []
    for n in nums_after:
        if n not in first_seen:
            first_seen.append(n)
    contiguous = first_seen == list(range(1, len(first_seen) + 1))

    # the deliverable is the *renumbered* manuscript, so the verdict is taken after the fix
    audit_after = ca.audit(new_tex, entries, order, os.path.basename(renumbered_path),
                           os.path.basename(args.bib))
    status = "success"
    reason = "numbering is contiguous after renumbering and no blocking defect remains"
    if audit_after["summary"]["errors"]:
        status = "partial"
        reason = (f"{audit_after['summary']['errors']} blocking defect(s) survive renumbering and "
                  f"need a source edit")
    elif groups:
        status = "partial"
        reason = (f"{len(groups)} duplicate-entry group(s) proposed for merge; merging changes the "
                  f"reference list and needs approval")

    result = {
        "schema": ca.SCHEMA, "skill": {"name": "cite-audit", "version": ca.VERSION},
        "case_id": os.path.splitext(os.path.basename(args.tex))[0],
        "status": status, "status_reason": reason,
        "tex": os.path.basename(args.tex), "bib": os.path.basename(args.bib),
        "bibliography_entries": len(entries),
        "audit": audit_rep,
        "audit_after": audit_after,
        "dedupe": groups,
        "renumber": {"changed": new_tex != tex, "moves": moves, "mapping": mapping,
                     "first_seen_after": first_seen, "contiguous": contiguous,
                     "output": os.path.basename(renumbered_path)},
        "corpus": corpus,
        "evidence": {"locator": "file + line for findings; key/number mapping for renumbering",
                     "findings": len(audit_rep["findings"]),
                     "dedupe_groups": len(groups), "renumber_moves": len(moves)},
        "uncertainties": [
            {"kind": "claim_citation_match",
             "detail": "whether a cited work actually supports its sentence needs the cited paper's "
                       "content; this run checks placement, numbering and metadata only"},
        ],
        "elapsed_s": round(time.time() - t0, 2),
    }
    out_json = os.path.join(args.out, "result.json")
    json.dump(result, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    lines = [
        "$ python3 src/reproduce.py --tex " + os.path.basename(args.tex)
        + " --bib " + os.path.basename(args.bib)
        + (" --corpus " + os.path.basename(args.corpus) if args.corpus else ""),
        f"entries={len(entries)} citations={audit_rep['citations']['total']} "
        f"errors={audit_rep['summary']['errors']} warnings={audit_rep['summary']['warnings']}",
        f"dedupe_groups={len(groups)} renumber_moves={len(moves)} contiguous={contiguous}",
        f"corpus_rule_recall={(corpus or {}).get('rule_recall')} "
        f"dedupe_accuracy={(corpus or {}).get('dedupe_accuracy')} "
        f"renumber_accuracy={(corpus or {}).get('renumber_accuracy')}",
        f"status={status} elapsed_s={result['elapsed_s']}",
        "wrote results/result.json",
        "exit_code=0",
    ]
    for line in lines:
        print(line)
    open(os.path.join(args.out, "run.log"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
