#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for related-work-synth.

    python3 src/reproduce.py --section examples/related.md --bib examples/refs.bib \
            --corpus corpus --out results

Deliverables: results/result.json (evidence matrix + findings), results/related_work_outline.md
(the route-by-route outline the writer fills in) and results/run.log.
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

import related_synth as rs  # noqa: E402


def score_corpus(root: str) -> dict:
    if not os.path.isdir(root):
        return {}
    rows, exp_total, caught, clean_fp = [], 0, 0, None
    g_total = g_ok = 0
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        text = rs.read(os.path.join(d, "section.md"))
        bib = os.path.join(d, "refs.bib")
        exp = json.load(open(os.path.join(d, "expected.json"), encoding="utf-8"))
        paras = rs.sentences(text)
        titles, bib_order = rs.load_titles(bib)
        order_map = rs.number_order(paras, bib_order)
        mrows, works = rs.build_matrix(paras, titles, order_map)
        grouping = rs.group_works(works)
        rep = rs.audit(mrows, grouping)
        got = {f["code"] for f in rep["findings"]}
        hit = sorted(set(exp["codes"]) & got)
        exp_total += len(exp["codes"])
        caught += len(hit)
        if not exp["codes"]:
            clean_fp = len([f for f in rep["findings"] if f["severity"] in ("error", "warning")])
        groups_got = sorted(sorted(g["members"]) for g in grouping["groups"]
                            if g["route"] != "__ungrouped__")
        if exp.get("expect_groups"):
            g_total += 1
            ok = groups_got == sorted(sorted(g) for g in exp["expect_groups"])
            g_ok += 1 if ok else 0
        rows.append({"case": name, "expected": exp["codes"], "detected": hit,
                     "missed": sorted(set(exp["codes"]) - got),
                     "groups": groups_got,
                     "routes": [g["route"] for g in grouping["groups"]]})
    return {"cases": len(rows), "rule_expected": exp_total, "rule_detected": caught,
            "rule_recall": round(caught / exp_total, 4) if exp_total else None,
            "rule_clean_false_positives": clean_fp,
            "group_cases": g_total, "group_correct": g_ok,
            "grouping_accuracy": round(g_ok / g_total, 4) if g_total else None,
            "per_case": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--section", required=True)
    ap.add_argument("--bib", required=True)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    text = rs.read(args.section)
    paras = rs.sentences(text)
    titles, bib_order = rs.load_titles(args.bib)
    order_map = rs.number_order(paras, bib_order)
    rows, works = rs.build_matrix(paras, titles, order_map)
    grouping = rs.group_works(works)
    audit_rep = rs.audit(rows, grouping)
    outline_text = rs.outline(rows, grouping)
    outline_path = os.path.join(args.out, "related_work_outline.md")
    open(outline_path, "w", encoding="utf-8").write(
        outline_text + "\n\n## Findings\n\n" +
        "\n".join(f'- [{f["code"]}] sentence {f["sentence_index"]}: {f["message"]}'
                  for f in audit_rep["findings"]) + "\n")
    corpus = score_corpus(args.corpus) if args.corpus else None

    routes = [g for g in grouping["groups"] if g["route"] != "__ungrouped__" and len(g["members"]) >= 2]
    status = "success"
    reason = (f"{len(routes)} routes with multiple works, citations bound to sentences, no blocking "
              f"defect")
    if audit_rep["summary"]["errors"]:
        status = "partial"
        reason = f"{audit_rep['summary']['errors']} blocking defect(s) in the section"

    result = {
        "schema": rs.SCHEMA, "skill": {"name": "related-work-synth", "version": rs.VERSION},
        "case_id": os.path.splitext(os.path.basename(args.section))[0],
        "status": status, "status_reason": reason,
        "section": os.path.basename(args.section), "bib": os.path.basename(args.bib),
        "matrix": rows, "works": works, "grouping": grouping, "audit": audit_rep,
        "outline_path": os.path.basename(outline_path),
        "corpus": corpus,
        "evidence": {"locator": "sentence index + citation id; title term for each route",
                     "sentences": len(rows),
                     "cited_sentences": audit_rep["summary"]["cited_sentences"],
                     "routes": len(routes), "works": len(works),
                     "findings": len(audit_rep["findings"])},
        "uncertainties": [
            {"kind": "paraphrase_fidelity",
             "detail": "whether each verb about a cited work matches that work's own claims needs the "
                       "cited paper's text; this run checks binding, grouping and gap adjacency only"},
            {"kind": "gap_entailment",
             "detail": "RW03 verifies that cited literature precedes the gap sentence, not that the "
                       "gap logically follows from it"},
        ],
        "elapsed_s": round(time.time() - t0, 2),
    }
    json.dump(result, open(os.path.join(args.out, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    lines = [
        "$ python3 src/reproduce.py --section " + os.path.basename(args.section)
        + " --bib " + os.path.basename(args.bib)
        + (" --corpus " + os.path.basename(args.corpus) if args.corpus else ""),
        f"sentences={len(rows)} cited={audit_rep['summary']['cited_sentences']} "
        f"works={len(works)} routes={len(routes)}",
        f"errors={audit_rep['summary']['errors']} warnings={audit_rep['summary']['warnings']}",
        f"corpus_rule_recall={(corpus or {}).get('rule_recall')} "
        f"grouping_accuracy={(corpus or {}).get('grouping_accuracy')}",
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
