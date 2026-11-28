#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""polish-audit: rule-checked academic-language polishing with fact-drift detection.

Subcommands
    audit   rule findings on a draft (file:line:col + evidence + suggested action)
    diff    sentence-aligned comparison of draft vs polished: change type, rationale, FACT DRIFT
    report  audit + diff, one JSON

The point is not "make it sound better". It is: after polishing, prove that no number, citation,
negation, unit or hedge strength silently changed — which is exactly how a polish pass corrupts a
paper while reading more fluently.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys

SCHEMA = "polish-audit/result/v1"
VERSION = "1.0.0"

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[\u4e00-\u9fff])")
NUM = re.compile(r"(?<![A-Za-z])[-−+]?\d+(?:[.,]\d+)?(?:\s?[%‰])?")
CITE_BRACKET = re.compile(r"\[\s*\d+(?:\s*[-,–]\s*\d+)*\s*\]")
CITE_AUTHOR = re.compile(r"\([A-Z][A-Za-z'’-]+(?:\s+(?:et al\.|and\s+[A-Z][A-Za-z'’-]+))?,?\s*"
                         r"(?:19|20)\d{2}[a-z]?\)")
UNIT = re.compile(r"\b(?:nm|µm|um|mm|cm|km|kg|mg|ms|ns|min|°C|eV|keV|MeV|GeV|THz|GHz|MHz|kHz|"
                  r"Hz|mA|mV|kV|Pa|kPa|MPa|mol|mM|µM|nM|mL|µL|Da|kDa|bp|kb|rpm|g/L|mg/L)\b|%|‰")
NEGATION = re.compile(r"\b(?:not|no|never|none|neither|nor|without|cannot|can't|doesn't|don't|"
                      r"isn't|aren't|wasn't|weren't)\b|n't\b", re.I)
HEDGE = {
    "strong": r"\b(?:demonstrate[sd]?|prove[sdn]?|establish(?:es|ed)?|show[sdn]?|confirm(?:s|ed)?|"
              r"always|definitively|conclusively|must|undoubtedly|will)\b",
    "weak": r"\b(?:may|might|could|suggest(?:s|ed)?|indicate(?:s|d)?|appear(?:s|ed)?|"
            r"seem(?:s|ed)?|likely|possibly|potentially|presumably|tend(?:s|ed)? to|"
            r"is consistent with|we believe)\b",
}
FIGURE_REF = re.compile(r"\b(?:Fig(?:ure)?\.?|Table|Eq(?:uation)?|Section|Sec\.?|"
                        r"Algorithm)\s*~?\s*\d+[a-z]?", re.I)
ABBR_DEF = re.compile(r"\b([A-Z][A-Za-z-]{2,})\s*\(([A-Z]{2,8})\)")
ABBR_USE = re.compile(r"\b([A-Z]{2,8})\b")
STOP_ABBRS = {"THE", "AND", "FOR", "WITH", "THIS", "THAT", "FROM", "SUCH", "NOTE", "ALSO",
              "MOST", "INTO", "THAN", "THEN", "WHEN", "WERE", "BEEN", "HAVE", "HAS", "NOT"}


def sentences(text: str):
    """Yield (line_no, paragraph_index, sentence_index, sentence) with 1-based line numbers."""
    out = []
    for p_i, para in enumerate(re.split(r"\n\s*\n", text)):
        if not para.strip():
            continue
        offset = text[:text.find(para)].count("\n") + 1 if para in text else 1
        base_line = offset
        buf, s_i = [], 0
        for s in SENT_SPLIT.split(para.strip()):
            s = s.strip()
            if not s:
                continue
            out.append({"para": p_i, "sent": s_i, "line": base_line, "text": s})
            s_i += 1
    return out


def words(s: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'’-]*", s)


def finding(code, severity, line, message, evidence, action):
    return {"code": code, "severity": severity, "line": line, "message": message,
            "evidence": evidence, "action": action}


# ------------------------------------------------------------------ audit rules

def rule_sentence_length(items):
    out = []
    for it in items:
        n = len(words(it["text"]))
        if n > 40:
            out.append(finding("PL01", "warning", it["line"],
                               f"sentence is {n} words long",
                               it["text"][:120],
                               "split at the main contrast; 40 words is already long for "
                               "academic English"))
    return out


def rule_spacing(text, items):
    out = []
    for m in re.finditer(r"\S {2,}\S", text):
        out.append(finding("PL02", "error", text.count("\n", 0, m.start()) + 1,
                           "multiple spaces inside a line", m.group(0)[:40],
                           "collapse to one space"))
    for m in re.finditer(r"\s+[,;:.](?!\d)", text):
        out.append(finding("PL02", "error", text.count("\n", 0, m.start()) + 1,
                           "space before punctuation", repr(m.group(0))[:40],
                           "delete the space before the punctuation"))
    return out


def rule_repeated_word(items):
    out = []
    for it in items:
        m = re.search(r"\b(\w+)\s+\1\b", it["text"], re.I)
        if m:
            out.append(finding("PL03", "error", it["line"],
                               f"repeated word '{m.group(1)}'", m.group(0),
                               "delete one occurrence"))
    return out


def rule_term_consistency(text, items):
    """Same concept spelled two ways across the document is a terminology defect."""
    variants = {}
    for a, b in (("pre-training", "pretraining"), ("fine-tuning", "finetuning"),
                 ("data set", "dataset"), ("multi-task", "multitask"),
                 ("state-of-the-art", "state of the art"), ("real-time", "realtime"),
                 ("word-embedding", "word embedding"), ("down-stream", "downstream")):
        na, nb = len(re.findall(re.escape(a), text, re.I)), len(re.findall(re.escape(b), text, re.I))
        if na and nb:
            variants[(a, b)] = (na, nb)
    out = []
    for (a, b), (na, nb) in variants.items():
        out.append(finding("PL04", "warning", items[0]["line"] if items else 1,
                           f"inconsistent spelling: '{a}' ({na}x) vs '{b}' ({nb}x)",
                           f"{a} / {b}", f"pick one form ({a if na >= nb else b}) and use it everywhere"))
    return out


def rule_abbreviations(items):
    defined = set()
    out = []
    for it in items:
        for full, ab in ABBR_DEF.findall(it["text"]):
            defined.add(ab)
    for it in items:
        for ab in ABBR_USE.findall(it["text"]):
            if ab in STOP_ABBRS or ab in defined:
                continue
            out.append(finding("PL05", "warning", it["line"],
                               f"abbreviation '{ab}' used without a definition",
                               it["text"][:120],
                               f"define it once as 'Full Name ({ab})' before first use"))
    return out


def rule_hedge_mix(items):
    out = []
    for it in items:
        strong = re.findall(HEDGE["strong"], it["text"], re.I)
        weak = re.findall(HEDGE["weak"], it["text"], re.I)
        if strong and weak:
            out.append(finding("PL06", "warning", it["line"],
                               f"claim mixes strong ({strong[0]}) and weak ({weak[0]}) force",
                               it["text"][:120],
                               "decide the evidential strength this sentence claims and use one"))
    return out


def rule_bare_claim(items):
    out = []
    for it in items:
        if re.search(r"\d", it["text"]) and not (CITE_BRACKET.search(it["text"]) or
                                                 CITE_AUTHOR.search(it["text"])):
            if re.search(r"%|\b(?:accuracy|score|improvement|increase|decrease|result)\b",
                         it["text"], re.I):
                out.append(finding("PL07", "warning", it["line"],
                                   "numeric claim without a citation or a self-reference",
                                   it["text"][:120],
                                   "cite the source, or point at your own table/figure"))
    return out


def rule_dangling_this(items):
    out = []
    for it in items:
        if re.match(r"^This\s+(?:is|are|was|were|shows?|suggests?|means?|implies?|explains?)\b",
                    it["text"]):
            out.append(finding("PL08", "warning", it["line"],
                               "'This' at sentence start with no noun",
                               it["text"][:120],
                               "name the referent: 'This result', 'This discrepancy'"))
    return out


def run_audit(text):
    items = sentences(text)
    findings = []
    findings += rule_spacing(text, items)
    findings += rule_repeated_word(items)
    findings += rule_sentence_length(items)
    findings += rule_term_consistency(text, items)
    findings += rule_abbreviations(items)
    findings += rule_hedge_mix(items)
    findings += rule_bare_claim(items)
    findings += rule_dangling_this(items)
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    return {
        "sentences": len(items),
        "findings": findings,
        "summary": {"errors": errors, "warnings": warnings,
                    "by_code": {c: sum(1 for f in findings if f["code"] == c)
                                for c in sorted({f["code"] for f in findings})}},
    }


# ------------------------------------------------------------------ diff layer

CHANGE_TYPES = [
    ("split", lambda a, b: len(SENT_SPLIT.split(b)) > len(SENT_SPLIT.split(a))),
    ("merge", lambda a, b: len(SENT_SPLIT.split(b)) < len(SENT_SPLIT.split(a))),
    ("shorten", lambda a, b: len(words(b)) < len(words(a)) - 3),
    ("lengthen", lambda a, b: len(words(b)) > len(words(a)) + 3),
]


def classify_change(a: str, b: str) -> str:
    for name, test in CHANGE_TYPES:
        try:
            if test(a, b):
                return name
        except Exception:
            pass
    return "wording"


def numbers_core(text: str) -> list[str]:
    """Numbers that are *data*, with citation, cross-reference and unit noise removed.

    '3.2%' vs '3.2' is a unit change, not a number change; '[12]' disappearing is a citation
    change; 'Table 2' -> 'Table 3' is a cross-reference change. Comparing the raw numeric
    tokens would report all three as a changed value and bury the real finding.
    """
    t = CITE_BRACKET.sub(" ", text)
    t = CITE_AUTHOR.sub(" ", t)
    t = FIGURE_REF.sub(" ", t)
    return sorted(m.group(0) for m in re.finditer(r"(?<![A-Za-z])[-−+]?\d+(?:[.,]\d+)?", t))


def fact_drift(before: str, after: str) -> list[dict]:
    """Every way a polish pass can silently change meaning."""
    out = []
    nb, na = numbers_core(before), numbers_core(after)
    if nb != na:
        lost = [x for x in nb if x not in na]
        added = [x for x in na if x not in nb]
        out.append({"code": "FD01", "kind": "number_changed",
                    "detail": {"lost": lost[:8], "added": added[:8]}})
    cb = sorted(m.group(0) for m in CITE_BRACKET.finditer(before)) + \
        sorted(m.group(0) for m in CITE_AUTHOR.finditer(before))
    ca = sorted(m.group(0) for m in CITE_BRACKET.finditer(after)) + \
        sorted(m.group(0) for m in CITE_AUTHOR.finditer(after))
    if cb != ca:
        out.append({"code": "FD02", "kind": "citation_changed",
                    "detail": {"before": cb[:8], "after": ca[:8]}})
    hb = [m.group(0).lower() for m in re.finditer(HEDGE["strong"] + "|" + HEDGE["weak"], before, re.I)]
    ha = [m.group(0).lower() for m in re.finditer(HEDGE["strong"] + "|" + HEDGE["weak"], after, re.I)]
    sb = sum(1 for x in hb if re.match(HEDGE["strong"], x, re.I))
    sa = sum(1 for x in ha if re.match(HEDGE["strong"], x, re.I))
    wb = len(hb) - sb
    wa = len(ha) - sa
    if sa > sb and (sa - sb) > (wa - wb):
        out.append({"code": "FD03", "kind": "claim_strengthened",
                    "detail": {"strong_before": sb, "strong_after": sa,
                               "weak_before": wb, "weak_after": wa,
                               "note": "the rewrite claims more than the draft did"}})
    elif wa > wb and (wa - wb) > (sa - sb):
        out.append({"code": "FD04", "kind": "claim_weakened",
                    "detail": {"weak_before": wb, "weak_after": wa}})
    negb = len(NEGATION.findall(before))
    nega = len(NEGATION.findall(after))
    if negb != nega:
        out.append({"code": "FD05", "kind": "negation_changed",
                    "detail": {"before": negb, "after": nega}})
    ub = sorted(UNIT.findall(before))
    ua = sorted(UNIT.findall(after))
    if ub != ua:
        out.append({"code": "FD06", "kind": "unit_changed",
                    "detail": {"lost": [u for u in ub if u not in ua][:8],
                               "added": [u for u in ua if u not in ub][:8]}})
    fb = sorted(m.group(0) for m in FIGURE_REF.finditer(before))
    fa = sorted(m.group(0) for m in FIGURE_REF.finditer(after))
    if fb != fa:
        out.append({"code": "FD07", "kind": "crossref_changed",
                    "detail": {"before": fb[:8], "after": fa[:8]}})
    return out


def run_diff(before: str, after: str):
    a = [s["text"] for s in sentences(before)]
    b = [s["text"] for s in sentences(after)]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    changes, drifts = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        src = " ".join(a[i1:i2]).strip()
        dst = " ".join(b[j1:j2]).strip()
        if tag == "replace":
            # sentence counts can differ; compare as a block and also pairwise where possible
            pairs = max(i2 - i1, j2 - j1)
            for k in range(pairs):
                sa = a[i1 + k] if i1 + k < i2 else ""
                sb = b[j1 + k] if j1 + k < j2 else ""
                d = fact_drift(sa, sb)
                for item in d:
                    item.update({"before": sa[:200], "after": sb[:200]})
                drifts += d
        elif tag == "delete":
            drifts += [dict(x, before=src[:200], after="", code=x["code"] + "-deleted")
                       for x in fact_drift(src, "")]
        changes.append({"type": classify_change(src, dst), "before": src[:300],
                        "after": dst[:300], "rationale": rationale(src, dst)})
    return {
        "sentence_pairs": min(len(a), len(b)),
        "changes": changes,
        "fact_drift": drifts,
        "drift_summary": {"total": len(drifts),
                          "by_kind": {k: sum(1 for d in drifts if d["kind"] == k)
                                      for k in sorted({d["kind"] for d in drifts})}},
    }


def rationale(a: str, b: str) -> str:
    reasons = []
    if len(words(b)) < len(words(a)):
        reasons.append("shorter: removes words that carry no information")
    if len(words(b)) > len(words(a)):
        reasons.append("longer: restores the subject or the condition the draft elided")
    if re.search(r"\b(?:which|that)\b", a) and not re.search(r"\b(?:which|that)\b", b):
        reasons.append("relative clause replaced by a direct statement")
    if re.search(r"\bnot\b", a) and not re.search(r"\bnot\b", b):
        reasons.append("CHECK: negation disappeared")
    return "; ".join(reasons) or "wording: lexical or grammatical correction"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["audit", "diff", "report"])
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    before = open(a.before, encoding="utf-8").read()
    if a.cmd == "audit":
        rep = run_audit(before)
        rep["file"] = os.path.basename(a.before)
    elif a.cmd == "diff":
        if not a.after:
            print("ERROR: --after is required for diff")
            return 2
        rep = run_diff(before, open(a.after, encoding="utf-8").read())
    else:
        rep = {"schema": SCHEMA, "skill": {"name": "polish-audit", "version": VERSION},
               "case_id": os.path.splitext(os.path.basename(a.before))[0],
               "audit": run_audit(before)}
        if a.after:
            rep["diff"] = run_diff(before, open(a.after, encoding="utf-8").read())
            rep["status"] = ("success"
                             if not rep["diff"]["fact_drift"] and rep["audit"]["summary"]["errors"] == 0
                             else "partial")
        else:
            rep["status"] = "success" if rep["audit"]["summary"]["errors"] == 0 else "partial"
    json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if a.cmd == "audit":
        print(json.dumps(rep["summary"], ensure_ascii=False))
    elif a.cmd == "diff":
        print(json.dumps({"changes": len(rep["changes"]), **rep["drift_summary"]},
                         ensure_ascii=False))
    else:
        print(json.dumps({"status": rep["status"],
                          "errors": rep["audit"]["summary"]["errors"],
                          "changes": len(rep.get("diff", {}).get("changes", [])),
                          "fact_drift": rep.get("diff", {}).get("drift_summary", {})},
                         ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
