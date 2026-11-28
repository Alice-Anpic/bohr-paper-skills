#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""translate-kit: paragraph-aligned, glossary-locked, verifiable paper translation.

Subcommands
    segments        PDF -> segments.jsonl (seg_id + page + bbox + section)
    glossary-init   segments -> glossary.csv skeleton (term,zh,locked,count,pages)
    glossary-audit  enforce the locked glossary across all translations
    check           verify numbers / units / citations / symbols / coverage / glossary
    selftest        inject known faults into a copy and report how many the checker catches
    assemble        write bilingual.md + result.json

The translation itself is the agent's job. This kit fixes the *structure* around it: stable ids,
column-correct segmentation, a glossary that is enforced rather than promised, and a verification
pass that points at the exact segment that lost a number or a citation.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdf_layout_read as core  # noqa: E402

SCHEMA = "translate-kit/result/v1"
VERSION = "1.0.0"

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[])")
TRANSLATABLE = {"paragraph", "caption", "table_text", "algorithm"}
GREEK = set("αβγδεζηθικλμνξοπρστυφχψωΓΔΘΛΞΠΣΦΨΩϵµ")
NUM_RE = re.compile(r"(?<![A-Za-z])[-−+]?\d+(?:[.,]\d+)?(?:\s?[%‰])?")
CITE_BRACKET_RE = re.compile(r"\[\s*\d+(?:\s*[-,–]\s*\d+)*\s*\]")
CITE_AUTHOR_RE = re.compile(r"\([A-Z][A-Za-z'’\-]+(?:\s+(?:et al\.|and\s+[A-Z][A-Za-z'’\-]+))?"
                            r",?\s*(?:19|20)\d{2}[a-z]?\)")
CITE_BARE_RE = re.compile(r"[A-Z][A-Za-z'’\-]+\s+et al\.,?\s*(?:19|20)\d{2}")
EQ_LABEL_RE = re.compile(r"\(\s*\d+[a-z]?\s*\)")
# multi-character units and unambiguous symbols only: bare 'g', 's', 'h', 'K', 'V' collide with
# ordinary tokens ('e.g.', 'F1', 'A=12'), which produced false positives on real papers
UNIT_RE = re.compile(r"\b(?:nm|µm|um|mm|cm|km|kg|mg|ms|ns|min|°C|eV|keV|MeV|GeV|"
                     r"THz|GHz|MHz|kHz|Hz|mA|mV|kV|Pa|kPa|MPa|mol|mM|µM|nM|"
                     r"mL|µL|Da|kDa|bp|kb|rpm|g/L|mg/L)\b|%|‰")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’\-]*")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


# ------------------------------------------------------------------ segments

def build_vocab(blocks) -> set:
    """Word spellings the document itself uses, including plural/compound variants.

    A spelling that only ever appears hyphen-broken would never enter the vocabulary, so each
    token also contributes its hyphen-stripped form and its singular form.
    """
    vocab = set()
    for b in blocks:
        for w in re.findall(r"[A-Za-z][A-Za-z'-]*", b.get("text", "")):
            lw = w.lower()
            vocab.add(lw)
            if lw.endswith("s") and len(lw) > 4:
                vocab.add(lw[:-1])
            if lw.endswith("es") and len(lw) > 5:
                vocab.add(lw[:-2])
    return vocab


def clean(text: str, vocab: set | None = None) -> str:
    """Join PDF line breaks into running text and resolve end-of-line hyphens.

    Three cases, in order:
      1. the token already contains a hyphen ('left-to-') -> a hard compound, keep it;
      2. the joined spelling occurs elsewhere in this document ('applying') -> soft hyphenation;
      3. otherwise ambiguous ('task-/specific' vs 'representa-/tion') -> keep the hyphen, which
         preserves both parts literally instead of inventing a word.
    """
    t = text.replace("\n", " ")

    def join(m):
        before = t[:m.start()]
        follows = m.group(1)
        tok = re.search(r"[A-Za-z][A-Za-z-]*$", before)
        if tok and "-" in tok.group(0):
            return "-" + follows
        joined = (tok.group(0) if tok else "") + follows
        if vocab is not None and joined.lower() in vocab:
            return follows
        if vocab is None:
            return follows
        return "-" + follows

    t = re.sub(r"-\s*([a-z][A-Za-z']*)", join, t)
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


TERMINAL = tuple(".!?:;)]。！？：；）")
NO_MERGE_START = ("•", "◦", "-", "*", "Figure", "Fig.", "Table", "Algorithm", "图", "表")
MIDSENTENCE_TAIL = re.compile(r"[a-z,;:(\-–—]$")


def merge_continuations(segs: list[dict]) -> tuple[list[dict], int]:
    """Rejoin paragraphs the PDF emitted as two blocks at a page or column break.

    A block that stops mid-sentence (its last character is a lower-case letter, a comma or a
    hyphen) and is followed by text that does not start a new unit is one paragraph split by
    the typesetter. Cross-page continuation is included on purpose: it is the case where a
    naive segmenter silently drops half a paragraph.
    """
    out, merged = [], 0
    for s in segs:
        if out:
            prev = out[-1]
            tail = prev["text"].rstrip()
            joins = (prev["type"] == s["type"] == "paragraph"
                     and prev["n_words"] >= 3
                     and bool(MIDSENTENCE_TAIL.search(tail))
                     and not s["text"].startswith(NO_MERGE_START))
            if joins:
                prev["text"] = tail + " " + s["text"].lstrip()
                prev["n_chars"] = len(prev["text"])
                prev["n_words"] = len(WORD_RE.findall(prev["text"]))
                prev["n_sent"] = max(1, len(SENT_SPLIT.split(prev["text"])))
                prev["bbox"] = [min(prev["bbox"][0], s["bbox"][0]), min(prev["bbox"][1], s["bbox"][1]),
                                max(prev["bbox"][2], s["bbox"][2]), max(prev["bbox"][3], s["bbox"][3])]
                if s["page"] != prev["page"]:
                    prev["pages"] = sorted(set(prev.get("pages", [prev["page"]]) + [s["page"]]))
                    prev["bbox_by_page"] = prev.get("bbox_by_page", {}) | {
                        str(s["page"]): s["bbox"]}
                    prev["spans_pages"] = True
                merged += 1
                continue
        out.append(s)
    return out, merged


def is_metadata(text: str) -> bool:
    """Front matter and footnotes: kept in the output verbatim, excluded from coverage.

    Translating an email list or a footnote URL adds nothing; counting it as an untranslated
    segment would understate coverage and hide a real gap behind noise.
    """
    if "@" in text and len(WORD_RE.findall(text)) < 200:
        return True
    if len(re.findall(r"https?://", text)) >= 1 and len(WORD_RE.findall(text)) < 60:
        return True
    return False


def is_prose(text: str, seg_type: str) -> bool:
    """Reject diagram labels and math soup that survived as blocks.

    A translated segment must carry enough natural language to be a sentence range: three or
    more words for paragraphs, and mostly letters rather than symbols.
    """
    n_words = len(WORD_RE.findall(text))
    letters = sum(ch.isalpha() for ch in text)
    share = letters / max(1, len(text))
    if seg_type == "caption":
        return n_words >= 4 or share >= 0.45
    return n_words >= 3 and share >= 0.45


def build_segments(result: dict) -> tuple[list[dict], dict]:
    segs, section, dropped = [], "", []
    vocab = build_vocab(result["blocks"])
    prev_type = None
    for b in result["blocks"]:
        if b["type"] in ("heading", "title"):
            section = b["text"].split("\n")[0].strip()
            prev_type = "heading"
            continue
        if b["type"] == "figure_text":
            continue
        if b["type"] not in TRANSLATABLE:
            continue
        text = clean(b["text"], vocab)
        if len(text) < 2:
            continue
        if not is_prose(text, b["type"]):
            dropped.append({"page": b["page"], "bbox": b["bbox"], "text": text[:80],
                            "reason": "not prose (diagram label or maths)"})
            prev_type = b["type"]
            continue
        # a block that starts mid-word is the tail of a paragraph whose head was absorbed
        # elsewhere; translating it would produce a sentence with no subject
        if re.match(r"^[a-z]{2,}\b", text) and len(WORD_RE.findall(text)) < 40:
            dropped.append({"page": b["page"], "bbox": b["bbox"], "text": text[:80],
                            "reason": "starts mid-word; head of the paragraph was not recovered"})
            prev_type = b["type"]
            continue
        segs.append({
            "seg_id": "",
            "page": b["page"],
            "bbox": b["bbox"],
            "section": section,
            "type": b["type"],
            "order": b["order"],
            "text": text,
            "n_chars": len(text),
            "n_words": len(WORD_RE.findall(text)),
            "n_sent": max(1, len(SENT_SPLIT.split(text))),
            "block_id": b["id"],
            "translate": not is_metadata(text),
        })
    segs, merged = merge_continuations(segs)
    for i, s in enumerate(segs):
        s["seg_id"] = f"s{i + 1:04d}"
    stats = {"merged_continuations": merged, "dropped_fragments": len(dropped),
             "dropped_detail": dropped[:20]}
    return segs, stats


def cmd_segments(args):
    os.makedirs(args.out, exist_ok=True)
    page_range = None
    if getattr(args, "pages", None):
        a, _, b = args.pages.partition("-")
        page_range = (int(a), int(b or a))
    result = core.analyse(args.pdf, args.out, page_range, False)
    segs, stats = build_segments(result)
    path = os.path.join(args.out, "segments.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        for s in segs:
            fh.write(json.dumps(s, ensure_ascii=False) + "\n")
    out = ["# Segments", ""]
    section = None
    for s in segs:
        if s["section"] != section:
            section = s["section"]
            out += ["", f"## {section or '(front matter)'}", ""]
        out += [f'**[{s["seg_id"]}]** p{s["page"]} · {s["type"]} · {s["n_words"]}w', "", s["text"], ""]
    open(os.path.join(args.out, "segments.md"), "w", encoding="utf-8").write("\n".join(out))
    print(json.dumps({"segments": len(segs), "words": sum(s["n_words"] for s in segs),
                      "pages": result["input"]["page_count"],
                      "layout": result["document"]["layout"], "status": result["status"],
                      "merged_continuations": stats["merged_continuations"],
                      "dropped_fragments": stats["dropped_fragments"],
                      "out": path}, ensure_ascii=False))


# ------------------------------------------------------------------ glossary

ACRO_RE = re.compile(r"\b[A-Z][A-Za-z]*[A-Z][A-Za-z]*\b|\b[A-Z]{2,6}s?\b")
PHRASE_RE = re.compile(r"\b[A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,2}\b")


def cmd_glossary_init(args):
    segs = [json.loads(l) for l in open(args.segments, encoding="utf-8") if l.strip()]
    counts, pages = Counter(), defaultdict(set)
    for s in segs:
        text = s["text"]
        for m in ACRO_RE.findall(text):
            counts[m] += 1
            pages[m].add(s["page"])
        for m in PHRASE_RE.findall(text):
            if " " in m or "-" in m:
                counts[m] += 1
                pages[m].add(s["page"])
        for ch in text:
            if ch in GREEK:
                counts[ch] += 1
                pages[ch].add(s["page"])
    rows = []
    for term, n in counts.most_common():
        if n < args.min_count:
            continue
        rows.append({"term": term, "zh": "", "locked": 0, "count": n,
                     "pages": ",".join(str(p) for p in sorted(pages[term])), "note": ""})
    with open(args.out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["term", "zh", "locked", "count", "pages", "note"])
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({"candidates": len(rows), "min_count": args.min_count, "out": args.out},
                     ensure_ascii=False))


def load_glossary(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["locked"] = str(r.get("locked", "")).strip() in ("1", "true", "True", "yes")
        r["count"] = int(r.get("count") or 0)
    return rows


def term_hits(text: str, term: str) -> int:
    """Whole-token match, case-sensitive for acronyms and math, case-insensitive otherwise."""
    if not term:
        return 0
    flags = 0 if (term.isupper() or term in GREEK) else re.I
    return len(re.findall(r"(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])", text, flags))


def audit_glossary(segs, glossary, translations):
    locked = [g for g in glossary if g["locked"] and g["zh"].strip()]
    violations, used = [], Counter()
    for s in segs:
        src = s["text"]
        tgt = translations.get(s["seg_id"], "")
        for g in locked:
            if term_hits(src, g["term"]) > 0:
                used[g["term"]] += 1
                if g["zh"].strip() not in tgt:
                    violations.append({
                        "seg_id": s["seg_id"], "page": s["page"], "term": g["term"],
                        "expected_zh": g["zh"].strip(),
                        "detail": "locked term occurs in the source but its locked rendering is "
                                  "missing from the translation",
                    })
    # a locked Chinese rendering must not be reused for a *different* source term
    zh_owner = {g["zh"].strip(): g["term"] for g in locked if g["zh"].strip()}
    collisions = []
    seen = defaultdict(set)
    for g in locked:
        zh = g["zh"].strip()
        if zh:
            seen[zh].add(g["term"])
    # two terms may legitimately share one rendering when they are morphological variants
    # (pre-training / pre-trained -> 预训练); only genuinely different terms are a collision
    def variant(a, b):
        a, b = a.lower().replace("-", ""), b.lower().replace("-", "")
        return a.startswith(b) or b.startswith(a)

    for zh, terms in seen.items():
        distinct = sorted(terms)
        if len(distinct) > 1 and not all(variant(distinct[0], t) for t in distinct[1:]):
            collisions.append({"zh": zh, "terms": distinct})
    return {
        "locked_terms": len(locked),
        "locked_terms_used": sum(1 for t in used if used[t] > 0),
        "per_term_uses": dict(used),
        "violations": violations,
        "collisions": collisions,
        "consistency_rate": (round(1 - len(violations) / max(1, sum(used.values())), 4)
                             if used else None),
    }


def cmd_glossary_audit(args):
    segs = [json.loads(l) for l in open(args.segments, encoding="utf-8") if l.strip()]
    tr = load_translations(args.translations)
    rep = audit_glossary(segs, load_glossary(args.glossary), tr)
    print(json.dumps(rep, ensure_ascii=False, indent=2))


# ------------------------------------------------------------------ checking

def load_translations(path):
    out = {}
    if not path or not os.path.isfile(path):
        return out
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        o = json.loads(line)
        sid = o.get("seg_id")
        if sid:
            out[sid] = o.get("zh") or ""
    return out


def num_multiset(text: str) -> Counter:
    return Counter(m.group(0).replace(" ", "") for m in NUM_RE.finditer(text))


def check_pair(seg, tgt):
    """Per-segment factual-preservation checks. Returns a list of issue dicts."""
    issues = []
    src = seg["text"]
    if not tgt.strip():
        return [{"kind": "missing_translation", "detail": "segment has no translation"}]

    src_nums, tgt_nums = num_multiset(src), num_multiset(tgt)
    lost = src_nums - tgt_nums
    if lost:
        issues.append({"kind": "number_lost", "detail": f"missing numbers {dict(lost)}"})
    extra = tgt_nums - src_nums
    if extra:
        issues.append({"kind": "number_invented", "detail": f"numbers not in source {dict(extra)}"})

    src_cites = Counter(m.group(0).replace(" ", "") for m in CITE_BRACKET_RE.finditer(src))
    tgt_cites = Counter(m.group(0).replace(" ", "") for m in CITE_BRACKET_RE.finditer(tgt))
    if src_cites - tgt_cites:
        issues.append({"kind": "citation_lost",
                       "detail": f"missing citation markers {dict(src_cites - tgt_cites)}"})
    for rex, label in ((CITE_AUTHOR_RE, "author_year_citation"), (CITE_BARE_RE, "bare_citation")):
        ns, nt = len(rex.findall(src)), len(rex.findall(tgt))
        if ns > nt:
            issues.append({"kind": label + "_lost", "detail": f"{ns} in source, {nt} in translation"})

    src_greek = Counter(ch for ch in src if ch in GREEK)
    tgt_greek = Counter(ch for ch in tgt if ch in GREEK)
    if src_greek - tgt_greek:
        issues.append({"kind": "symbol_lost",
                       "detail": f"missing symbols {''.join((src_greek - tgt_greek).keys())}"})

    src_units = Counter(m.group(0) for m in UNIT_RE.finditer(src))
    tgt_units = Counter(m.group(0) for m in UNIT_RE.finditer(tgt))
    if src_units - tgt_units:
        issues.append({"kind": "unit_lost", "detail": f"missing units {dict(src_units - tgt_units)}"})

    src_eq = len(EQ_LABEL_RE.findall(src))
    tgt_eq = len(EQ_LABEL_RE.findall(tgt))
    if src_eq and tgt_eq < src_eq:
        issues.append({"kind": "equation_ref_lost",
                       "detail": f"{src_eq} parenthesised equation numbers in source, {tgt_eq} kept"})

    if seg["n_words"] >= 8 and not CJK_RE.search(tgt) and args_lang_hint != "en":
        issues.append({"kind": "not_chinese",
                       "detail": "translation contains no Chinese characters"})
    if seg["n_words"] >= 12:
        ratio = len(tgt) / max(1, len(src))
        if ratio < 0.18 or ratio > 1.6:
            issues.append({"kind": "length_ratio_outlier",
                           "detail": f"target/source char ratio {ratio:.2f} looks wrong"})
    return issues


args_lang_hint = "zh"


def run_checks(segs, glossary, translations):
    todo = [s for s in segs if s.get("translate", True)]
    per_seg, all_issues = {}, []
    for s in todo:
        tgt = translations.get(s["seg_id"], "")
        issues = check_pair(s, tgt)
        if issues:
            per_seg[s["seg_id"]] = issues
            for i in issues:
                all_issues.append({"seg_id": s["seg_id"], "page": s["page"], **i})
    g = audit_glossary(todo, glossary, translations)

    covered = sum(1 for s in todo if translations.get(s["seg_id"], "").strip())
    nums_src = sum(sum(num_multiset(s["text"]).values()) for s in todo)
    cite_src = sum(len(CITE_BRACKET_RE.findall(s["text"])) for s in todo)
    return {
        "coverage": {"segments": len(todo), "translated": covered,
                     "excluded_metadata": len(segs) - len(todo),
                     "rate": round(covered / max(1, len(todo)), 4)},
        "numbers": {"in_source": nums_src,
                    "lost": sum(1 for i in all_issues if i["kind"] == "number_lost")},
        "citations": {"in_source": cite_src,
                      "lost": sum(1 for i in all_issues if i["kind"].startswith("citation")
                                  or i["kind"] == "author_year_citation_lost")},
        "glossary": {"locked": g["locked_terms"], "consistency_rate": g["consistency_rate"],
                     "violations": len(g["violations"]), "collisions": g["collisions"]},
        "segments_with_issues": len(per_seg),
        "issues": all_issues,
        "issue_kinds": dict(Counter(i["kind"] for i in all_issues)),
    }


def cmd_check(args):
    segs = [json.loads(l) for l in open(args.segments, encoding="utf-8") if l.strip()]
    tr = load_translations(args.translations)
    rep = run_checks(segs, load_glossary(args.glossary), tr)
    if args.out:
        json.dump(rep, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in rep.items() if k != "issues"}, ensure_ascii=False, indent=2))
    if rep["issues"]:
        print("\nfirst issues:")
        for i in rep["issues"][:8]:
            print(f'  {i["seg_id"]} p{i["page"]} {i["kind"]}: {i["detail"]}')
    return 0 if not rep["issues"] else 1


# ------------------------------------------------------------------ selftest

def cmd_selftest(args):
    """Measure the checker: inject a known fault, see whether it is caught."""
    segs = [json.loads(l) for l in open(args.segments, encoding="utf-8") if l.strip()]
    tr = load_translations(args.translations)
    trials = {"number_drop": 0, "number_drop_caught": 0,
              "term_swap": 0, "term_swap_caught": 0,
              "citation_drop": 0, "citation_drop_caught": 0}
    glossary = load_glossary(args.glossary)
    locked = [g for g in glossary if g["locked"] and g["zh"].strip()]

    for s in segs:
        if not s.get("translate", True):
            continue
        tgt = tr.get(s["seg_id"], "")
        if not tgt:
            continue
        # 1. drop one number
        m = NUM_RE.search(tgt)
        if m:
            trials["number_drop"] += 1
            broken = dict(tr)
            broken[s["seg_id"]] = tgt[:m.start()] + tgt[m.end():]
            issues = check_pair(s, broken[s["seg_id"]])
            if any(i["kind"] == "number_lost" for i in issues):
                trials["number_drop_caught"] += 1
        # 2. drop a citation marker (numeric bracket or author-year, whichever the text uses)
        m = CITE_BRACKET_RE.search(tgt) or CITE_AUTHOR_RE.search(tgt)
        if m:
            trials["citation_drop"] += 1
            broken = dict(tr)
            broken[s["seg_id"]] = tgt[:m.start()] + tgt[m.end():]
            issues = check_pair(s, broken[s["seg_id"]])
            if any(i["kind"].startswith("citation") or i["kind"] == "author_year_citation_lost"
                   for i in issues):
                trials["citation_drop_caught"] += 1
        # 3. replace the rendering of a locked term that really occurs in this source segment
        for g in locked:
            zh = g["zh"].strip()
            if zh and term_hits(s["text"], g["term"]) > 0 and zh in tgt:
                trials["term_swap"] += 1
                broken = dict(tr)
                broken[s["seg_id"]] = tgt.replace(zh, "〔译名替换〕")
                rep = audit_glossary([s], glossary, broken)
                if rep["violations"]:
                    trials["term_swap_caught"] += 1
                break

    def rate(a, b):
        return round(a / b, 4) if b else None

    out = {
        "trials": trials,
        "detection_rate": {
            "number_drop": rate(trials["number_drop_caught"], trials["number_drop"]),
            "citation_drop": rate(trials["citation_drop_caught"], trials["citation_drop"]),
            "term_swap": rate(trials["term_swap_caught"], trials["term_swap"]),
        },
        "note": "faults are injected into a copy in memory; the recorded translations are untouched",
    }
    if args.out:
        json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


# ------------------------------------------------------------------ assemble

def cmd_assemble(args):
    segs = [json.loads(l) for l in open(args.segments, encoding="utf-8") if l.strip()]
    tr = load_translations(args.translations)
    glossary = load_glossary(args.glossary)
    rep = run_checks(segs, glossary, tr)

    lines = ["# 双语对照 · Bilingual", "",
             f"segments: {len(segs)} · translated: {rep['coverage']['translated']}/"
             f"{rep['coverage']['segments']} · metadata: {rep['coverage']['excluded_metadata']} · "
             f"issues: {len(rep['issues'])}", ""]
    section = None
    for s in segs:
        if s["section"] != section:
            section = s["section"]
            lines += ["", f"## {section or '(front matter)'}", ""]
        zh = tr.get(s["seg_id"]) or (s["text"] if not s.get("translate", True)
                                     else "（未译 / untranslated）")
        lines += [f'**[{s["seg_id"]}]** p{s["page"]} · bbox {s["bbox"]}', "",
                  f'> {s["text"]}', "", zh, ""]
    open(args.out, "w", encoding="utf-8").write("\n".join(lines))

    result = {
        "schema": SCHEMA,
        "skill": {"name": "translate-kit", "version": VERSION},
        "case_id": args.case_id,
        "status": ("success" if rep["coverage"]["translated"] == rep["coverage"]["segments"]
                   and not rep["issues"] else
                   ("partial" if rep["coverage"]["translated"] else "failed")),
        "bilingual_path": os.path.basename(args.out),
        "segments": [{"seg_id": s["seg_id"], "page": s["page"], "bbox": s["bbox"],
                      "section": s["section"], "type": s["type"],
                      "translatable": s.get("translate", True),
                      "source": s["text"],
                      "zh": tr.get(s["seg_id"]) or (s["text"] if not s.get("translate", True) else "")}
                     for s in segs],
        "glossary": [{"term": g["term"], "zh": g["zh"], "locked": g["locked"],
                      "count": g["count"], "pages": g["pages"]} for g in glossary if g["zh"]],
        "checks": {k: v for k, v in rep.items() if k != "issues"},
        "issues": rep["issues"],
        "review_list": [{"seg_id": i["seg_id"], "page": i["page"], "kind": i["kind"],
                         "detail": i["detail"]} for i in rep["issues"]],
        "uncertainties": [
            {"kind": "machine_check_only",
             "detail": "the checks prove numbers, citations, symbols, units and locked terms were "
                       "preserved; they do not prove the prose reads well or that the terminology "
                       "choice is the best one for the field"},
        ],
    }
    json.dump(result, open(args.result, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({"bilingual": args.out, "result": args.result,
                      "status": result["status"],
                      "coverage": rep["coverage"]["rate"],
                      "issues": len(rep["issues"])}, ensure_ascii=False))


# ------------------------------------------------------------------ cli

def main(argv=None):
    ap = argparse.ArgumentParser(description="translate-kit")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("segments"); p.add_argument("--pdf", required=True)
    p.add_argument("--out", required=True); p.add_argument("--pages", default=None)
    p.set_defaults(func=cmd_segments)

    p = sub.add_parser("glossary-init"); p.add_argument("--segments", required=True)
    p.add_argument("--out", required=True); p.add_argument("--min-count", type=int, default=2)
    p.set_defaults(func=cmd_glossary_init)

    p = sub.add_parser("glossary-audit"); p.add_argument("--segments", required=True)
    p.add_argument("--glossary", required=True); p.add_argument("--translations", required=True)
    p.set_defaults(func=cmd_glossary_audit)

    p = sub.add_parser("check"); p.add_argument("--segments", required=True)
    p.add_argument("--glossary", default=None); p.add_argument("--translations", required=True)
    p.add_argument("--out", default=None); p.set_defaults(func=cmd_check)

    p = sub.add_parser("selftest"); p.add_argument("--segments", required=True)
    p.add_argument("--glossary", default=None); p.add_argument("--translations", required=True)
    p.add_argument("--out", default=None); p.set_defaults(func=cmd_selftest)

    p = sub.add_parser("assemble"); p.add_argument("--segments", required=True)
    p.add_argument("--glossary", default=None); p.add_argument("--translations", required=True)
    p.add_argument("--out", required=True); p.add_argument("--result", required=True)
    p.add_argument("--case-id", default="paper"); p.set_defaults(func=cmd_assemble)

    a = ap.parse_args(argv)
    r = a.func(a)
    return r if isinstance(r, int) else 0


if __name__ == "__main__":
    sys.exit(main())
