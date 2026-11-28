#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for kg-kit.

    python3 src/reproduce.py --pdf paper.pdf [--query "S|R|O"] --corpus corpus --out results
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

import kg_kit as kk  # noqa: E402
import pdf_layout_read as core  # noqa: E402


def score_corpus(root: str, work: str) -> dict:
    if not os.path.isdir(root):
        return {}
    rows, trip_ok, graph_ok, total = [], 0, 0, 0
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        exp = json.load(open(os.path.join(d, "expected.json"), encoding="utf-8"))
        res = core.analyse(os.path.join(d, "paper.pdf"), work, None, False)
        aliases, conflicts, triples, mentions = kk.collect(res)
        nodes, _, _ = kk.resolve(aliases, triples, mentions)
        got = sorted([t["subject_id"], t["relation"], t["object"]] for t in triples)
        want = sorted([[a, b, c] for a, b, c in exp["triples"]])
        ids = {n["id"] for n in nodes}
        merged_ok = all(m in ids for m in exp["must_merge"]) and not any(" " in i for i in ids)
        trip_ok += 1 if got == want else 0
        graph_ok += 1 if (len(nodes) == exp["nodes"] and merged_ok) else 0
        total += 1
        rows.append({"case": name, "triples_ok": got == want, "got": got, "want": want,
                     "nodes": len(nodes), "nodes_expected": exp["nodes"],
                     "must_merge": exp["must_merge"], "merged_ok": merged_ok})
    return {"cases": total, "triples_correct": trip_ok,
            "triple_accuracy": round(trip_ok / total, 4) if total else None,
            "graph_correct": graph_ok,
            "node_alias_accuracy": round(graph_ok / total, 4) if total else None,
            "per_case": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--query", action="append", default=None)
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    result = core.analyse(args.pdf, args.out, None, False)
    aliases, conflicts, triples, mentions = kk.collect(result)
    nodes, _a, _f = kk.resolve(aliases, triples, mentions)
    ver = kk.verify(result, triples)
    graph = {"nodes": nodes, "edges": triples, "aliases": aliases, "conflicts": conflicts}

    answers = []
    for q in (args.query or ["-|improve|-", "-|reduce|-"]):
        parts = (q.split("|") + ["", "", ""])[:3]
        sub = None if parts[0].strip() in ("", "-") else parts[0].strip()
        rel = None if parts[1].strip() in ("", "-") else parts[1].strip()
        ob = None if parts[2].strip() in ("", "-") else parts[2].strip()
        hits = kk.query(graph, sub, rel, ob)
        answers.append({"query": q, "hits": len(hits), "evidence": hits[:5]})

    corpus = score_corpus(args.corpus, os.path.join(args.out, "work")) if args.corpus else None
    json.dump({"schema": kk.SCHEMA, "graph": graph, "verify": ver, "queries": answers},
              open(os.path.join(args.out, "kg.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    answered = sum(1 for a in answers if a["hits"] > 0)
    status = "success" if (ver["edge_binding"] or 0) >= 0.99 else "partial"
    payload = {
        "schema": "kg-kit/result/v1", "skill": {"name": "kg-kit", "version": kk.VERSION},
        "case_id": os.path.splitext(os.path.basename(args.pdf))[0],
        "status": status,
        "status_reason": (f"{len(triples)} edges over {len(nodes)} nodes, edge binding "
                          f"{ver['edge_binding']}, {answered}/{len(answers)} queries answered"),
        "pdf": os.path.basename(args.pdf),
        "graph_path": "kg.json",
        "graph": graph, "verify": ver, "aliases_resolved": len(aliases),
        "conflicts": conflicts, "queries": answers, "corpus": corpus,
        "evidence": {"edges": len(triples), "nodes": len(nodes), "alias_pairs": len(aliases),
                     "conflicts": len(conflicts), "edge_binding": ver["edge_binding"],
                     "queries_answered": answered, "queries_total": len(answers)},
        "uncertainties": [
            {"kind": "pattern_extraction",
             "detail": "one pattern family and a fixed verb vocabulary; relations phrased otherwise are "
                       "missed"},
            {"kind": "no_world_knowledge",
             "detail": "nodes exist only if they appear in the text, so the graph can be smaller than a "
                       "reader expects — deliberately, to avoid invented entities"},
        ],
        "elapsed_s": round(time.time() - t0, 2),
    }
    json.dump(payload, open(os.path.join(args.out, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    lines = [
        "$ python3 src/reproduce.py --pdf " + os.path.basename(args.pdf)
        + (" --corpus " + os.path.basename(args.corpus) if args.corpus else ""),
        f"nodes={len(nodes)} edges={len(triples)} alias_pairs={len(aliases)} "
        f"conflicts={len(conflicts)}",
        f"edge_binding={ver['edge_binding']} queries_answered={answered}/{len(answers)}",
        f"corpus_triple_accuracy={(corpus or {}).get('triple_accuracy')} "
        f"node_alias_accuracy={(corpus or {}).get('node_alias_accuracy')}",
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
