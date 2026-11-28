"""Generate a labelled corpus for cite-audit: citation/bibliography faults and duplicate records."""
from __future__ import annotations

import json
import os
import shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus_cite")

BIB_GOOD = r"""@article{li2021,
  author = {Li, Ming and Zhao, Yan},
  title = {Contrastive Objectives for Sentence Embeddings},
  journal = {Journal of NLP},
  year = {2021},
  doi = {10.1000/jnlp.2021.42}
}
@inproceedings{wang2019,
  author = {Wang, Hui},
  title = {Sparse Attention Revisited},
  booktitle = {Proc. ACL},
  year = {2019}
}
@article{chen2022,
  author = {Chen, Rui and Singh, Aria},
  title = {Data Augmentation under Domain Shift},
  journal = {TMLR},
  year = {2022}
}
"""

TEX_KEY_CLEAN = r"""\section{Introduction}
Contrastive objectives improve sentence embeddings \cite{li2021}.
Sparse attention reduces cost \cite{wang2019}.
Augmentation helps under domain shift \cite{chen2022}.
"""

TEX_NUM_CLEAN = r"""\section{Introduction}
Contrastive objectives improve embeddings [1].
Sparse attention lowers cost [2], and augmentation helps [3].
"""

CASES = {
    "00_clean_key": (TEX_KEY_CLEAN, BIB_GOOD, []),
    "00_clean_numeric": (TEX_NUM_CLEAN, BIB_GOOD, []),
    "01_dangling_key": (TEX_KEY_CLEAN.replace("\\cite{chen2022}", "\\cite{chen2022x}"),
                        BIB_GOOD, ["C01"]),
    "02_unused_entry": (TEX_KEY_CLEAN.replace("Augmentation helps under domain shift \\cite{chen2022}.",
                                              "Augmentation helps under domain shift."),
                        BIB_GOOD, ["C02"]),
    "03_duplicate_key": (TEX_KEY_CLEAN,
                         BIB_GOOD.replace("@article{chen2022,",
                                          "@article{chen2022,\n  author = {Chen, Rui},\n  title = {Duplicate},\n  journal = {X},\n  year = {2022}\n}\n@article{chen2022,"),
                         ["C03"]),
    "04_missing_field": (TEX_KEY_CLEAN,
                         BIB_GOOD.replace("  year = {2019}\n}", "}"),
                         ["C04"]),
    "05_duplicate_work": (TEX_KEY_CLEAN,
                          BIB_GOOD + r"""@misc{li2021arxiv,
  author = {Li, Ming and Zhao, Yan},
  title = {Contrastive objectives for sentence embeddings},
  year = {2021},
  note = {arXiv preprint}
}
""", ["C05"]),
    "06_out_of_order": (r"""\section{Introduction}
Augmentation helps [3]. Contrastive objectives help [1]. Sparse attention lowers cost [3].
""", BIB_GOOD, ["C07"]),
    "07_gap": (r"""\section{Introduction}
Contrastive objectives help [1]. Sparse attention lowers cost [3].
""", BIB_GOOD, ["C07"]),
}

# dedupe expectation per case: the group that must be merged (or None)
# expected merge groups (list of lists): only the preprint/published pair may merge
DEDUPE_EXPECT = {
    "05_duplicate_work": [["li2021", "li2021arxiv"]],
    "00_clean_key": [],
}


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


def main():
    if os.path.isdir(ROOT):
        shutil.rmtree(ROOT)
    for name, (tex, bib, codes) in CASES.items():
        d = os.path.join(ROOT, name)
        w(os.path.join(d, "main.tex"), tex)
        w(os.path.join(d, "refs.bib"), bib)
        w(os.path.join(d, "expected.json"),
          json.dumps({"codes": codes,
                      "expect_dedupe": DEDUPE_EXPECT.get(name)},
                     ensure_ascii=False, indent=2))
    print(f"cases: {len(CASES)}")


if __name__ == "__main__":
    main()
