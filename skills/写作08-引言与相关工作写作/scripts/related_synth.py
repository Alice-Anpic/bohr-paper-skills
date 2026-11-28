#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""related-work-synth: evidence-first related-work analysis.

Subcommands
    matrix   citation-evidence table + deterministic grouping of cited works into routes
    audit    rule findings (filler opening, one-work-per-sentence chain, unsupported gap,
             contribution without anchor, no comparison between groups)
    report   matrix + audit in one JSON, plus a draft outline

The order matters: a related-work paragraph is only reviewable once each citation is bound to the
sentence that uses it and to the work's identity. Grouping then comes from the cited titles, not
from the writer's impression, and a research gap is only accepted when cited literature precedes it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict

SCHEMA = "related-work-synth/result/v1"
VERSION = "1.0.0"

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[\u4e00-\u9fff])")
NUM_CITE = re.compile(r"\[\s*(\d+(?:\s*[-,–]\s*\d+)*)\s*\]")
KEY_CITE = re.compile(r"\\(?:cite|citep|citet|parencite|textcite)\*?\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}")
CROSSREF = re.compile(r"\b(?:Fig(?:ure)?\.?|Table|Section|Sec\.?|Eq(?:uation)?|Algorithm)\s*~?\s*\d+"
                      r"|\\ref\{[^}]+\}|\\autoref\{[^}]+\}", re.I)

FILLER = re.compile(r"(?:in recent years|has attracted (?:much|significant|increasing|considerable) "
                    r"attention|has received (?:much|significant|considerable) attention|"
                    r"has been widely studied|is a hot topic|近年来[^。]{0,10}(?:广泛|大量)关注|"
                    r"受到(?:广泛|极大)关注)", re.I)
GAP = re.compile(r"(?:\bno (?:prior|existing|previous) work\b|\bremains? (?:un|open|challenging|"
                 r"unclear)\b|\bhowever,? (?:few|little|none)\b|\blimited to\b|\bsuffer(?:s|ed)? from\b|"
                 r"\black(?:s|ing)?\b|\bgap\b|\bunaddressed\b|尚未|仍是空白|缺乏)", re.I)
CONTRAST = re.compile(r"\b(?:whereas|unlike|in contrast|by contrast|conversely|however|"
                      r"on the other hand|differ(?:s|ent)? from|相比|而|不同于)\b", re.I)
CONTRIB = re.compile(r"\bwe (?:contribute|propose|introduce|present|develop|show that)\b|"
                     r"本文(?:提出|贡献|引入)", re.I)
STOP = set("""a an the of for and or with without using based via towards toward from into on in to
our their this that these those approach approaches method methods model models paper study
learning deep neural network networks data results result show shows shown new novel""".split())


def read(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def sentences(text):
    out = []
    for i, chunk in enumerate(re.split(r"\n\s*\n", text)):
        chunk = chunk.strip()
        if not chunk:
            continue
        for s in SENT_SPLIT.split(chunk):
            s = s.strip()
            if s:
                out.append(s)
    return out


def load_titles(bib_path):
    """key -> (title, year, venue), plus the entry order (which numeric styles imply)."""
    titles, order = {}, []
    if not bib_path or not os.path.isfile(bib_path):
        return titles, order
    text = read(bib_path)
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\}", text, re.S):
        key, body = m.group(2), m.group(3)
        def field(name):
            fm = re.search(name + r"\s*=\s*[{\"](.*?)[}\"]\s*,?\s*(?=\n|\Z)", body, re.S)
            return re.sub(r"\s+", " ", fm.group(1)).strip() if fm else ""
        titles[key] = {"title": field("title"), "year": field("year"),
                       "venue": field("journal") or field("booktitle")}
        order.append(key)
    return titles, order


def citations_in(sentence, order_map):
    """Numbers or keys cited in this sentence, mapped to a canonical work id."""
    ids = []
    for m in NUM_CITE.finditer(sentence):
        for n in expand(m.group(1)):
            ids.append(order_map.get(str(n), f"#{n}"))
    for m in KEY_CITE.finditer(sentence):
        ids.extend(k.strip() for k in m.group(1).split(",") if k.strip())
    return ids


def expand(spec):
    out = []
    for part in re.split(r"\s*,\s*", spec):
        m = re.match(r"(\d+)\s*[-–]\s*(\d+)$", part.strip())
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            out.extend(range(min(a, b), max(a, b) + 1))
        elif part.strip().isdigit():
            out.append(int(part.strip()))
    return out


def number_order(paragraphs, bib_order=()):
    """Map numeric citations to work ids.

    A numeric manuscript carries no keys, so the only honest mapping is the reference-list order:
    if the bibliography has exactly as many entries as the highest cited number, entry n is
    reference n. Otherwise the numbers stay opaque ids ('ref-N') and title-based grouping is skipped.
    """
    seen = []
    for p in paragraphs:
        for n in [x for m in NUM_CITE.finditer(p) for x in expand(m.group(1))]:
            if n not in seen:
                seen.append(n)
    if bib_order and seen and max(seen) <= len(bib_order):
        return {str(n): bib_order[n - 1] for n in seen}
    return {str(n): f"ref-{n}" for n in seen}


def keywords(title):
    return {w for w in re.findall(r"[a-z][a-z-]{3,}", (title or "").lower()) if w not in STOP}


def group_works(works):
    """Deterministic route grouping: route words are title words shared by >= 2 works."""
    kw = {w: keywords(works[w].get("title", "")) for w in works}
    counts = Counter(w for ks in kw.values() for w in ks)
    route_words = {w: c for w, c in counts.items() if c >= 2}
    groups = defaultdict(list)
    for work, ks in kw.items():
        shared = sorted((w for w in ks if w in route_words), key=lambda w: (-route_words[w], w))
        groups[shared[0] if shared else "__ungrouped__"].append(work)
    return {
        "route_words": route_words,
        "groups": [{"route": g, "members": sorted(m), "shared_words": sorted(
            set.intersection(*[kw[m] for m in sorted(m)]) & set(route_words)) if len(m) > 1 else [],
            "titles": [works[m].get("title", "") for m in sorted(m)]}
            for g, m in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))],
    }


def build_matrix(paragraphs, titles, order_map):
    works = {}
    rows = []
    for idx, sent in enumerate(paragraphs):
        cites = citations_in(sent, order_map)
        for c in cites:
            works.setdefault(c, {"id": c, "title": (titles.get(c) or {}).get("title", ""),
                                 "year": (titles.get(c) or {}).get("year", ""),
                                 "venue": (titles.get(c) or {}).get("venue", "")})
        rows.append({"index": idx, "text": sent, "citations": cites,
                     "has_contrast": bool(CONTRAST.search(sent)),
                     "has_gap": bool(GAP.search(sent)),
                     "has_filler": bool(FILLER.search(sent)),
                     "has_contrib": bool(CONTRIB.search(sent)),
                     "has_crossref": bool(CROSSREF.search(sent))})
    return rows, works


# ------------------------------------------------------------------ rules

def finding(code, sev, idx, message, evidence, action):
    return {"code": code, "severity": sev, "sentence_index": idx, "message": message,
            "evidence": evidence[:200], "action": action}


def audit(rows, grouping):
    out = []

    # RW01 filler opening with no citation
    for r in rows:
        if r["has_filler"] and not r["citations"]:
            out.append(finding("RW01", "error", r["index"],
                               "generic 'much attention' framing with no citation",
                               r["text"],
                               "replace with the specific unresolved question and the works that "
                               "established it"))

    # RW02 one-work-per-sentence chain
    single = [r for r in rows if len(r["citations"]) == 1 and not r["has_contrast"]]
    multi = [r for r in rows if len(r["citations"]) >= 2 or r["has_contrast"]]
    if len(single) >= 4 and len(single) > 2 * max(1, len(multi)):
        out.append(finding("RW02", "warning", single[0]["index"],
                           f"{len(single)} sentences cite exactly one work and carry no contrast "
                           f"marker; only {len(multi)} compare works",
                           " / ".join(r["text"][:60] for r in single[:3]),
                           "group works by route and state what differs between them, instead of "
                           "one summary sentence per paper"))

    # RW03 gap sentence with no cited literature before it
    for r in rows:
        if not r["has_gap"]:
            continue
        prior = [p for p in rows if r["index"] - 2 <= p["index"] < r["index"]]
        if not any(p["citations"] for p in prior) and not r["citations"]:
            out.append(finding("RW03", "error", r["index"],
                               "research gap asserted without any cited work in the two sentences "
                               "before it",
                               r["text"],
                               "derive the gap from what the cited works could not do, and cite them"))

    # RW04 contribution/claim without an anchor
    for r in rows:
        if r["has_contrib"] and not r["has_crossref"] and not r["citations"]:
            out.append(finding("RW04", "warning", r["index"],
                               "contribution statement with no figure/table/section anchor and no "
                               "citation",
                               r["text"],
                               "point at the figure, table or section that proves the claim"))

    # RW05 groups present but no comparison between them
    real_groups = [g for g in grouping["groups"] if g["route"] != "__ungrouped__" and len(g["members"]) >= 2]
    if len(real_groups) >= 2 and len(multi) < len(real_groups):
        out.append(finding("RW05", "warning", 0,
                           f"{len(real_groups)} multi-work routes exist but only {len(multi)} "
                           f"sentences compare works",
                           "routes: " + "; ".join(f"{g['route']}({len(g['members'])})" for g in real_groups),
                           "add one comparison sentence per route transition"))

    # RW06 related-work section with no citation at all
    if rows and not any(r["citations"] for r in rows):
        out.append(finding("RW06", "error", 0,
                           "no citation in the whole related-work section",
                           rows[0]["text"],
                           "a related-work section without citations is an introduction, not a review"))

    errors = sum(1 for f in out if f["severity"] == "error")
    warnings = sum(1 for f in out if f["severity"] == "warning")
    return {"findings": out,
            "summary": {"errors": errors, "warnings": warnings,
                        "sentences": len(rows),
                        "cited_sentences": sum(1 for r in rows if r["citations"]),
                        "single_work_sentences": len(single),
                        "comparison_sentences": len(multi),
                        "by_code": {c: sum(1 for f in out if f["code"] == c)
                                    for c in sorted({f["code"] for f in out})}}}


def outline(rows, grouping):
    """A draft skeleton the writer fills: one block per route, with the evidence per work."""
    lines = ["# Related work outline (generated from citation evidence)", ""]
    by_work = defaultdict(list)
    for r in rows:
        for c in r["citations"]:
            by_work[c].append(r["index"])
    for g in grouping["groups"]:
        lines.append(f"## Route: {g['route']}  ({len(g['members'])} works)")
        for m in g["members"]:
            meta = ""
            lines.append(f"- {m} — cited in sentence(s) {by_work.get(m, [])}")
        if g["shared_words"]:
            lines.append(f"  shared title terms: {', '.join(g['shared_words'])}")
        lines.append("  -> write: what this route does, its stated limitation, and how it differs "
                     "from the next route")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["matrix", "audit", "report"])
    ap.add_argument("--section", required=True)
    ap.add_argument("--bib", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    text = read(a.section)
    paras = sentences(text)
    titles, bib_order = load_titles(a.bib)
    order_map = number_order(paras, bib_order)
    rows, works = build_matrix(paras, titles, order_map)
    grouping = group_works(works)
    audit_rep = audit(rows, grouping)

    payload = {
        "schema": SCHEMA, "skill": {"name": "related-work-synth", "version": VERSION},
        "case_id": os.path.splitext(os.path.basename(a.section))[0],
        "section": os.path.basename(a.section), "bib": os.path.basename(a.bib) if a.bib else None,
        "matrix": rows, "works": works, "grouping": grouping, "audit": audit_rep,
        "outline": outline(rows, grouping),
        "status": "success" if audit_rep["summary"]["errors"] == 0 else "partial",
        "uncertainties": [
            {"kind": "faithfulness_of_paraphrase",
             "detail": "whether each verb used about a cited work matches that work's own claims "
                       "needs the cited paper's text; this tool binds citations to sentences and "
                       "groups them by title evidence, it does not judge paraphrase fidelity"},
        ],
    }
    if a.cmd == "report" and a.out.endswith(".md"):
        open(a.out, "w", encoding="utf-8").write(
            payload["outline"] + "\n\n## Findings\n\n" +
            "\n".join(f'- [{f["code"]}] sentence {f["sentence_index"]}: {f["message"]}'
                      for f in audit_rep["findings"]) + "\n")
        print(json.dumps({"outline": a.out, "findings": len(audit_rep["findings"])},
                         ensure_ascii=False))
        return 0
    json.dump(payload, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if a.cmd == "matrix":
        print(json.dumps({"works": len(works), "groups": len(grouping["groups"]),
                          "routes": [g["route"] for g in grouping["groups"]]}, ensure_ascii=False))
    elif a.cmd == "audit":
        print(json.dumps(audit_rep["summary"], ensure_ascii=False))
    else:
        print(json.dumps({"status": payload["status"], **audit_rep["summary"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
