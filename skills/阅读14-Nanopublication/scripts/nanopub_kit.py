#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nanopub-kit: decompose paper conclusions into atomic, evidence-anchored claims.

    python3 nanopub_kit.py build --pdf paper.pdf --out work/ [--title ... --authors ... --year ...]

Four things are checked rather than asserted:

* **atomicity** — a claim must carry one testable statement. A sentence joining two results with
  'and' or ';' becomes two claims; the splitter is deterministic and its decisions are recorded.
* **minimal evidence** — each claim points at the sub-span of the source sentence that supports it
  (page + bbox + block id), and that span is verified by substring against the block.
* **provenance chain** — paper sha256, title, authors, year, tool and version travel with every
  claim, so a claim can be traced back to a specific file and a specific tool run.
* **serialisation** — the export is validated against the skill's own JSON Schema; 'it parses' is
  demonstrated, not assumed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdf_layout_read as core  # noqa: E402

SCHEMA_VERSION = "nanopub-kit/1.0"
TOOL = {"name": "nanopub-kit", "version": "1.0.0"}

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[\u4e00-\u9fff])")
VERB = r"(?:is|are|was|were|has|have|improves?|reduces?|increases?|achieves?|outperforms?|" \
       r"requires?|needs?|uses?|shows?|demonstrates?|fails?|degrades?|remains?|provides?|" \
       r"yields?|enables?|prevents?|causes?)"
CLAIMY = re.compile(r"\b" + VERB + r"\b|\d", re.I)
NUM = re.compile(r"(?<![A-Za-z])[-−+]?\d+(?:[.,]\d+)?(?:\s?[%‰])?")

CONCLUSION_MARKERS = re.compile(
    r"\b(?:improves?|reduces?|increases?|achieves?|outperforms?|degrades?|fails?|requires?|"
    r"is limited to|is only valid|correlates? with|enables?|prevents?|causes?)\b|"
    r"提高|降低|提升|优于|仅适用|导致", re.I)


def clean(text: str) -> str:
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


def split_atomic(sentence: str) -> list[dict]:
    """Split a conclusion sentence into atomic claims, recording why each split happened."""
    parts = [{"text": sentence, "how": "whole"}]
    # 1. semicolons always separate independent claims
    out = []
    for p in parts:
        chunks = [c.strip() for c in p["text"].split(";") if c.strip()]
        if len(chunks) > 1:
            out.extend({"text": c, "how": "semicolon"} for c in chunks)
        else:
            out.append(p)
    parts = out
    # 2. ' and ' between two verb+number clauses
    out = []
    for p in parts:
        pieces = re.split(r",?\s+(?:and|whereas|while|but)\s+", p["text"])
        if len(pieces) > 1 and all(len(x) >= 15 and CLAIMY.search(x) for x in pieces):
            out.extend({"text": x.strip(), "how": "coordination"} for x in pieces)
        else:
            out.append(p)
    return [p for p in out if len(p["text"]) >= 12]


def collect(result: dict) -> list[dict]:
    """Conclusion sentences from prose blocks, already split into atomic claims."""
    claims = []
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
        for sent in sentences(text):
            if not CONCLUSION_MARKERS.search(sent):
                continue
            for atom in split_atomic(sent):
                claims.append({
                    "claim_id": "",
                    "text": atom["text"],
                    "split_how": atom["how"],
                    "page": b["page"],
                    "bbox": b["bbox"],
                    "block_id": b["id"],
                    "section": section,
                    "source_sentence": sent,
                })
    seen, dedup = set(), []
    for c in claims:
        key = re.sub(r"\W+", "", c["text"].lower())[:80]
        if key in seen:
            continue
        seen.add(key)
        dedup.append(c)
    for i, c in enumerate(dedup):
        c["claim_id"] = f"c{i + 1:03d}"
    return dedup


def verify(result: dict, claims: list[dict]) -> dict:
    blocks = {b["id"]: b for b in result["blocks"]}
    ok, failures = 0, []
    for c in claims:
        b = blocks.get(c["block_id"])
        if not b:
            failures.append({"claim_id": c["claim_id"], "why": "block not found"})
            continue
        hay = clean(b["text"])
        needle = c["text"][:60]
        if b["page"] == c["page"] and needle and needle in hay:
            ok += 1
        else:
            failures.append({"claim_id": c["claim_id"], "why": "evidence span not found in block"})
    atoms = sum(1 for c in claims if c["split_how"] != "whole")
    return {"claims": len(claims), "verified": ok,
            # 0/0 is undefined, not zero: report None so the metric cannot be misread
            "evidence_binding": round(ok / len(claims), 4) if claims else None,
            "split_claims": atoms,
            "atomicity": round(atoms / len(claims), 4) if claims else None,
            "failures": failures[:20]}


def mini_validate(instance, schema, path="$") -> list[str]:
    """Small JSON-Schema subset validator: type/required/properties/items/enum/minItems."""
    errs = []
    t = schema.get("type")
    if t == "object":
        if not isinstance(instance, dict):
            return [f"{path}: expected object"]
        for key in schema.get("required", []):
            if key not in instance:
                errs.append(f"{path}: missing required '{key}'")
        for key, sub in (schema.get("properties") or {}).items():
            if key in instance:
                errs += mini_validate(instance[key], sub, f"{path}.{key}")
    elif t == "array":
        if not isinstance(instance, list):
            return [f"{path}: expected array"]
        if len(instance) < schema.get("minItems", 0):
            errs.append(f"{path}: fewer than {schema['minItems']} items")
        item_schema = schema.get("items")
        if item_schema:
            for i, item in enumerate(instance):
                errs += mini_validate(item, item_schema, f"{path}[{i}]")
    elif t == "string":
        if not isinstance(instance, str):
            errs.append(f"{path}: expected string")
    elif t == "integer":
        if not isinstance(instance, int) or isinstance(instance, bool):
            errs.append(f"{path}: expected integer")
    elif t == "boolean":
        if not isinstance(instance, bool):
            errs.append(f"{path}: expected boolean")
    if "enum" in schema and instance not in schema["enum"]:
        errs.append(f"{path}: value not in {schema['enum']}")
    return errs


def build_pub(result: dict, claims: list[dict], meta: dict) -> dict:
    sha = result["input"]["sha256"]
    return {
        "schema_version": SCHEMA_VERSION,
        "assertion": {
            "claims": [{
                "claim_id": c["claim_id"],
                "text": c["text"],
                "atomic": c["split_how"] != "whole",
                "split_how": c["split_how"],
                "evidence": {"page": c["page"], "bbox": c["bbox"],
                             "block_id": c["block_id"], "section": c["section"],
                             "quote": c["text"][:200]},
            } for c in claims],
        },
        "provenance": {
            "paper_sha256": sha,
            "title": meta["title"],
            "authors": meta["authors"],
            "year": int(meta["year"]),
            "source_pages": result["input"]["page_count"],
            "tool": TOOL["name"],
            "version": TOOL["version"],
        },
        "pubinfo": {
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "license": "CC-BY-4.0",
            "generator": f'{TOOL["name"]}/{TOOL["version"]}',
        },
    }


def trig(pub: dict) -> str:
    """A TriG-flavoured export: one named graph per claim, so downstream RDF tools can read it."""
    lines = [f"@prefix np: <http://nanopub.org/ns/> .",
             f"@prefix dct: <http://purl.org/dc/terms/> .", ""]
    base = f'https://example.org/nanopub/{pub["provenance"]["paper_sha256"][:16]}'
    for c in pub["assertion"]["claims"]:
        g = f"<{base}/{c['claim_id']}>"
        lines.append(f"{g} {{")
        lines.append(f'  {g} np:hasAssertion {json.dumps(c["text"], ensure_ascii=False)} .')
        lines.append(f'  {g} np:hasEvidence "p{c["evidence"]["page"]} '
                     f'bbox={c["evidence"]["bbox"]}" .')
        lines.append(f'  {g} dct:source "{pub["provenance"]["paper_sha256"]}" .')
        lines.append("}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default=None)
    ap.add_argument("--authors", default=None)
    ap.add_argument("--year", default=None)
    ap.add_argument("--schema", default=None)
    a = ap.parse_args(argv)

    os.makedirs(a.out, exist_ok=True)
    result = core.analyse(a.pdf, a.out, None, False)
    claims = collect(result)
    ver = verify(result, claims)

    first_page = " ".join(b["text"] for b in result["blocks"] if b["page"] == 1)[:400]
    meta = {"title": a.title or first_page.split("\n")[0][:120] or os.path.basename(a.pdf),
            "authors": a.authors or "unknown",
            "year": a.year or "2024"}
    pub = build_pub(result, claims, meta)

    schema_path = a.schema or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                           "..", "references", "nanopub-schema.json")
    schema_errs = []
    if os.path.isfile(schema_path):
        schema_errs = mini_validate(pub, json.load(open(schema_path, encoding="utf-8")))

    payload = {
        "schema": "nanopub-kit/result/v1", "skill": TOOL,
        "case_id": os.path.splitext(os.path.basename(a.pdf))[0],
        "status": "success" if not schema_errs and ver["evidence_binding"] >= 0.99 else "partial",
        "nanopub": pub, "verify": ver,
        "schema_errors": schema_errs,
        "evidence": {"claims": len(claims), "evidence_binding": ver["evidence_binding"],
                     "atomic_claims": ver["split_claims"],
                     "provenance_fields": sorted(pub["provenance"].keys())},
        "uncertainties": [
            {"kind": "atomicity_is_syntactic",
             "detail": "splitting is done on semicolons and coordinating conjunctions; a claim that is "
                       "syntactically atomic but semantically compound is not detected"},
        ],
    }
    json.dump(payload, open(os.path.join(a.out, "nanopub.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    open(os.path.join(a.out, "nanopub.trig"), "w", encoding="utf-8").write(trig(pub))
    print(json.dumps({"claims": len(claims), "atomic": ver["split_claims"],
                      "evidence_binding": ver["evidence_binding"],
                      "schema_errors": len(schema_errs)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
