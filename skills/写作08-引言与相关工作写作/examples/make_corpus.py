"""Generate a labelled corpus for related-work-synth: route groupings and related-work faults."""
from __future__ import annotations

import json
import os
import shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus_related")

BIB = r"""@article{li2021,
  author = {Li, Ming},
  title = {Contrastive Objectives for Sentence Embeddings},
  journal = {JNLP},
  year = {2021}
}
@article{zhao2022,
  author = {Zhao, Yan},
  title = {Contrastive Learning with Hard Negatives},
  journal = {TMLR},
  year = {2022}
}
@inproceedings{wang2019,
  author = {Wang, Hui},
  title = {Sparse Attention Revisited},
  booktitle = {Proc. ACL},
  year = {2019}
}
@article{kim2020,
  author = {Kim, Sol},
  title = {Efficient Attention for Long Documents},
  journal = {EMNLP},
  year = {2020}
}
"""

CLEAN = """Related work falls into two routes. Contrastive objectives align sentence embeddings by pulling positives together [1], whereas hard-negative mining sharpens the same objective [2]. Sparse attention reduces quadratic cost [3], and efficient attention extends it to long documents [4]. Compared with the contrastive route, attention work targets compute rather than representation quality [2, 4]. However, no prior work quantifies how these two routes interact under domain shift [1-4]. We contribute a joint analysis, reported in Figure 2.
"""

CASES = {
    "00_clean": (CLEAN, [], None),
    "01_filler": (
        "In recent years, sentence embeddings have attracted much attention. "
        + CLEAN, ["RW01"], None),
    "02_chain": (
        "Contrastive objectives pull positives together [1]. Hard negatives sharpen the objective "
        "[2]. Sparse attention reduces cost [3]. Efficient attention handles long documents [4]. "
        "No prior work combines them under domain shift [1-4].", ["RW02"], None),
    "03_gap_unsupported": (
        # the two sentences before the gap carry no citation: the gap is asserted, not derived
        "Contrastive objectives pull positives together. Hard negatives sharpen the objective. "
        "However, no prior work quantifies how the two routes interact under domain shift. "
        "We contribute a joint analysis in Figure 2 [1].", ["RW03"], None),
    "04_contrib_no_anchor": (
        CLEAN.replace("We contribute a joint analysis, reported in Figure 2.",
                      "We contribute a joint analysis of the two routes."), ["RW04"], None),
    "05_no_citation": (
        "Related work covers contrastive objectives and sparse attention. Both are widely used. "
        "However, no prior work combines them. We contribute a joint analysis in Figure 2.",
        ["RW06", "RW03"], None),
}

# expected route groups per case (None = do not check grouping)
GROUPS = {
    "00_clean": [["kim2020", "wang2019"], ["li2021", "zhao2022"]],
}


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


def main():
    if os.path.isdir(ROOT):
        shutil.rmtree(ROOT)
    for name, (text, codes, _) in CASES.items():
        d = os.path.join(ROOT, name)
        w(os.path.join(d, "section.md"), text + "\n")
        w(os.path.join(d, "refs.bib"), BIB)
        w(os.path.join(d, "expected.json"),
          json.dumps({"codes": codes, "expect_groups": GROUPS.get(name)},
                     ensure_ascii=False, indent=2))
    print(f"cases: {len(CASES)}")


if __name__ == "__main__":
    main()
