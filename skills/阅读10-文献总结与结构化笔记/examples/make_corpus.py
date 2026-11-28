"""Generate synthetic mini-papers with a known role structure, for note-kit role detection.

Each case is a real PDF built with PyMuPDF so the whole pipeline (layout -> sections -> notes) runs
on it. One role is removed per case, which makes "does the matrix notice a missing role" measurable.
"""
from __future__ import annotations

import json
import os
import shutil

import pymupdf

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus_notes")

SECTIONS = {
    "question": ("1 Introduction",
                 "We ask whether contrastive objectives transfer across domains. "
                 "This paper studies transfer with sparse annotation."),
    "data": ("2 Data",
             "We train on the SST-2 dataset with 67k examples and evaluate on a held-out split."),
    "method": ("3 Method",
               "We propose an encoder that fuses two views and we train it with a contrastive objective."),
    "finding": ("4 Results",
                "The method improves accuracy by 2.4% over the baseline and achieves 91.3% overall."),
    "limitation": ("5 Limitations",
                   "A limitation is that throughput degrades when sequences exceed 512 tokens. "
                   "Future work will address longer inputs."),
}


def build_pdf(path, order, title="A Synthetic Mini Paper"):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 72
    page.insert_text((72, y), title, fontsize=16)
    y += 34
    for role in order:
        heading, body = SECTIONS[role]
        page.insert_text((72, y), heading, fontsize=13)
        y += 20
        rect = pymupdf.Rect(72, y, 523, y + 90)
        page.insert_textbox(rect, body, fontsize=11)
        y += 100
        if y > 720:
            page = doc.new_page(width=595, height=842)
            y = 72
    doc.save(path)
    doc.close()


CASES = {
    # expected role sets are exact: the limitation sentence is the only source of a "condition"
    "00_complete": (["question", "data", "method", "finding", "limitation"],
                    ["question", "data", "method", "finding", "limitation", "condition"]),
    "01_no_limitation": (["question", "data", "method", "finding"],
                         ["question", "data", "method", "finding"]),
    "02_no_data": (["question", "method", "finding", "limitation"],
                   ["question", "method", "finding", "limitation", "condition"]),
    "03_no_finding": (["question", "data", "method", "limitation"],
                      ["question", "data", "method", "limitation", "condition"]),
}


def main():
    if os.path.isdir(ROOT):
        shutil.rmtree(ROOT)
    for name, (order, expected_roles) in CASES.items():
        d = os.path.join(ROOT, name)
        os.makedirs(d, exist_ok=True)
        build_pdf(os.path.join(d, "paper.pdf"), order)
        json.dump({"roles": expected_roles}, open(os.path.join(d, "expected.json"), "w",
                                                  encoding="utf-8"), indent=2)
    print(f"cases: {len(CASES)}")


if __name__ == "__main__":
    main()
