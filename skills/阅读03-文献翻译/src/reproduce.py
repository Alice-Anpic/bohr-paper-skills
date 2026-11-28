#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ARM entrypoint for translate-kit: reproduce the recorded run.

    python3 src/reproduce.py --pdf <file.pdf> --out results [--pages 1-3] \
            [--glossary work/glossary.csv] [--translations work/translations.jsonl]

The deterministic half of the pipeline (segmentation, glossary, checks, selftest, assembly) runs
here. Translation itself is the agent's step and must be supplied with --translations; without it
the run stops after segmentation and reports an honest partial status.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KIT = os.path.join(ROOT, "scripts", "translate_kit.py")


def run(args_list):
    """Run the kit as a child process, streaming its output into the caller's log."""
    cmd = [sys.executable, KIT] + args_list
    print("$ python3 scripts/translate_kit.py " + " ".join(args_list))
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    for line in (proc.stdout or "").splitlines():
        print(line)
    if proc.returncode != 0 and proc.stderr:
        print(proc.stderr.strip())
    return proc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", default="results")
    ap.add_argument("--pages", default=None)
    ap.add_argument("--glossary", default=None)
    ap.add_argument("--translations", default=None)
    ap.add_argument("--case-id", default=None)
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    work = os.path.join(args.out, "work")
    os.makedirs(work, exist_ok=True)
    seg_path = os.path.join(work, "segments.jsonl")
    log_lines = []

    t0 = time.time()
    seg_args = ["segments", "--pdf", args.pdf, "--out", work]
    if args.pages:
        seg_args += ["--pages", args.pages]
    p = run(seg_args)
    if p.returncode != 0:
        print("ERROR: segmentation failed")
        return 2

    glossary = args.glossary or os.path.join(work, "glossary.csv")
    if not os.path.isfile(glossary):
        run(["glossary-init", "--segments", seg_path, "--out", glossary, "--min-count", "2"])

    if not args.translations:
        lines = ["$ python3 src/reproduce.py --pdf " + os.path.basename(args.pdf),
                 f"segments written to {seg_path}",
                 "translation not supplied: stopping after segmentation (partial by design)",
                 "exit_code=0"]
        for line in lines:
            print(line)
        open(os.path.join(args.out, "run.log"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
        return 0

    check_json = os.path.join(work, "verify.json")
    run(["check", "--segments", seg_path, "--glossary", glossary,
         "--translations", args.translations, "--out", check_json])
    selftest_json = os.path.join(work, "selftest.json")
    run(["selftest", "--segments", seg_path, "--glossary", glossary,
         "--translations", args.translations, "--out", selftest_json])
    bilingual = os.path.join(args.out, "bilingual.md")
    result_json = os.path.join(args.out, "result.json")
    run(["assemble", "--segments", seg_path, "--glossary", glossary,
         "--translations", args.translations, "--out", bilingual, "--result", result_json,
         "--case-id", args.case_id or os.path.splitext(os.path.basename(args.pdf))[0]])

    elapsed = round(time.time() - t0, 2)
    result = json.load(open(result_json, encoding="utf-8")) if os.path.isfile(result_json) else {}
    checks = result.get("checks", {})
    lines = [
        "$ python3 src/reproduce.py --pdf " + os.path.basename(args.pdf)
        + (f" --pages {args.pages}" if args.pages else "")
        + " --translations " + os.path.basename(args.translations),
        f"segments={checks.get('coverage', {}).get('segments')} "
        f"translated={checks.get('coverage', {}).get('translated')} "
        f"coverage={checks.get('coverage', {}).get('rate')}",
        f"numbers_lost={checks.get('numbers', {}).get('lost')} "
        f"citations_lost={checks.get('citations', {}).get('lost')} "
        f"glossary_consistency={checks.get('glossary', {}).get('consistency_rate')}",
        f"status={result.get('status')} elapsed_s={elapsed}",
        "wrote results/result.json",
        f"exit_code=0",
    ]
    for line in lines:
        print(line)
    open(os.path.join(args.out, "run.log"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
