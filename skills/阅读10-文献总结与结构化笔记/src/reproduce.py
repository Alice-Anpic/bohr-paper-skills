#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for note-kit.

    python3 src/reproduce.py --pdf examples/paper.pdf --corpus corpus --out results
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

import note_kit as nk  # noqa: E402


def score_corpus(root: str, work: str) -> dict:
    if not os.path.isdir(root):
        return {}
    rows, ok, total = [], 0, 0
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        exp = json.load(open(os.path.join(d, "expected.json"), encoding="utf-8"))["roles"]
        rep = nk.analyse_pdf(os.path.join(d, "paper.pdf"), work)
        got = rep["matrix"]["roles_present"]
        hit = sorted(exp) == sorted(got)
        total += 1
        ok += 1 if hit else 0
        rows.append({"case": name, "expected": sorted(exp), "detected": sorted(got),
                     "ok": hit, "notes": len(rep["notes"]),
                     "anchor_fidelity": rep["verify"]["fidelity"]})
    return {"cases": total, "correct": ok,
            "role_detection_accuracy": round(ok / total, 4) if total else None,
            "per_case": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    rep = nk.analyse_pdf(args.pdf, args.out)
    work = os.path.join(args.out, "work")
    os.makedirs(work, exist_ok=True)
    corpus = score_corpus(args.corpus, work) if args.corpus else None

    notes_path = os.path.join(args.out, "notes.md")
    open(notes_path, "w", encoding="utf-8").write(rep["_markdown"] + "\n")

    status = "success" if rep["verify"]["fidelity"] >= 0.99 else "partial"
    result = {
        "schema": nk.SCHEMA, "skill": {"name": "note-kit", "version": nk.VERSION},
        "case_id": os.path.splitext(os.path.basename(args.pdf))[0],
        "status": status,
        "status_reason": (f"{len(rep['notes'])} notes over {len(rep['sections'])} sections, "
                          f"anchor fidelity {rep['verify']['fidelity']}"),
        "pdf": rep["pdf"], "page_count": rep["page_count"],
        "sections": rep["sections"], "notes": rep["notes"], "verify": rep["verify"],
        "matrix": rep["matrix"], "corpus": corpus,
        "notes_path": os.path.basename(notes_path),
        "evidence": {"locator": "page + bbox + block_id per note, verified by substring",
                     "notes": len(rep["notes"]),
                     "anchor_fidelity": rep["verify"]["fidelity"],
                     "roles_present": rep["matrix"]["roles_present"],
                     "roles_missing": rep["matrix"]["roles_missing"],
                     "sections_without_notes": rep["matrix"]["sections_without_notes"]},
        "uncertainties": [
            {"kind": "role_detection",
             "detail": "roles come from sentence patterns; a finding without a comparative verb or a "
                       "number is missed and appears as a gap in the matrix"},
            {"kind": "anchor_is_not_a_judgement",
             "detail": "a verified anchor proves the excerpt sits in that block, not that the excerpt "
                       "is the best evidence for the role"},
        ],
        "elapsed_s": round(time.time() - t0, 2),
    }
    json.dump(result, open(os.path.join(args.out, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    lines = [
        "$ python3 src/reproduce.py --pdf " + os.path.basename(args.pdf)
        + (" --corpus " + os.path.basename(args.corpus) if args.corpus else ""),
        f"sections={len(rep['sections'])} notes={len(rep['notes'])} "
        f"anchor_fidelity={rep['verify']['fidelity']}",
        f"roles_present={rep['matrix']['roles_present']} missing={rep['matrix']['roles_missing']}",
        f"sections_without_notes={len(rep['matrix']['sections_without_notes'])}",
        f"corpus_role_accuracy={(corpus or {}).get('role_detection_accuracy')}",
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
