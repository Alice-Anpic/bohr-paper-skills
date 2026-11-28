#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for nanopub-kit.

    python3 src/reproduce.py --pdf paper.pdf [--title ...] [--authors ...] [--year ...] \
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

import nanopub_kit as nk  # noqa: E402
import pdf_layout_read as core  # noqa: E402


def score_corpus(root: str, work: str) -> dict:
    if not os.path.isdir(root):
        return {}
    schema = json.load(open(os.path.join(ROOT, "references", "nanopub-schema.json"), encoding="utf-8"))
    rows, ok, total, schema_ok = [], 0, 0, 0
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        exp = json.load(open(os.path.join(d, "expected.json"), encoding="utf-8"))["claims"]
        res = core.analyse(os.path.join(d, "paper.pdf"), work, None, False)
        claims = nk.collect(res)
        ver = nk.verify(res, claims)
        pub = nk.build_pub(res, claims, {"title": "synthetic", "authors": "test",
                                         "year": "2024"})
        errs = nk.mini_validate(pub, schema)
        total += 1
        hit = len(claims) == exp
        ok += 1 if hit else 0
        schema_ok += 0 if errs else 1
        rows.append({"case": name, "expected": exp, "claims": len(claims),
                     "atomic": ver["split_claims"], "binding": ver["evidence_binding"],
                     "schema_errors": len(errs), "ok": hit})
    return {"cases": total, "correct": ok,
            "claim_count_accuracy": round(ok / total, 4) if total else None,
            "schema_valid_cases": schema_ok, "per_case": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--title", default=None)
    ap.add_argument("--authors", default=None)
    ap.add_argument("--year", default=None)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    result = core.analyse(args.pdf, args.out, None, False)
    claims = nk.collect(result)
    ver = nk.verify(result, claims)
    meta = {"title": args.title or "untitled", "authors": args.authors or "unknown",
            "year": args.year or "2024"}
    pub = nk.build_pub(result, claims, meta)
    schema = json.load(open(os.path.join(ROOT, "references", "nanopub-schema.json"), encoding="utf-8"))
    schema_errs = nk.mini_validate(pub, schema)
    corpus = score_corpus(args.corpus, os.path.join(args.out, "work")) if args.corpus else None

    out_json = os.path.join(args.out, "nanopub.json")
    json.dump(pub, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(os.path.join(args.out, "nanopub.trig"), "w", encoding="utf-8").write(nk.trig(pub))

    status = "success" if not schema_errs and (ver["evidence_binding"] or 0) >= 0.99 else "partial"
    payload = {
        "schema": "nanopub-kit/result/v1", "skill": nk.TOOL,
        "case_id": os.path.splitext(os.path.basename(args.pdf))[0],
        "status": status,
        "status_reason": (f"{len(claims)} atomic claims, evidence binding "
                          f"{ver['evidence_binding']}, {len(schema_errs)} schema error(s)"),
        "pdf": os.path.basename(args.pdf),
        "nanopub_path": "nanopub.json", "trig_path": "nanopub.trig",
        "nanopub": pub, "verify": ver, "schema_errors": schema_errs, "corpus": corpus,
        "evidence": {"claims": len(claims), "evidence_binding": ver["evidence_binding"],
                     "atomic_claims": ver["split_claims"],
                     "provenance_fields": sorted(pub["provenance"].keys())},
        "uncertainties": [
            {"kind": "atomicity_is_syntactic",
             "detail": "splitting follows semicolons and coordinating conjunctions; a semantically "
                       "compound claim written as one clause is not split"},
            {"kind": "truth_not_checked",
             "detail": "the run proves each claim is anchored in the source text; it does not prove "
                       "the claim is scientifically correct"},
        ],
        "elapsed_s": round(time.time() - t0, 2),
    }
    json.dump(payload, open(os.path.join(args.out, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    lines = [
        "$ python3 src/reproduce.py --pdf " + os.path.basename(args.pdf)
        + (" --corpus " + os.path.basename(args.corpus) if args.corpus else ""),
        f"claims={len(claims)} atomic={ver['split_claims']} "
        f"evidence_binding={ver['evidence_binding']}",
        f"schema_errors={len(schema_errs)} provenance_fields={len(pub['provenance'])}",
        f"corpus_claim_count_accuracy={(corpus or {}).get('claim_count_accuracy')} "
        f"schema_valid_cases={(corpus or {}).get('schema_valid_cases')}/"
        f"{(corpus or {}).get('cases')}",
        f"status={status} elapsed_s={payload['elapsed_s']}",
        "wrote results/result.json",
        "exit_code=0",
    ]
    for line in lines:
        print(line)
    open(os.path.join(args.out, "run.log"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
