#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Case driver: read a platform case, parse its PDF(s), map onto the output contract.

    python3 scripts/run_case.py --input /input --output /app/output

Inputs it looks for, in order:
    <input>/case.json      platform case descriptor (case_id, output_contract, pdf path)
    <input>/*.pdf          a single PDF when no descriptor exists
    <input>/task.md        read only to *report* the requested contract fields

Outputs:
    <output>/result.json   structured result, always with case_id and status
    <output>/blocks.txt    reading-order plain text
    <output>/overlays/     page PNGs when --render is passed

Nothing is invented: a contract field that cannot be produced from the document is written with
an explicit unavailable marker and listed in `contract_report`.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pdf_layout_read as core  # noqa: E402


def load_case(input_dir: str) -> dict:
    path = os.path.join(input_dir, "case.json")
    if os.path.isfile(path):
        # utf-8-sig: case files exported from Windows tools often carry a BOM
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                with open(path, encoding=enc) as fh:
                    return json.load(fh)
            except Exception:
                continue
    return {}


def find_pdfs(input_dir: str, case: dict) -> list[str]:
    """Locate the PDFs for this case: explicit paths first, then a scan of the input tree."""
    found = []
    for key in ("pdf", "pdf_path", "input", "input_path", "document", "source"):
        val = case.get(key)
        if isinstance(val, str) and val.lower().endswith(".pdf"):
            cand = val if os.path.isabs(val) else os.path.join(input_dir, val)
            if os.path.isfile(cand):
                found.append(cand)
    for sub in ("", "material", "materials", "data", "input"):
        found.extend(sorted(glob.glob(os.path.join(input_dir, sub, "*.pdf"))))
    seen, out = set(), []
    for f in found:
        rp = os.path.realpath(f)
        if rp not in seen:
            seen.add(rp)
            out.append(f)
    return out


CONTRACT_HINTS = {
    "reading_order": lambda r: [b["id"] for b in r["blocks"]],
    "sections": lambda r: r["sections"],
    "tables": lambda r: r["tables"],
    "formulas": lambda r: r["formulas"],
    "pages": lambda r: r["pages"],
    "blocks": lambda r: r["blocks"],
    "text": lambda r: os.path.join("blocks.txt"),
    "evidence": lambda r: r["evidence"],
    "uncertainties": lambda r: r["uncertainties"],
    "status": lambda r: r["status"],
}


def map_contract(result: dict, contract: dict | list | None) -> dict:
    """Fill every declared output_contract field, or state precisely why it is unavailable."""
    report = {}
    if not contract:
        report["_note"] = "no output_contract declared by the case; canonical fields are emitted"
        return report
    names = contract if isinstance(contract, list) else list(contract.keys())
    for name in names:
        key = str(name).strip()
        matched = None
        for hint, getter in CONTRACT_HINTS.items():
            if hint in key.lower():
                matched = getter(result)
                break
        if matched is None:
            report[key] = {"available": False,
                           "reason": "no producer for this contract field in pdf-layout-reader; "
                                     "left unfilled rather than fabricated"}
        else:
            report[key] = {"available": True, "produced_from": f"result.{key}"}
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="/input")
    ap.add_argument("--output", default="/app/output")
    ap.add_argument("--pages", default=None)
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args(argv)

    os.makedirs(args.output, exist_ok=True)
    case = load_case(args.input)
    pdfs = find_pdfs(args.input, case)

    if not pdfs:
        payload = {
            "schema": core.SCHEMA, "skill": {"name": "pdf-layout-reader", "version": core.VERSION},
            "case_id": case.get("case_id") or "unknown",
            "status": "failed",
            "status_reason": f"no PDF found under {args.input}; nothing was parsed",
            "blocks": [], "pages": [], "sections": [], "tables": [], "formulas": [],
            "uncertainties": [], "contract_report": map_contract({}, case.get("output_contract")),
        }
        with open(os.path.join(args.output, "result.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        print(json.dumps({"status": "failed", "reason": payload["status_reason"]}))
        return 2

    page_range = None
    if args.pages:
        a, _, b = args.pages.partition("-")
        page_range = (int(a), int(b or a))

    results, worst = [], "success"
    for pdf in pdfs:
        res = core.analyse(pdf, args.output, page_range, args.render)
        results.append(res)
        if res.get("status") == "failed":
            worst = "failed"
        elif res.get("status") == "partial" and worst == "success":
            worst = "partial"

    primary = results[0]
    if len(results) > 1:
        primary = dict(primary)
        primary["additional_documents"] = [
            {"input": r.get("input"), "status": r.get("status"),
             "block_count": len(r.get("blocks", [])), "page_count": r.get("input", {}).get("page_count")}
            for r in results[1:]
        ]

    primary["case_id"] = case.get("case_id") or primary.get("case_id")
    if worst == "failed":
        primary["status"], primary["status_reason"] = "failed", "at least one input PDF failed"
    elif worst == "partial" and primary.get("status") == "success":
        primary["status"], primary["status_reason"] = "partial", "at least one input PDF was partial"
    primary["contract_report"] = map_contract(primary, case.get("output_contract"))

    out_json = os.path.join(args.output, "result.json")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(primary, fh, ensure_ascii=False, indent=2)
    if primary.get("blocks"):
        core.write_text_view(primary, os.path.join(args.output, "blocks.txt"))
    print(json.dumps({"status": primary["status"], "case_id": primary["case_id"],
                      "pdfs": [os.path.basename(p) for p in pdfs],
                      "blocks": len(primary.get("blocks", [])),
                      "out": out_json}, ensure_ascii=False))
    return 0 if primary["status"] != "failed" else 2


if __name__ == "__main__":
    sys.exit(main())
