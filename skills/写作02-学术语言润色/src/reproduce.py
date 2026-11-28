#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for polish-audit.

    python3 src/reproduce.py --draft examples/draft.md --polished examples/polished.md \
            --corpus corpus --out results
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

import polish_audit as pa  # noqa: E402


def score_corpus(root: str) -> dict:
    cases_dir = os.path.join(root, "cases")
    rows, exp_total, caught, clean_fp = [], 0, 0, None
    if os.path.isdir(cases_dir):
        for name in sorted(os.listdir(cases_dir)):
            d = os.path.join(cases_dir, name)
            if not os.path.isdir(d):
                continue
            text = open(os.path.join(d, "draft.md"), encoding="utf-8").read()
            expected = json.load(open(os.path.join(d, "expected.json"),
                                      encoding="utf-8"))["codes"]
            rep = pa.run_audit(text)
            got = {f["code"] for f in rep["findings"]}
            hit = sorted(set(expected) & got)
            exp_total += len(expected)
            caught += len(hit)
            if not expected:
                clean_fp = len(got)
            rows.append({"case": name, "expected": expected, "detected": hit,
                         "missed": sorted(set(expected) - got),
                         "extra": sorted(got - set(expected))})
    drift_dir = os.path.join(root, "drift")
    drows, d_total, d_caught, d_fp = [], 0, 0, None
    if os.path.isdir(drift_dir):
        for name in sorted(os.listdir(drift_dir)):
            d = os.path.join(drift_dir, name)
            if not os.path.isdir(d):
                continue
            before = open(os.path.join(d, "before.md"), encoding="utf-8").read()
            after = open(os.path.join(d, "after.md"), encoding="utf-8").read()
            expected = json.load(open(os.path.join(d, "expected.json"),
                                      encoding="utf-8"))["expected_drift_kind"]
            rep = pa.run_diff(before, after)
            kinds = {x["kind"] for x in rep["fact_drift"]}
            if expected is None:
                d_fp = len(kinds)
                ok = not kinds
            else:
                d_total += 1
                ok = expected in kinds
                d_caught += 1 if ok else 0
            drows.append({"case": name, "expected": expected, "detected": sorted(kinds), "ok": ok})
    return {
        "rule_cases": len(rows), "rule_expected": exp_total, "rule_detected": caught,
        "rule_recall": round(caught / exp_total, 4) if exp_total else None,
        "rule_clean_false_positives": clean_fp,
        "drift_cases": d_total, "drift_detected": d_caught,
        "drift_recall": round(d_caught / d_total, 4) if d_total else None,
        "drift_clean_false_positives": d_fp,
        "rule_per_case": rows, "drift_per_case": drows,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True)
    ap.add_argument("--polished", default=None)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    draft = open(args.draft, encoding="utf-8").read()
    audit = pa.run_audit(draft)
    diff = None
    audit_after = None
    if args.polished and os.path.isfile(args.polished):
        polished_text = open(args.polished, encoding="utf-8").read()
        diff = pa.run_diff(draft, polished_text)
        audit_after = pa.run_audit(polished_text)
    corpus = score_corpus(args.corpus) if args.corpus and os.path.isdir(args.corpus) else None

    # the deliverable is the polished text, so the verdict is taken on the *after* audit
    status = "success"
    reason = "no fact drift and no error-severity finding after polishing"
    if audit_after is None:
        status = "partial"
        reason = "no polished text supplied: only the draft was audited"
    elif diff["fact_drift"]:
        status = "partial"
        reason = f"{diff['drift_summary']['total']} fact-drift event(s) require review"
    elif audit_after["summary"]["errors"]:
        status = "partial"
        reason = f"{audit_after['summary']['errors']} error-severity finding(s) remain after polishing"

    result = {
        "schema": pa.SCHEMA,
        "skill": {"name": "polish-audit", "version": pa.VERSION},
        "case_id": os.path.splitext(os.path.basename(args.draft))[0],
        "status": status,
        "status_reason": reason,
        "audit": audit,
        "audit_after": audit_after,
        "diff": diff,
        "corpus": corpus,
        "evidence": {
            "locator": "draft line number for audit findings; before/after sentence pairs for drift",
            "findings": len(audit["findings"]),
            "changes": len(diff["changes"]) if diff else 0,
            "fact_drift": diff["drift_summary"]["total"] if diff else 0,
        },
        "uncertainties": [
            {"kind": "rule_coverage",
             "detail": "8 rule codes only; defects outside them are not reported, and a clean "
                       "audit does not mean the prose is good"},
            {"kind": "meaning_preserved",
             "detail": "drift detection covers numbers, citations, hedge strength, negation, units "
                       "and cross-references; a reorganisation that preserves all of those can "
                       "still shift meaning"},
        ],
        "elapsed_s": round(time.time() - t0, 2),
    }
    out_json = os.path.join(args.out, "result.json")
    json.dump(result, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    lines = [
        "$ python3 src/reproduce.py --draft " + os.path.basename(args.draft)
        + (" --polished " + os.path.basename(args.polished) if args.polished else "")
        + (" --corpus " + os.path.basename(args.corpus) if args.corpus else ""),
        f"audit_before errors={audit['summary']['errors']} warnings={audit['summary']['warnings']}",
        f"audit_after errors={(audit_after or {}).get('summary', {}).get('errors')} "
        f"warnings={(audit_after or {}).get('summary', {}).get('warnings')}",
        f"changes={len(diff['changes']) if diff else 0} "
        f"fact_drift={(diff or {}).get('drift_summary', {}).get('total', 0)}",
        f"corpus_rule_recall={(corpus or {}).get('rule_recall')} "
        f"corpus_drift_recall={(corpus or {}).get('drift_recall')}",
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
