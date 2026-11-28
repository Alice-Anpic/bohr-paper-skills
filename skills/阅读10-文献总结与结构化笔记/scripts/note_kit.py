#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""note-kit: structured literature notes whose skeleton comes from the paper, not a template.

    python3 note_kit.py notes --pdf paper.pdf --out work/

Design decisions that make this checkable rather than decorative:

* the section tree is taken from the document's own headings, so the note skeleton cannot drift
  from the paper's argument order;
* every note carries the block it came from (page + bbox + block id + section path), and the run
  verifies by substring that the note text really is inside that block — an anchor that cannot be
  verified is reported, not trusted;
* the five note roles (question, data, method, finding, limitation/condition) form a per-section
  matrix, so "which role is missing where" is a number, not an impression.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdf_layout_read as core  # noqa: E402

SCHEMA = "note-kit/result/v1"
VERSION = "1.0.0"

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[\u4e00-\u9fff])")
ROLES = {
    "question": re.compile(r"\bwe (?:ask|investigate|study|address|examine|test)\b|\bwhether\b|"
                           r"\?|this paper (?:studies|asks|examines)|本文(?:研究|考察)", re.I),
    "data": re.compile(r"\b(?:dataset|corpus|benchmark|training set|test set)\b|"
                       r"\b\d+k?\s+(?:examples|samples|sentences|images|documents|pairs)\b|"
                       r"\b(?:GLUE|SQuAD|ImageNet|MNLI|CoNLL|WMT)\b|数据集", re.I),
    "method": re.compile(r"\bwe (?:propose|introduce|train|fine-?tune|use|apply|adopt|design)\b|"
                         r"\b(?:architecture|objective|algorithm|encoder|decoder)\b|"
                         r"本文提出|方法", re.I),
    "finding": re.compile(r"\b(?:improves?|achiev(?:e|es|ed)|outperform(?:s|ed)?|reduc(?:e|es|ed)|"
                          r"increas(?:e|es|ed)|reach(?:es|ed)?)\b[^.]{0,80}?"
                          r"\b\d+(?:\.\d+)?\s?%?|\b\d+(?:\.\d+)?%\b", re.I),
    "limitation": re.compile(r"\blimitation|\bremain(?:s)? (?:un|open)|\bfuture work\b|"
                             r"\bwe do not\b|\bcannot\b|\bnot (?:yet )?(?:addressed|solved)\b|"
                             r"局限|不足", re.I),
    "condition": re.compile(r"\bunder (?:the )?(?:assumption|condition)|\bwhen\b|\bassuming\b|"
                            r"\bprovided that\b|\bif\b", re.I),
}
TRANSLATABLE = {"paragraph", "caption", "table_text"}


def clean(text: str) -> str:
    """Join line breaks, resolving an end-of-line hyphen without inventing a word.

    A token that already contains a hyphen ('left-to-') is a compound and keeps it; otherwise the
    hyphen is dropped ('apply-/ing' -> 'applying'). The same function is used when verifying the
    anchor, so a note is compared against the block text under one normalisation, not two.
    """
    def join(m):
        tok = re.search(r"[A-Za-z][A-Za-z-]*$", m.string[:m.start()])
        if tok and "-" in tok.group(0):
            return "-" + m.group(1)
        return m.group(1)

    t = re.sub(r"-\n\s*([a-z][A-Za-z']*)", join, text)
    t = t.replace("\n", " ")
    return re.sub(r"[ \t]+", " ", t).strip()


def sentences(text: str):
    return [s.strip() for s in SENT_SPLIT.split(text) if s.strip()]


def build_notes(result: dict) -> tuple[list[dict], list[dict]]:
    """Skeleton from headings; notes from role-matched sentences with block anchors."""
    skeleton, notes = [], []
    section_path = []
    for b in result["blocks"]:
        if b["type"] in ("heading", "title"):
            title = b["text"].split("\n")[0].strip()
            level = (b.get("section_number") or "").count(".") + 1 if b.get("section_number") else 1
            section_path = section_path[: max(0, level - 1)] + [title]
            skeleton.append({"title": title, "level": level, "page": b["page"],
                             "path": " > ".join(section_path)})
            continue
        if b["type"] not in TRANSLATABLE:
            continue
        text = clean(b["text"])
        if len(text) < 20:
            continue
        for sent in sentences(text):
            if len(sent) < 20:
                continue
            hits = [r for r, pat in ROLES.items() if pat.search(sent)]
            if not hits:
                continue
            for role in hits:
                notes.append({
                    "note_id": "",
                    "role": role,
                    "section": section_path[-1] if section_path else "(front matter)",
                    "section_path": " > ".join(section_path) if section_path else "",
                    "page": b["page"],
                    "bbox": b["bbox"],
                    "block_id": b["id"],
                    "text": sent if len(sent) <= 400 else sent[:400] + "…",
                })
    # one note per (role, section, block) keeps the list readable without dropping a finding
    seen, dedup = set(), []
    for n in notes:
        key = (n["role"], n["section"], n["block_id"], n["text"][:60])
        if key in seen:
            continue
        seen.add(key)
        dedup.append(n)
    for i, n in enumerate(dedup):
        n["note_id"] = f"n{i + 1:03d}"
    return skeleton, dedup


def verify_notes(result: dict, notes: list[dict]) -> dict:
    blocks = {b["id"]: b for b in result["blocks"]}
    pages = {p["page"]: p for p in result["pages"]}
    good, bad = 0, []
    for n in notes:
        b = blocks.get(n["block_id"])
        if not b:
            bad.append({"note_id": n["note_id"], "why": "block_id not in result"})
            continue
        # the note text and the block text must be compared under the same normalisation
        hay = clean(b["text"])
        needle = re.sub(r"\s+", " ", n["text"].rstrip("…"))
        if needle and needle[:60] in hay:
            # the anchor must also be on the page it claims
            if n["page"] in pages and b["page"] == n["page"]:
                good += 1
            else:
                bad.append({"note_id": n["note_id"], "why": "page mismatch with block"})
        else:
            bad.append({"note_id": n["note_id"], "why": "note text not found in the anchored block"})
    return {"notes": len(notes), "verified": good,
            "fidelity": round(good / max(1, len(notes)), 4),
            "failures": bad[:20]}


def role_matrix(skeleton: list[dict], notes: list[dict]) -> dict:
    sections = [s["title"] for s in skeleton] or ["(document)"]
    matrix = {}
    for s in sections:
        matrix[s] = {r: 0 for r in ROLES}
    for n in notes:
        bucket = matrix.setdefault(n["section"], {r: 0 for r in ROLES})
        bucket[n["role"]] += 1
    present = {r for r in ROLES for s in matrix.values() if s[r] > 0}
    return {
        "per_section": matrix,
        "roles_present": sorted(present),
        "roles_missing": sorted(set(ROLES) - present),
        "sections_without_notes": [s for s, m in matrix.items() if sum(m.values()) == 0],
    }


def notes_md(skeleton: list[dict], notes: list[dict], matrix: dict) -> str:
    lines = ["# Structured notes", "",
             "Skeleton follows the paper's own headings; every note carries page + bbox + block id.",
             ""]
    by_section = {}
    for n in notes:
        by_section.setdefault(n["section"], []).append(n)
    for s in skeleton:
        lines.append(f'## {s["path"]}  (p{s["page"]})')
        items = by_section.get(s["title"], [])
        if not items:
            lines += ["_no role-matched note in this section_", ""]
            continue
        for role in ROLES:
            sub = [n for n in items if n["role"] == role]
            for n in sub:
                lines.append(f'- **{role}** `{n["note_id"]}` p{n["page"]} '
                             f'bbox {n["bbox"]} · {n["text"]}')
        lines.append("")
    lines += ["## Role coverage", "", "| section | " + " | ".join(ROLES) + " |",
              "|-" * (len(ROLES) + 1) + "|"]
    for sec, m in matrix["per_section"].items():
        lines.append(f'| {sec} | ' + " | ".join(str(m[r]) for r in ROLES) + " |")
    lines += ["", f'roles missing: {matrix["roles_missing"] or "none"}']
    return "\n".join(lines)


def analyse_pdf(pdf: str, out_dir: str) -> dict:
    result = core.analyse(pdf, out_dir, None, False)
    skeleton, notes = build_notes(result)
    ver = verify_notes(result, notes)
    matrix = role_matrix(skeleton, notes)
    return {"pdf": os.path.basename(pdf), "status": result["status"],
            "page_count": result["input"]["page_count"],
            "sections": skeleton, "notes": notes, "verify": ver, "matrix": matrix,
            "_markdown": notes_md(skeleton, notes, matrix)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["notes"])
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    rep = analyse_pdf(a.pdf, a.out)
    payload = {"schema": SCHEMA, "skill": {"name": "note-kit", "version": VERSION},
               "case_id": os.path.splitext(os.path.basename(a.pdf))[0],
               "status": "success" if rep["verify"]["fidelity"] >= 0.99 else "partial",
               **{k: v for k, v in rep.items() if not k.startswith("_")},
               "uncertainties": [
                   {"kind": "role_detection",
                    "detail": "roles are matched by sentence patterns; a finding phrased without a "
                              "comparative verb or a number is not captured, and the matrix shows "
                              "that as a gap rather than inventing a note"},
               ]}
    json.dump(payload, open(os.path.join(a.out, "result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    open(os.path.join(a.out, "notes.md"), "w", encoding="utf-8").write(rep["_markdown"] + "\n")
    print(json.dumps({"sections": len(rep["sections"]), "notes": len(rep["notes"]),
                      "roles_present": rep["matrix"]["roles_present"],
                      "roles_missing": rep["matrix"]["roles_missing"],
                      "anchor_fidelity": rep["verify"]["fidelity"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
