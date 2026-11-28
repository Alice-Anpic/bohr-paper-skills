#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kg-kit: a small, evidence-linked knowledge graph from a paper.

    python3 kg_kit.py build --pdf paper.pdf --out work/

The interesting failures in this task are not "no edges extracted" but:
  * an entity invented from world knowledge instead of appearing in the text;
  * two surfaces of one entity never merged (duplicate nodes), or
  * two different entities merged because a surface looks similar (wrong node).
So the graph is built from patterns only, every node and edge keeps the block it came from, and
alias resolution is a separate, measured step with an explicit conflict report.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdf_layout_read as core  # noqa: E402

SCHEMA = "kg-kit/result/v1"
VERSION = "1.0.0"

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[\u4e00-\u9fff])")
ACRONYM_DEF = re.compile(r"([A-Z][A-Za-z0-9\-]*(?:\s+(?:of|for|with|and|from|to|in|on)?\s*"
                         r"[A-Z][A-Za-z0-9\-]*){1,6})\s*\(([A-Z]{2,8})\)")
REL_WORDS = (r"(?:improves?|reduces?|increases?|outperforms?|achieves?|degrades?|requires?|"
             r"enables?|obtains?|yields?|gains?|surpasses?|beats?|exceeds?|reaches?|boosts?|"
             r"lowers?|cuts?|delivers?|performs?)")
# A determiner may precede the subject and one lower-case noun may sit between subject and verb
# ('The GloVe baseline reduces latency over BERT by 8%'). The predicate tail is parsed afterwards,
# because letting the object pattern absorb 'on/over/by' dropped the qualifier and turned the
# qualifier's entity into a second node.
TRIPLE = re.compile(
    r"(?:The |A |An |Our |This )?"
    r"(?P<s>[A-Z][A-Za-z0-9\-]{1,24})"
    r"(?:\s+[a-z][a-z\-]{2,12}){0,2}?"
    r"\s+(?P<rel>" + REL_WORDS + r")\s+"
    r"(?P<tail>[^.;]{2,90})", re.M)
QUAL_SPLIT = re.compile(r"\s+(?:on|over|by|to)\s+")
METRIC_HINT = re.compile(r"\b(?:accuracy|f1|bleu|precision|recall|auc|rmse|latency|throughput|"
                         r"perplexity|score)\b", re.I)
# pronouns and determiners are capitalised like entities but are not entities
SUBJECT_STOP = {"it", "this", "that", "these", "those", "they", "we", "our", "the", "a", "an",
                "there", "here", "such", "its", "their", "his", "her", "both", "each", "all"}


def clean(text: str) -> str:
    def join(m):
        tok = re.search(r"[A-Za-z][A-Za-z-]*$", m.string[:m.start()])
        if tok and "-" in tok.group(0):
            return "-" + m.group(1)
        return m.group(1)

    t = re.sub(r"-\n\s*([a-z][A-Za-z']*)", join, text)
    return re.sub(r"[ \t]+", " ", t.replace("\n", " ")).strip()


def sentences(text: str):
    return [s.strip() for s in SENT_SPLIT.split(text) if s.strip()]


def norm(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s).strip()
    if s.endswith("s") and not s.endswith("ss") and len(s) > 4:
        s = s[:-1]
    return s


def collect(result: dict):
    """Alias definitions, mentions and triple candidates, all with block anchors."""
    aliases, conflicts, triples, mentions = [], [], [], []
    defined = {}
    section = ""
    for b in result["blocks"]:
        if b["type"] in ("heading", "title"):
            section = b["text"].split("\n")[0].strip()
            continue
        if b["type"] not in ("paragraph", "caption", "table_text"):
            continue
        text = clean(b["text"])
        if len(text) < 20:
            continue
        for m in ACRONYM_DEF.finditer(text):
            full, abbr = m.group(1).strip(), m.group(2)
            prev = defined.get(abbr)
            if prev and norm(prev) != norm(full):
                # two different expansions for one acronym: do NOT merge, report the conflict
                conflicts.append({"abbr": abbr, "first": prev, "second": full,
                                  "page": b["page"], "block_id": b["id"]})
            else:
                defined[abbr] = full
                aliases.append({"abbr": abbr, "full": full, "page": b["page"],
                                "bbox": b["bbox"], "block_id": b["id"]})
        for sent in sentences(text):
            for m in TRIPLE.finditer(sent):
                s_, rel = m.group("s"), m.group("rel")
                if s_.lower() in SUBJECT_STOP:
                    continue
                parts = QUAL_SPLIT.split(m.group("tail").strip(), maxsplit=2)
                o_ = parts[0].strip()
                qual = ", ".join(x.strip() for x in parts[1:] if x.strip())
                if not o_ or not (METRIC_HINT.search(o_) or METRIC_HINT.search(sent)):
                    continue
                triples.append({
                    "subject": s_, "relation": rel.rstrip("s").lower() if rel.endswith("s") else rel.lower(),
                    "object": o_, "qualifier": qual,
                    "page": b["page"], "bbox": b["bbox"], "block_id": b["id"],
                    "section": section, "quote": sent[:200],
                })
            for tok in re.findall(r"\b[A-Z][A-Za-z0-9\-]{1,24}\b", sent):
                mentions.append({"surface": tok, "page": b["page"], "block_id": b["id"]})
    for i, t in enumerate(triples):
        t["edge_id"] = f"e{i + 1:03d}"
    return aliases, conflicts, triples, mentions


def resolve(aliases, triples, mentions):
    """Canonicalise surfaces through the acronym table; never merge on similarity alone."""
    abbr_of = {norm(a["abbr"]): a["abbr"] for a in aliases}
    full_of = {norm(a["full"]): a["abbr"] for a in aliases}
    canonical = {}
    for a in aliases:
        canonical[norm(a["abbr"])] = a["abbr"]
        canonical[norm(a["full"])] = a["abbr"]
    for t in triples:
        for side in ("subject", "object"):
            key = norm(t[side])
            t[side + "_id"] = canonical.get(key, t[side])
    nodes = {}
    for t in triples:
        for side in ("subject", "object"):
            nid = t[side + "_id"]
            nodes.setdefault(nid, {"id": nid, "surfaces": set(), "pages": set()})
            nodes[nid]["surfaces"].add(t[side])
            nodes[nid]["pages"].add(t["page"])
    for m in mentions:
        nid = canonical.get(norm(m["surface"]))
        if nid and nid in nodes:
            nodes[nid]["surfaces"].add(m["surface"])
    for n in nodes.values():
        n["surfaces"] = sorted(n["surfaces"])
        n["pages"] = sorted(n["pages"])
    return list(nodes.values()), abbr_of, full_of


def verify(result: dict, edges: list[dict]) -> dict:
    blocks = {b["id"]: b for b in result["blocks"]}
    ok, bad = 0, []
    for e in edges:
        b = blocks.get(e["block_id"])
        if not b:
            bad.append({"edge_id": e["edge_id"], "why": "block missing"})
            continue
        hay = clean(b["text"])
        quote = e["quote"][:60]
        if b["page"] == e["page"] and quote and quote in hay:
            ok += 1
        else:
            bad.append({"edge_id": e["edge_id"], "why": "quote not found in anchored block"})
    return {"edges": len(edges), "verified": ok,
            "edge_binding": round(ok / len(edges), 4) if edges else None,
            "failures": bad[:20]}


def query(graph, subject=None, relation=None, obj=None):
    hits = []
    for e in graph["edges"]:
        if subject and norm(subject) not in (norm(e["subject_id"]), norm(e["subject"])):
            continue
        if relation and relation.lower() not in e["relation"]:
            continue
        if obj and norm(obj) not in (norm(e["object_id"]), norm(e["object"])):
            continue
        hits.append({"edge_id": e["edge_id"], "triple": [e["subject"], e["relation"], e["object"]],
                     "qualifier": e["qualifier"], "page": e["page"], "quote": e["quote"][:120]})
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--query", action="append", default=None,
                    help="subject|relation|object, '-' to skip a slot")
    a = ap.parse_args(argv)

    os.makedirs(a.out, exist_ok=True)
    result = core.analyse(a.pdf, a.out, None, False)
    aliases, conflicts, triples, mentions = collect(result)
    nodes, _abbr, _full = resolve(aliases, triples, mentions)
    ver = verify(result, triples)

    graph = {"nodes": nodes, "edges": triples, "aliases": aliases, "conflicts": conflicts}
    answers = []
    for q in (a.query or []):
        parts = (q.split("|") + ["", "", ""])[:3]
        sub = None if parts[0].strip() in ("", "-") else parts[0].strip()
        rel = None if parts[1].strip() in ("", "-") else parts[1].strip()
        ob = None if parts[2].strip() in ("", "-") else parts[2].strip()
        hits = query(graph, sub, rel, ob)
        answers.append({"query": q, "hits": len(hits), "evidence": hits[:5]})

    payload = {
        "schema": SCHEMA, "skill": {"name": "kg-kit", "version": VERSION},
        "case_id": os.path.splitext(os.path.basename(a.pdf))[0],
        "status": "success" if (ver["edge_binding"] or 0) >= 0.99 else "partial",
        "graph": graph,
        "aliases_resolved": len(aliases),
        "conflicts": conflicts,
        "verify": ver,
        "queries": answers,
        "evidence": {"edges": len(triples), "nodes": len(nodes),
                     "alias_pairs": len(aliases), "conflicts": len(conflicts),
                     "edge_binding": ver["edge_binding"]},
        "uncertainties": [
            {"kind": "pattern_extraction",
             "detail": "edges come from a relation vocabulary and a subject-verb-object pattern; a "
                       "relation phrased outside it is missed, and the edge count shows that"},
            {"kind": "no_world_knowledge",
             "detail": "nodes exist only if they appear in the text; nothing is added from background "
                       "knowledge, which is why the graph can be smaller than a reader expects"},
        ],
    }
    json.dump(payload, open(os.path.join(a.out, "kg.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(json.dumps({"nodes": len(nodes), "edges": len(triples),
                      "aliases": len(aliases), "conflicts": len(conflicts),
                      "edge_binding": ver["edge_binding"],
                      "queries": [{"q": x["query"], "hits": x["hits"]} for x in answers]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
