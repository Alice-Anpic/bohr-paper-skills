"""Synthetic corpus for kg-kit: known triples plus alias traps (merge vs do-not-merge)."""
from __future__ import annotations

import json
import os
import shutil

import pymupdf

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus_kg")

CASES = {
    # one clean triple, no aliases
    "00_basic": {
        "text": ["4 Results", "GloVe improves accuracy on SST-2 by 1.2%.",
                 "The GloVe baseline reduces latency over BERT by 8%."],
        "triples": [["GloVe", "improve", "accuracy"], ["GloVe", "reduce", "latency"]],
        "nodes": 3,
        "must_merge": [],
    },
    # acronym must merge into one node
    "01_acronym_merge": {
        "text": ["3 Method",
                 "Bidirectional Encoder Representations from Transformers (BERT) is our encoder.",
                 "BERT improves F1 on SQuAD by 4.1%.",
                 "The BERT encoder reduces latency by 12%."],
        "triples": [["BERT", "improve", "F1"], ["BERT", "reduce", "latency"]],
        "nodes": 3,
        "must_merge": ["BERT"],
    },
    # a different entity whose name *contains* the acronym must not merge
    "02_no_false_merge": {
        "text": ["3 Method",
                 "BERT improves accuracy by 2.0%.",
                 "The GPT baseline reduces accuracy by 1.0%.",
                 "Generative Pre-trained Transformer (GPT) is a decoder-only model."],
        "triples": [["BERT", "improve", "accuracy"], ["GPT", "reduce", "accuracy"]],
        "nodes": 3,
        "must_merge": ["GPT"],
    },
    # no relation verb: no edges at all
    "03_no_relation": {
        "text": ["2 Data", "The dataset contains two partitions.", "We describe the setup."],
        "triples": [],
        "nodes": 0,
        "must_merge": [],
    },
}


def build_pdf(path, paragraphs):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 72
    for p in paragraphs:
        size = 13 if re_heading(p) else 11
        page.insert_text((72, y), p, fontsize=size)
        y += 26
    doc.save(path)
    doc.close()


def re_heading(text):
    return bool(__import__("re").match(r"^\d+(\.\d+)?\s+[A-Z]", text))


def main():
    if os.path.isdir(ROOT):
        shutil.rmtree(ROOT)
    for name, spec in CASES.items():
        d = os.path.join(ROOT, name)
        os.makedirs(d, exist_ok=True)
        build_pdf(os.path.join(d, "paper.pdf"), spec["text"])
        json.dump({k: v for k, v in spec.items() if k != "text"},
                  open(os.path.join(d, "expected.json"), "w", encoding="utf-8"), indent=2)
    print(f"cases: {len(CASES)}")


if __name__ == "__main__":
    main()
