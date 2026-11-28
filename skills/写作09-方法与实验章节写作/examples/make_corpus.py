"""Generate a labelled corpus for methods-audit: config + log + section, one injected defect each."""
from __future__ import annotations

import json
import os
import shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus_methods")

CONFIG = """{
  "seed": 42,
  "lr": 2e-05,
  "batch_size": 32,
  "epochs": 10,
  "warmup_steps": 500,
  "dropout": 0.1
}
"""

LOG = """run 1 | seed=42 | lr=2e-05 | batch=32 | acc=0.901
run 2 | seed=43 | lr=2e-05 | batch=32 | acc=0.905
run 3 | seed=44 | lr=2e-05 | batch=32 | acc=0.899
"""

CLEAN = """We train on the SST-2 dataset with a 80/10/10 train/dev/test split. The model is a PyTorch Transformers encoder trained on 8 GPUs for 10 epochs with batch size 32 and learning rate 2e-05, warmup 500 steps and dropout 0.1. We set the random seed to 42 and run the script train.py. We report accuracy averaged over 3 runs. A limitation is that throughput degrades when sequences exceed 512 tokens.
"""

CASES = {
    "00_clean": (CLEAN, CONFIG, LOG, []),
    "01_value_mismatch": (CLEAN.replace("batch size 32", "batch size 64"), CONFIG, LOG, ["M01"]),
    "02_unsourced_number": (
        CLEAN.replace("learning rate 2e-05", "learning rate 1e-04")
             .replace("warmup 500 steps", "warmup 500 steps"), CONFIG, LOG, ["M01"]),
    "03_missing_item": (
        CLEAN.replace("We set the random seed to 42 and run the script train.py. ", ""),
        CONFIG, LOG, ["M04"]),
    "04_runs_mismatch": (CLEAN.replace("averaged over 3 runs", "averaged over 5 runs"),
                         CONFIG, LOG, ["M06"]),
    "05_limitation_generic": (
        CLEAN.replace("A limitation is that throughput degrades when sequences exceed 512 tokens.",
                      "A limitation is that further research is needed."),
        CONFIG, LOG, ["M05"]),
    "07_unsourced_only": (
        CLEAN.replace("We report accuracy averaged over", "We apply weight decay 0.01. "
                      "We report accuracy averaged over"),
        CONFIG, LOG, ["M02"]),
    "06_config_unmentioned": (
        CLEAN.replace(" and dropout 0.1", ""), CONFIG, LOG, ["M03"]),
}


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


def main():
    if os.path.isdir(ROOT):
        shutil.rmtree(ROOT)
    for name, (section, cfg, log, codes) in CASES.items():
        d = os.path.join(ROOT, name)
        w(os.path.join(d, "methods.md"), section + "\n")
        w(os.path.join(d, "config.json"), cfg)
        w(os.path.join(d, "run.log"), log)
        w(os.path.join(d, "expected.json"), json.dumps({"codes": codes}, ensure_ascii=False, indent=2))
    print(f"cases: {len(CASES)}")


if __name__ == "__main__":
    main()
