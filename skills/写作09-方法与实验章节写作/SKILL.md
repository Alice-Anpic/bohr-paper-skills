---
name: methods-audit
description: >
  Cross-check a methods/experiments section against the config and run log it claims to describe.
  States each parameter with its source value, reports where the text disagrees with the config
  (M01), where the text states a number nothing supports (M02), where the config has a value the text
  never mentions (M03), which reproducibility items are missing (dataset, split, hardware, framework,
  seed, command, metric, runs — M04), limitations that name no failure scenario (M05), and a claimed
  repetition count that contradicts the log (M06). Emits a Markdown reproducibility checklist. Use
  when a methods section must be complete, accurate and rerunnable.
version: 1.0.0
license: MIT
---

# methods-audit

"Complete" and "accurate" are different failures, and mixing them is why a methods section can look
finished while the experiment is unreproducible. This skill keeps them apart: a value the text states
that the config does not have is a **wrong** value (M01); a number nothing supports is **unsourced**
(M02); a config value the text never mentions is **incomplete** (M03). Each has its own fix.

## When to use

- Writing or revising a methods / experimental setup section.
- A reviewer asked for "enough detail to reproduce" and you need the gap list, not a rewrite.
- Numbers in the text may have drifted from the config after a re-run.
- You need a checklist artefact that a reader can follow.

Not for: judging whether the experimental design is sound, or whether the numbers are plausible.

## Invocation

```bash
python3 scripts/methods_audit.py check  --section methods.md --config config.json \
        --log run.log --out check.json
python3 scripts/methods_audit.py report --section methods.md --config config.json \
        --log run.log --out checklist.md
python3 src/reproduce.py --section examples/methods.md --config examples/config.json \
        --log examples/run.log --corpus corpus --out results
```

Standard library only. Config may be JSON or flat `key: value` YAML; the log is scanned for
`key=value` pairs and for run rows.

## Checks

| code | meaning | severity |
|-|-|-|
| M01 | text states X for a parameter whose config value is Y | error |
| M02 | text states a number that neither config nor log contains | warning |
| M03 | config value never mentioned in the section | warning |
| M04 | reproducibility item missing: dataset / split / hardware / framework / seed / command / metric / runs | warning |
| M05 | limitation names no concrete failure scenario | warning |
| M06 | claimed repetition count contradicts the number of run rows in the log | error |

## Why value binding is the hard part

A parameter's number can sit on either side of the word: `10 epochs` (before) but `batch size 32`
(after). A forward-only search turns `for 10 epochs with batch size 32` into `epochs = 32` — a
fabricated mismatch. Both windows are searched, the closer number wins, and a comma between the
number and the parameter disqualifies it (`lr 2e-05, warmup 500 steps` must not read 2e-05 as the
warmup). Numbers are compared as floats, so `2e-5` and `2e-05` are the same value.

Natural-language phrasing is mapped to config keys through an explicit synonym table (batch size /
mini-batch → `batch_size`, learning rate / lr → `lr`, …). A parameter outside that table is not
compared, and the run says so instead of silently passing it.

## Honest boundary

The audit assumes the committed config is what produced the numbers. If the run used overrides, an
M01 may actually be a **stale config** — that is why every finding prints both values, so a human can
tell which side is wrong. It also cannot judge whether the design is adequate, or whether a value is
scientifically sensible.

## Failure handling

| symptom | response |
|-|-|
| no config | M03/M01 cannot run; the report says config is absent rather than reporting a clean bill |
| no log | M06 is skipped and `runs` is reported as unverifiable |
| parameter not in the synonym table | not compared; listed under `parameters_compared` only when matched |
| run row count is ambiguous | only lines containing run/seed/epoch plus a digit are counted, and the count is printed |

## Minimal example (illustrative)

Section: `... batch size 32 and learning rate 2e-05, warmup 500 steps ...`
Config: `{"batch_size": 32, "lr": 2e-05, "warmup_steps": 500}`
→ `batch_size match`, `lr match`, `warmup_steps match`; checklist marks `seed` MISSING if the
sentence about seeds was removed. See `examples/` — the section, config and log used for the recorded
run are shipped, and the checklist is `results/methods_checklist.md`.
