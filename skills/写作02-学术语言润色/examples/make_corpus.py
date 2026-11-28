"""Generate a labelled corpus for polish-audit: rule faults, and polish pairs with injected drift."""
from __future__ import annotations

import json
import os
import shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus_polish")

CLEAN = (
    "Building models that generalise across tasks remains difficult. "
    "We introduce a method that improves accuracy by 3.2% on three benchmarks [12]. "
    "The gain holds under domain shift, and we report the full ablation in Table 2. "
    "On very small datasets the effect is smaller, and we treat that regime as future work."
)

CASES = {
    "00_clean": (CLEAN, []),
    "PL01_long_sentence": (
        CLEAN + " This method also combines several components that we now describe in detail, "
        "including the encoder, the contrastive objective, the augmentation pipeline, the "
        "scheduler, the evaluation protocol and the ablation grid, which together make the "
        "pipeline reproducible but also considerably more complex than earlier systems.", ["PL01"]),
    "PL02_spacing": (CLEAN.replace("We introduce", "We  introduce"), ["PL02"]),
    "PL03_repeat": (CLEAN.replace("the effect", "the the effect"), ["PL03"]),
    "PL04_terms": ("We study pre-training objectives. " + CLEAN
                   + " The pretraining stage is cheap.", ["PL04"]),
    "PL05_abbr": (CLEAN + " We evaluate with NLP metrics.", ["PL05"]),
    "PL06_hedge": (CLEAN + " Our results demonstrate that the gain may be small.", ["PL06"]),
    "PL07_bare_claim": (CLEAN + " Accuracy improves by 4.1% in all settings.", ["PL07"]),
    "PL08_dangling": (CLEAN + " This is important for practice.", ["PL08"]),
}

DRIFT = {
    "FD01_number_changed": (CLEAN, CLEAN.replace("3.2%", "3.5%"), "number_changed"),
    "FD02_citation_dropped": (CLEAN, CLEAN.replace(" [12]", ""), "citation_changed"),
    "FD03_claim_strengthened": (
        CLEAN,
        CLEAN.replace("we treat that regime as future work",
                      "we demonstrate that this regime is already solved"),
        "claim_strengthened"),
    "FD05_negation_changed": (CLEAN, CLEAN.replace("the effect is smaller",
                                                   "the effect is not smaller"), "negation_changed"),
    "FD06_unit_changed": (CLEAN, CLEAN.replace("3.2%", "3.2"), "unit_changed"),
    "FD07_crossref_changed": (CLEAN, CLEAN.replace("Table 2", "Table 3"), "crossref_changed"),
    "FD99_no_change": (CLEAN, CLEAN.replace("remains difficult", "is still difficult"), None),
}


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


def main():
    if os.path.isdir(ROOT):
        shutil.rmtree(ROOT)
    for name, (text, expected) in CASES.items():
        w(os.path.join(ROOT, "cases", name, "draft.md"), text + "\n")
        w(os.path.join(ROOT, "cases", name, "expected.json"),
          json.dumps({"codes": expected}, ensure_ascii=False, indent=2))
    for name, (before, after, kind) in DRIFT.items():
        base = os.path.join(ROOT, "drift", name)
        w(os.path.join(base, "before.md"), before + "\n")
        w(os.path.join(base, "after.md"), after + "\n")
        w(os.path.join(base, "expected.json"),
          json.dumps({"expected_drift_kind": kind}, ensure_ascii=False, indent=2))
    print(f"cases: {len(CASES)}, drift pairs: {len(DRIFT)}")


if __name__ == "__main__":
    main()
