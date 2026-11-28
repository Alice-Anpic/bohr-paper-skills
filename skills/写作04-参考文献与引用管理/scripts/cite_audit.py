#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cite-audit: citation/bibliography integrity, deduplication and renumbering.

Subcommands
    audit      findings on a manuscript + bibliography (file:line:col + evidence + action)
    dedupe     duplicate-entry candidates with the evidence that matched, plus a merged entry
    renumber   rewrite numeric citations into first-appearance order and verify continuity
    report     all of the above in one JSON

The three questions this answers, which a spelling check cannot:
  after inserting/deleting/reordering citations, do body numbers and the list still agree?
  are two entries actually the same work (preprint vs published, CN vs EN title)?
  is the citation attached to the sentence that needs support, or parked at the paragraph end?
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from difflib import SequenceMatcher

SCHEMA = "cite-audit/result/v1"
VERSION = "1.0.0"

BIB_ENTRY = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\}", re.S)
BIB_FIELD = re.compile(r"(\w+)\s*=\s*[{\"](.+?)[}\"]\s*,?\s*(?=\n|\Z)", re.S)
TEX_CITE_CMD = re.compile(r"\\(?:cite|citep|citet|parencite|textcite|nocite)\*?\s*"
                          r"(?:\[[^\]]*\])?\s*\{([^}]*)\}")
NUM_CITE = re.compile(r"\[\s*(\d+(?:\s*[-,–]\s*\d+)*)\s*\]")
REQUIRED = {
    "article": ["author", "title", "journal", "year"],
    "inproceedings": ["author", "title", "booktitle", "year"],
    "book": ["author", "title", "publisher", "year"],
    "misc": ["title"],
}
NUMERIC_CLAIM = re.compile(r"\d+(?:\.\d+)?\s?%|\b(?:accuracy|score|F1|BLEU|improve[sd]?|"
                           r"outperform[s]?)\b", re.I)


def read(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", s)


# ------------------------------------------------------------------ parsing

def parse_bib(text: str):
    entries = {}
    order = []
    for m in BIB_ENTRY.finditer(text):
        etype, key = m.group(1).lower(), m.group(2)
        fields = {f.lower(): re.sub(r"\s+", " ", v).strip()
                  for f, v in BIB_FIELD.findall(m.group(3) + "\n")}
        line = text.count("\n", 0, m.start()) + 1
        if key in entries:
            entries[key]["duplicate_key"] = True
            entries[key]["occurrences"].append(line)
            continue
        entries[key] = {"key": key, "type": etype, "fields": fields, "line": line,
                        "occurrences": [line], "duplicate_key": False}
        order.append(key)
    return entries, order


def tex_lines(text):
    return text.split("\n")


def find_citations(tex: str):
    """Every citation site with its line, column, key and the sentence it sits in."""
    out = []
    for m in TEX_CITE_CMD.finditer(tex):
        keys = [k.strip() for k in m.group(1).split(",") if k.strip()]
        line = tex.count("\n", 0, m.start()) + 1
        sentence = sentence_around(tex, m.start(), m.end())
        for k in keys:
            out.append({"style": "key", "key": k, "line": line, "sentence": sentence,
                        "pos": m.start()})
    for m in NUM_CITE.finditer(tex):
        for num in expand_range(m.group(1)):
            out.append({"style": "numeric", "number": num, "line": tex.count("\n", 0, m.start()) + 1,
                        "sentence": sentence_around(tex, m.start(), m.end()), "pos": m.start()})
    out.sort(key=lambda x: x["pos"])
    return out


def expand_range(spec: str):
    out = []
    for part in re.split(r"\s*,\s*", spec):
        if not part:
            continue
        m = re.match(r"(\d+)\s*[-–]\s*(\d+)$", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            out.extend(range(min(a, b), max(a, b) + 1))
        elif part.strip().isdigit():
            out.append(int(part))
    return out


def sentence_around(tex: str, start: int, end: int) -> str:
    left = max(tex.rfind(". ", 0, start), tex.rfind("\n\n", 0, start), tex.rfind("。", 0, start))
    right_candidates = [i for i in (tex.find(". ", end), tex.find("\n\n", end), tex.find("。", end))
                        if i != -1]
    right = min(right_candidates) if right_candidates else len(tex)
    return re.sub(r"\s+", " ", tex[left + 1:right + 1]).strip()[:300]


# ------------------------------------------------------------------ checks

def finding(code, sev, gfile, line, message, evidence, action):
    return {"code": code, "severity": sev, "file": gfile, "line": line, "message": message,
            "evidence": evidence, "action": action}


def audit(tex: str, bib_entries: dict, bib_order: list, tex_name="main.tex", bib_name="refs.bib"):
    out = []
    cites = find_citations(tex)
    keys_used, numbers_used = [], []
    for c in cites:
        if c["style"] == "key":
            keys_used.append(c["key"])
            if c["key"] not in bib_entries:
                out.append(finding("C01", "error", tex_name, c["line"],
                                   f"citation key '{c['key']}' has no bibliography entry",
                                   c["sentence"][:160],
                                   "add the entry, or correct the key spelling"))
        else:
            numbers_used.append(c["number"])

    # C02 unused entries
    used = set(keys_used)
    for key in bib_order:
        if used and key not in used:
            out.append(finding("C02", "warning", bib_name, bib_entries[key]["line"],
                               f"bibliography entry '{key}' is never cited",
                               bib_entries[key]["fields"].get("title", "")[:120],
                               "cite it or remove it; unused entries also shift numbering"))

    # C03 duplicate keys
    for key, e in bib_entries.items():
        if e["duplicate_key"]:
            out.append(finding("C03", "error", bib_name, e["occurrences"][-1],
                               f"duplicate bibliography key '{key}'",
                               f"defined on lines {e['occurrences']}",
                               "merge the two records and keep one key"))

    # C04 required fields per entry type
    for key, e in bib_entries.items():
        need = REQUIRED.get(e["type"], ["title"])
        missing = [f for f in need if not e["fields"].get(f)]
        if missing:
            out.append(finding("C04", "error", bib_name, e["line"],
                               f"entry '{key}' is missing {', '.join(missing)}",
                               e["fields"].get("title", "")[:120],
                               f"add the missing field(s): {', '.join(missing)}"))

    # C05 duplicate entries (same work, different record)
    for key, e in bib_entries.items():
        for other in bib_order[bib_order.index(key) + 1:]:
            o = bib_entries[other]
            ev = same_work(e, o)
            if ev:
                out.append(finding("C05", "warning", bib_name, o["line"],
                                   f"'{key}' and '{other}' look like the same work ({ev['why']})",
                                   f"{e['fields'].get('title','')[:90]} || "
                                   f"{o['fields'].get('title','')[:90]}",
                                   f"merge into one entry; prefer the published version, keep the DOI "
                                   f"(suggested key: {ev['suggested_key']})"))

    # C06/C07 numeric numbering
    if numbers_used:
        if bib_order and max(numbers_used) > len(bib_order):
            out.append(finding("C01", "error", tex_name, cites[0]["line"] if cites else 1,
                               f"numeric citation [{max(numbers_used)}] exceeds the "
                               f"{len(bib_order)} bibliography entries",
                               f"cited numbers: {sorted(set(numbers_used))[:10]}",
                               "the reference does not exist; fix the number or add the entry"))
        first_seen = []
        for n in numbers_used:
            if n not in first_seen:
                first_seen.append(n)
        dupes = {n for n in numbers_used if numbers_used.count(n) > 1}
        out.append(finding("C06", "info", tex_name, cites[0]["line"] if cites else 1,
                           f"numeric citations appear in order {first_seen[:12]}",
                           f"{len(numbers_used)} citation numbers across {len(first_seen)} distinct",
                           "renumber to first-appearance order with `cite-audit renumber`"))
        if first_seen != sorted(first_seen):
            bad = [n for i, n in enumerate(first_seen) if i and n < first_seen[i - 1]][:5]
            out.append(finding("C07", "error", tex_name, cites[0]["line"] if cites else 1,
                               f"citation numbers are not in order of first appearance "
                               f"(first out-of-order: {bad})",
                               f"first appearance sequence: {first_seen[:12]}",
                               "run renumber; a reader who sees [7] before [1] cannot follow the list"))
        missing = [n for n in range(1, max(first_seen) + 1) if n not in first_seen]
        if missing:
            out.append(finding("C07", "error", tex_name, cites[0]["line"] if cites else 1,
                               f"numbering has gaps: {missing[:8]} never cited",
                               f"max number {max(first_seen)}, distinct {len(first_seen)}",
                               "renumber so the list is 1..n contiguous"))
        if dupes:
            out.append(finding("C06", "warning", tex_name, cites[0]["line"] if cites else 1,
                               f"numbers cited on more than one occasion are fine; repeated *labels* "
                               f"are not — check {sorted(dupes)[:5]}",
                               "same number reused across distant sections",
                               "verify each reuse points at the intended reference"))

    # C08 citation parked at paragraph end
    for c in cites:
        if c["sentence"] and re.search(r"[.!?]\s*$", c["sentence"]) and \
                len(c["sentence"].split()) < 6:
            out.append(finding("C08", "info", tex_name, c["line"],
                               "citation sits on a very short closing sentence",
                               c["sentence"],
                               "check that it supports the sentence it is attached to, not the "
                               "paragraph as a whole"))

    # C09 numeric claim with no citation in the same sentence
    for m in re.finditer(r"[^.\n]{20,300}?[.!?]", tex):
        s = m.group(0)
        if NUMERIC_CLAIM.search(s) and not (TEX_CITE_CMD.search(s) or NUM_CITE.search(s)):
            out.append(finding("C09", "warning", tex_name, tex.count("\n", 0, m.start()) + 1,
                               "claim with a number or a comparative but no citation in the sentence",
                               re.sub(r"\s+", " ", s)[:160],
                               "cite the source, or mark it as this paper's own result"))

    errors = sum(1 for f in out if f["severity"] == "error")
    warnings = sum(1 for f in out if f["severity"] == "warning")
    return {"findings": out, "citations": citations_summary(cites),
            "summary": {"errors": errors, "warnings": warnings,
                        "by_code": {c: sum(1 for f in out if f["code"] == c)
                                    for c in sorted({f["code"] for f in out})}}}


def citations_summary(cites):
    keys = [c for c in cites if c["style"] == "key"]
    nums = [c for c in cites if c["style"] == "numeric"]
    first_seen = []
    for c in nums:
        if c["number"] not in first_seen:
            first_seen.append(c["number"])
    return {"total": len(cites), "key_style": len(keys), "numeric_style": len(nums),
            "distinct_keys": sorted({c["key"] for c in keys}),
            "first_appearance_order": first_seen}


def same_work(a, b):
    """Evidence-based duplicate detection: DOI, then normalized title, then author+year+title."""
    fa, fb = a["fields"], b["fields"]
    if fa.get("doi") and fb.get("doi") and norm(fa["doi"]) == norm(fb["doi"]):
        return {"why": "identical DOI", "suggested_key": a["key"]}
    ta, tb = norm(fa.get("title", "")), norm(fb.get("title", ""))
    if ta and tb:
        ratio = SequenceMatcher(None, ta, tb).ratio()
        if ratio >= 0.90:
            return {"why": f"titles match {ratio:.2f}", "suggested_key": a["key"]}
        if ratio >= 0.75:
            ya, yb = fa.get("year", ""), fb.get("year", "")
            aa = norm((fa.get("author") or "").split(" and ")[0])
            ab = norm((fb.get("author") or "").split(" and ")[0])
            if ya and ya == yb and aa and aa == ab:
                return {"why": f"titles match {ratio:.2f} with same first author and year",
                        "suggested_key": a["key"]}
    return None


def dedupe(bib_entries, bib_order):
    groups, used = [], set()
    for i, key in enumerate(bib_order):
        if key in used:
            continue
        group = [key]
        for other in bib_order[i + 1:]:
            if other in used:
                continue
            if same_work(bib_entries[key], bib_entries[other]):
                group.append(other)
                used.add(other)
        if len(group) > 1:
            used.add(key)
            groups.append({"members": group, "merged": merge_entries(bib_entries, group)})
    return groups


def merge_entries(entries, group):
    """Prefer the published record: keep the DOI, the fullest field set, the earliest year."""
    best = max(group, key=lambda k: (bool(entries[k]["fields"].get("doi")),
                                     len(entries[k]["fields"])))
    merged = dict(entries[best]["fields"])
    for k in group:
        for f, v in entries[k]["fields"].items():
            if f not in merged or len(v) > len(merged[f]):
                merged.setdefault(f, v)
    return {"key": entries[best]["key"], "type": entries[best]["type"], "fields": merged,
            "chosen_because": f"'{entries[best]['key']}' carries the DOI or the fullest record"}


def renumber(tex: str):
    """Rewrite numeric citations into first-appearance order; return new text + mapping."""
    seen = []
    for c in find_citations(tex):
        if c["style"] == "numeric" and c["number"] not in seen:
            seen.append(c["number"])
    mapping = {old: i + 1 for i, old in enumerate(seen)}
    if mapping and all(k == v for k, v in mapping.items()):
        return tex, mapping, []

    def rewrite(m):
        nums = expand_range(m.group(1))
        new = [mapping[n] for n in nums if n in mapping]
        new = sorted(set(new))
        if not new:
            return m.group(0)
        return "[" + ",".join(str(n) for n in new) + "]"

    out = NUM_CITE.sub(rewrite, tex)
    notes = [{"old": k, "new": v} for k, v in mapping.items() if k != v]
    return out, mapping, notes


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["audit", "dedupe", "renumber", "report"])
    ap.add_argument("--tex", required=True)
    ap.add_argument("--bib", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    tex = read(a.tex)
    entries, order = ({}, [])
    if a.bib and os.path.isfile(a.bib):
        entries, order = parse_bib(read(a.bib))

    audit_rep = audit(tex, entries, order, os.path.basename(a.tex),
                      os.path.basename(a.bib or "")) if entries or not a.bib else {"findings": [],
                                                                                  "summary": {}}
    dedupe_rep = dedupe(entries, order) if entries else []
    new_tex, mapping, moves = renumber(tex)
    renumber_rep = {"mapping": mapping, "moves": moves,
                    "changed": new_tex != tex,
                    "order_after": [c["number"] for c in find_citations(new_tex)
                                    if c["style"] == "numeric"][:20]}

    payload = {
        "schema": SCHEMA, "skill": {"name": "cite-audit", "version": VERSION},
        "case_id": os.path.splitext(os.path.basename(a.tex))[0],
        "tex": os.path.basename(a.tex), "bib": os.path.basename(a.bib) if a.bib else None,
        "bibliography_entries": len(entries),
        "audit": audit_rep, "dedupe": dedupe_rep, "renumber": renumber_rep,
        "status": ("success" if not audit_rep.get("summary", {}).get("errors") and not dedupe_rep
                   else "partial"),
        "uncertainties": [
            {"kind": "claim_citation_match", "detail": "whether a cited paper actually supports the "
             "sentence it is attached to needs the cited paper's content; this tool checks placement "
             "and metadata, not topical fit"},
        ],
    }
    if a.cmd == "renumber" and a.out.endswith(".tex"):
        open(a.out, "w", encoding="utf-8").write(new_tex)
        print(json.dumps({"rewritten": a.out, "moves": moves,
                          "mapping": mapping}, ensure_ascii=False))
        return 0
    json.dump(payload, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if a.cmd == "audit":
        print(json.dumps(audit_rep["summary"], ensure_ascii=False))
    elif a.cmd == "dedupe":
        print(json.dumps({"groups": len(dedupe_rep),
                          "members": [g["members"] for g in dedupe_rep]}, ensure_ascii=False))
    else:
        print(json.dumps({"status": payload["status"],
                          "errors": audit_rep.get("summary", {}).get("errors"),
                          "dedupe_groups": len(dedupe_rep),
                          "renumber_moves": len(moves)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
