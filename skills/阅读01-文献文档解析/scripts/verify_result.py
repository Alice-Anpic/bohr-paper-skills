#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-check for a pdf-layout-reader result.json.

    python3 scripts/verify_result.py --result out/result.json [--pdf paper.pdf]

Structural assertions only. A pass means the result is internally consistent and every unit is
locatable, not that the reading order is scientifically correct.
"""

from __future__ import annotations

import argparse
import json
import os
import sys


def check(result: dict, pdf_path: str | None) -> tuple[list[str], list[str]]:
    fails, notes = [], []

    for field in ("schema", "case_id", "status", "input", "document", "pages", "blocks",
                  "sections", "tables", "formulas", "evidence", "uncertainties"):
        if field not in result:
            fails.append(f"missing top-level field: {field}")
    if fails:
        return fails, notes

    if result["status"] not in ("success", "partial", "failed"):
        fails.append(f"unexpected status: {result['status']}")
    if result["status"] == "failed":
        notes.append("status is failed; structural checks below are still evaluated")

    pages = {p["page"] for p in result["pages"]}
    if not pages and result["status"] != "failed":
        fails.append("no page records")

    page_wh = {}
    for p in result["pages"]:
        if not (isinstance(p.get("size"), list) and len(p["size"]) == 2):
            fails.append(f"page {p.get('page')}: missing size")
            continue
        page_wh[p["page"]] = p["size"]

    order_by_page = {}
    for b in result["blocks"]:
        bid = b.get("id")
        if b.get("page") not in pages:
            fails.append(f"block {bid}: page {b.get('page')} has no page record")
            continue
        bbox = b.get("bbox")
        if not (isinstance(bbox, list) and len(bbox) == 4 and all(isinstance(v, (int, float)) for v in bbox)):
            fails.append(f"block {bid}: bbox is not 4 numbers")
            continue
        w, h = page_wh.get(b["page"], (0, 0))
        x0, y0, x1, y1 = bbox
        if x0 > x1 or y0 > y1:
            fails.append(f"block {bid}: inverted bbox {bbox}")
        if w and h and (x0 < -1 or y0 < -1 or x1 > w + 1 or y1 > h + 1):
            fails.append(f"block {bid}: bbox {bbox} outside page box {w}x{h}")
        if not str(b.get("text", "")).strip():
            fails.append(f"block {bid}: empty text")
        order_by_page.setdefault(b["page"], []).append(b.get("order"))

    for page, orders in order_by_page.items():
        if any(o is None for o in orders):
            fails.append(f"page {page}: block without an order index")
            continue
        if sorted(orders) != list(range(len(orders))):
            fails.append(f"page {page}: order indices are not dense 0..n-1")

    block_ids = {b.get("id") for b in result["blocks"]}
    for s in result["sections"]:
        if s.get("block_id") not in block_ids:
            fails.append(f"section {s.get('title')!r}: block_id {s.get('block_id')} does not exist")
    for coll, name in ((result["tables"], "table"), (result["formulas"], "formula")):
        for item in coll:
            if item.get("page") not in pages:
                fails.append(f"{name} {item.get('id')}: page {item.get('page')} has no page record")
            if not (isinstance(item.get("bbox"), list) and len(item["bbox"]) == 4):
                fails.append(f"{name} {item.get('id')}: bbox is not 4 numbers")

    ev = result["evidence"]
    if ev.get("block_count") != len(result["blocks"]):
        fails.append(f"evidence.block_count {ev.get('block_count')} != actual {len(result['blocks'])}")
    if result["blocks"] and ev.get("blocks_with_bbox", 0) < len(result["blocks"]):
        fails.append("some blocks are missing a bbox, so they are not locatable")

    for t in result["tables"]:
        for row in t.get("rows", []):
            for cell in row.get("cells", []):
                if "row" not in cell or "col" not in cell:
                    fails.append(f"table {t.get('id')}: cell without row/col ownership")
                    break

    if pdf_path:
        if not os.path.isfile(pdf_path):
            fails.append(f"--pdf not found: {pdf_path}")
        else:
            try:
                import pymupdf
            except ImportError:
                try:
                    import fitz as pymupdf
                except ImportError:
                    fails.append("PyMuPDF unavailable; cannot cross-check the PDF")
                    pymupdf = None
            if pymupdf is not None:
                doc = pymupdf.open(pdf_path)
                if result["input"].get("page_count") != doc.page_count:
                    fails.append(f"input.page_count {result['input'].get('page_count')} != "
                                 f"actual {doc.page_count}")
                if result["input"].get("bytes") and \
                        result["input"]["bytes"] != os.path.getsize(pdf_path):
                    fails.append("input.bytes does not match the file on disk")
                notes.append(f"PDF cross-check: {doc.page_count} pages, "
                             f"{len(result['blocks'])} blocks analysed")
    return fails, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    ap.add_argument("--pdf", default=None)
    args = ap.parse_args(argv)

    with open(args.result, encoding="utf-8") as fh:
        result = json.load(fh)
    fails, notes = check(result, args.pdf)

    payload = {"result": args.result, "verdict": "pass" if not fails else "fail",
               "failures": fails, "notes": notes}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
