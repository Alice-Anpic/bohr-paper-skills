#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for latex-doctor.

    python3 src/reproduce.py --project <dir> [--corpus <dir>] --out results

Steps: static scan of the project -> build attempt (honest 'unavailable' when no TeX engine is
installed) -> optional scoring over a labelled fault corpus -> results/result.json + run.log.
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

import latex_doctor as doc  # noqa: E402


def score_corpus(corpus_dir: str) -> dict:
    cases = sorted(d for d in os.listdir(corpus_dir) if os.path.isdir(os.path.join(corpus_dir, d)))
    per_case, expected_total, caught = [], 0, 0
    clean_fp = None
    for name in cases:
        proj = os.path.join(corpus_dir, name)
        exp_file = os.path.join(proj, "expected.json")
        expected = json.load(open(exp_file, encoding="utf-8"))["faults"] if os.path.isfile(exp_file) else []
        rep = doc.scan(proj)
        got = {f["code"] for f in rep["findings"] if f["severity"] in ("error", "warning")}
        want = {e["code"] for e in expected}
        expected_total += len(want)
        hit = sorted(want & got)
        caught += len(hit)
        if not want:
            clean_fp = len(got)
        per_case.append({"case": name, "expected": sorted(want), "detected": hit,
                         "missed": sorted(want - got), "extra": sorted(got - want)})
    return {
        "cases": len(cases),
        "expected_faults": expected_total,
        "detected": caught,
        "recall": round(caught / expected_total, 4) if expected_total else None,
        "clean_case_false_positives": clean_fp,
        "per_case": per_case,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--out", default="results")
    ap.add_argument("--main", default=None)
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    scan = doc.scan(args.project)
    build = doc.build(args.project, args.main)
    corpus = score_corpus(args.corpus) if args.corpus and os.path.isdir(args.corpus) else None

    solved = [f for f in scan["findings"] if f["severity"] == "error"]
    result = {
        "schema": "latex-doctor/result/v1",
        "skill": {"name": "latex-doctor", "version": "1.0.0"},
        "case_id": os.path.basename(os.path.abspath(args.project)),
        "status": ("success" if not solved else "partial"),
        "status_reason": ("no blocking defect found by static analysis"
                          if not solved else
                          f"{len(solved)} blocking defect(s) located in source"),
        "project": scan["project"],
        "tex_files": scan["tex_files"],
        "findings": scan["findings"],
        "fix_order": scan["fix_order"],
        "summary": scan["summary"],
        "build": build,
        "corpus": corpus,
        "evidence": {
            "locator": "file + line + column inside the project sources",
            "findings_total": len(scan["findings"]),
            "findings_with_line": sum(1 for f in scan["findings"] if f["line"]),
            "corpus_cases": (corpus or {}).get("cases"),
        },
        "uncertainties": [
            {"kind": "no_compiler",
             "detail": "this machine has no TeX engine, so compilation was not performed and no "
                       "compiled PDF is claimed; the static layer is verified against a labelled "
                       "corpus, the build layer is not"},
        ] if not build.get("compiler_available") else [],
        "elapsed_s": round(time.time() - t0, 2),
    }
    out_json = os.path.join(args.out, "result.json")
    json.dump(result, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    lines = [
        "$ python3 src/reproduce.py --project " + os.path.basename(args.project)
        + (" --corpus " + os.path.basename(args.corpus) if args.corpus else ""),
        f"tex_files={len(scan['tex_files'])} errors={scan['summary']['errors']} "
        f"warnings={scan['summary']['warnings']}",
        f"build_status={build.get('status')} compiler={build.get('compiler')}",
        f"corpus_recall={(corpus or {}).get('recall')} "
        f"clean_false_positives={(corpus or {}).get('clean_case_false_positives')}",
        f"status={result['status']} elapsed_s={result['elapsed_s']}",
        "wrote results/result.json",
        "exit_code=0",
    ]
    for line in lines:
        print(line)
    open(os.path.join(args.out, "run.log"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
