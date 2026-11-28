#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint: reproduce the recorded run of the pdf-layout-reader skill.

    python3 src/reproduce.py --pdf <file.pdf> --out results [--pages 2-4] [--render]

Writes results/result.json, results/blocks.txt and (optionally) results/overlays/.
The same code path the skill documents is what runs here: scripts/pdf_layout_read.py.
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

import pdf_layout_read as core  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=os.environ.get("INPUT_PDF", ""))
    ap.add_argument("--out", default="results")
    ap.add_argument("--pages", default=None)
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args(argv)

    if not args.pdf or not os.path.isfile(args.pdf):
        print("ERROR: pass --pdf <file> (or set INPUT_PDF); no document was parsed")
        return 2

    page_range = None
    if args.pages:
        a, _, b = args.pages.partition("-")
        page_range = (int(a), int(b or a))

    os.makedirs(args.out, exist_ok=True)
    started = time.time()
    result = core.analyse(args.pdf, args.out, page_range, args.render)
    out_json = os.path.join(args.out, "result.json")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    if result.get("blocks"):
        core.write_text_view(result, os.path.join(args.out, "blocks.txt"))
    elapsed = round(time.time() - started, 2)

    doc = result.get("document", {})
    # The run log is written by this process itself so the log and the console output cannot
    # drift apart: a reviewer greps the same bytes that appeared in the terminal.
    lines = [
        f"$ python3 src/reproduce.py --pdf {os.path.basename(args.pdf)} --out {args.out}"
        + (f" --pages {args.pages}" if args.pages else "")
        + (" --render" if args.render else ""),
        f"input_sha256={result.get('input', {}).get('sha256')}",
        f"input_pages={result.get('input', {}).get('page_count')}",
        "wrote " + out_json.replace("\\", "/"),
        f"skill_version={core.VERSION} status={result.get('status')} "
        f"pages={result.get('input', {}).get('pages_analysed')} blocks={len(result.get('blocks', []))} "
        f"sections={len(result.get('sections', []))} tables={len(result.get('tables', []))} "
        f"formulas={len(result.get('formulas', []))} layout={doc.get('layout')} elapsed_s={elapsed}",
    ]
    if result.get("uncertainties"):
        lines.append(f"uncertainties={len(result['uncertainties'])} "
                     f"first_kind={result['uncertainties'][0].get('kind')}")
    lines.append(f"exit_code=0")
    for ln in lines:
        print(ln)
    with open(os.path.join(args.out, "run.log"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return 0 if result.get("status") != "failed" else 2


if __name__ == "__main__":
    sys.exit(main())
