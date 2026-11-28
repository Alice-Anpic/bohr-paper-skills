#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for methods-audit.

    python3 src/reproduce.py --section examples/methods.md --config examples/config.json \
            --log examples/run.log --corpus corpus --out results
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

import methods_audit as ma  # noqa: E402


def score_corpus(root: str) -> dict:
    if not os.path.isdir(root):
        return {}
    rows, exp_total, caught, clean_fp = [], 0, 0, None
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        exp = json.load(open(os.path.join(d, "expected.json"), encoding="utf-8"))["codes"]
        section = ma.read(os.path.join(d, "methods.md"))
        cfg = ma.parse_config(os.path.join(d, "config.json"))
        pairs, runs, _ = ma.parse_log(os.path.join(d, "run.log"))
        rep = ma.check(section, cfg, pairs, runs)
        got = {f["code"] for f in rep["findings"]}
        hit = sorted(set(exp) & got)
        exp_total += len(exp)
        caught += len(hit)
        if not exp:
            clean_fp = len([f for f in rep["findings"] if f["severity"] in ("error", "warning")])
        rows.append({"case": name, "expected": exp, "detected": hit,
                     "missed": sorted(set(exp) - got),
                     "extra": sorted(got - set(exp))})
    return {"cases": len(rows), "expected": exp_total, "detected": caught,
            "recall": round(caught / exp_total, 4) if exp_total else None,
            "clean_false_positives": clean_fp, "per_case": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--section", required=True)
    ap.add_argument("--config", default=None)
    ap.add_argument("--log", default=None)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    section_text = ma.read(args.section)
    cfg = ma.parse_config(args.config)
    pairs, log_runs, _ = ma.parse_log(args.log)
    rep = ma.check(section_text, cfg, pairs, log_runs)
    corpus = score_corpus(args.corpus) if args.corpus else None

    checklist_path = os.path.join(args.out, "methods_checklist.md")
    open(checklist_path, "w", encoding="utf-8").write(ma.checklist_md(rep, cfg, pairs) + "\n")

    matched = sum(1 for c in rep["comparison"] if c["status"] == "match")
    mismatched = sum(1 for c in rep["comparison"] if c["status"] == "MISMATCH")
    status = "success" if rep["summary"]["errors"] == 0 else "partial"
    result = {
        "schema": ma.SCHEMA, "skill": {"name": "methods-audit", "version": ma.VERSION},
        "case_id": os.path.splitext(os.path.basename(args.section))[0],
        "status": status,
        "status_reason": (f"{matched} params matched, {mismatched} mismatched, "
                          f"{len(rep['summary']['checklist_missing'])} checklist items missing"),
        "section": os.path.basename(args.section),
        "config": os.path.basename(args.config) if args.config else None,
        "log": os.path.basename(args.log) if args.log else None,
        **rep,
        "checklist_path": os.path.basename(checklist_path),
        "corpus": corpus,
        "evidence": {"locator": "parameter name + config line + the sentence stating it",
                     "parameters_compared": rep["summary"]["parameters_compared"],
                     "log_runs": log_runs,
                     "checklist_missing": rep["summary"]["checklist_missing"]},
        "uncertainties": [
            {"kind": "config_is_ground_truth",
             "detail": "a mismatch may be a stale config rather than a wrong sentence; both values "
                       "are printed so a human can decide which side to fix"},
            {"kind": "design_quality",
             "detail": "completeness and consistency are checked; whether the design is adequate for "
                       "the claim is not, and is not implied"},
        ],
        "elapsed_s": round(time.time() - t0, 2),
    }
    json.dump(result, open(os.path.join(args.out, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    lines = [
        "$ python3 src/reproduce.py --section " + os.path.basename(args.section)
        + " --config " + os.path.basename(args.config or "")
        + " --log " + os.path.basename(args.log or "")
        + (" --corpus " + os.path.basename(args.corpus) if args.corpus else ""),
        f"config_keys={len(cfg)} parameters_compared={rep['summary']['parameters_compared']} "
        f"matched={matched} mismatched={mismatched}",
        f"checklist_missing={rep['summary']['checklist_missing']} log_runs={log_runs}",
        f"errors={rep['summary']['errors']} warnings={rep['summary']['warnings']}",
        f"corpus_recall={(corpus or {}).get('recall')} "
        f"clean_false_positives={(corpus or {}).get('clean_false_positives')}",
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
