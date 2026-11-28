#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""methods-audit: cross-check a methods section against its config and run log.

Subcommands
    check    value-by-value comparison + completeness + reproducibility checklist
    report   same, plus a Markdown checklist deliverable

The section is treated as a *claim set* about a run; the config and the log are the ground truth.
Three failures are separated on purpose:
  M01 the section states a value the configuration does not have (wrong or invented),
  M02 the section states a number that nothing in the material supports,
  M03 the configuration has a value the section never mentions (incomplete, not wrong).
Conflating those three is why "the methods section looks fine" and "the experiment cannot be
reproduced" coexist.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "methods-audit/result/v1"
VERSION = "1.0.0"

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[\u4e00-\u9fff])")
NUM = re.compile(r"(?<![A-Za-z])(\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)")

# parameter synonyms: natural-language phrasing -> config key
SYNONYMS = {
    "batch_size": [r"batch\s*size", r"mini-?batch", r"\bbs\b"],
    "lr": [r"learning\s*rate", r"\blr\b"],
    "epochs": [r"\bepochs?\b"],
    "seed": [r"random\s*seed", r"\bseeds?\b"],
    "warmup_steps": [r"warm-?up(?:\s*steps)?"],
    "dropout": [r"dropout"],
    "max_len": [r"max(?:imum)?\s*(?:sequence\s*)?length", r"max_len"],
    "num_gpus": [r"\bGPUs?\b"],
    "grad_accum": [r"gradient\s*accumulation", r"accumulation\s*steps"],
    "weight_decay": [r"weight\s*decay"],
}

CHECKLIST = {
    "dataset": (r"\b(?:dataset|corpus|benchmark)\b", "name the dataset"),
    "split": (r"\b(?:train(?:ing)?/?(?:dev|validation|test)|split|held-?out)\b", "state the split"),
    "hardware": (r"\b(?:GPUs?|TPUs?|A100s?|V100s?|CPUs?|memory|GB)\b", "state the hardware"),
    "framework": (r"\b(?:PyTorch|TensorFlow|JAX|Transformers|CUDA|version)\b", "state the framework and version"),
    "seed": (r"\b(?:seed|deterministic)\b", "state the random seed"),
    "command": (r"\b(?:command|script|we run|invoked|python\s)", "give the command or script"),
    "metric": (r"\b(?:accuracy|F1|BLEU|RMSE|AUC|perplexity|score)\b", "name the metric"),
    "runs": (r"\b(?:\d+\s+(?:runs?|repetitions?|seeds?)|averaged over)\b", "state how many runs"),
}

# how many repetitions the section claims, stated as "N runs" / "N seeds" / "averaged over N runs"
RUN_COUNT = re.compile(r"\b(\d+)\s*(?:runs?|repetitions?|seeds?)\b", re.I)

GENERIC_LIMIT = re.compile(r"\b(?:future work|may not generalise|may not generalize|"
                           r"further research|more work is needed|could be improved)\b", re.I)
CONCRETE_CONDITION = re.compile(r"\b(?:when|if|under|beyond|longer than|fewer than|larger than|"
                                r"smaller than|on datasets|for sequences|OOM|out of memory|"
                                r"fails|degrades)\b|当|若|在.{0,8}时", re.I)


def read(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def sentences(text):
    out = []
    for chunk in re.split(r"\n\s*\n", text):
        for s in SENT_SPLIT.split(chunk.strip()):
            s = s.strip()
            if s:
                out.append(s)
    return out


def parse_config(path):
    """JSON or flat 'key: value' YAML; returns {key: (value, line)}."""
    if not path or not os.path.isfile(path):
        return {}
    text = read(path)
    cfg = {}
    try:
        obj = json.loads(text)
        def walk(o, prefix=""):
            for k, v in (o.items() if isinstance(o, dict) else []):
                key = f"{prefix}{k}"
                if isinstance(v, dict):
                    walk(v, key + ".")
                else:
                    cfg[key.lower()] = (v, None)
        walk(obj)
        return cfg
    except Exception:
        pass
    for i, line in enumerate(text.split("\n"), 1):
        m = re.match(r"\s*([A-Za-z_][\w.-]*)\s*:\s*(.+?)\s*(?:#.*)?$", line)
        if m:
            val = m.group(2).strip().strip("\"'")
            cfg[m.group(1).lower()] = (val, i)
    return cfg


def parse_log(path):
    """key=value pairs and the number of run rows."""
    if not path or not os.path.isfile(path):
        return {}, 0, 0
    text = read(path)
    pairs, runs, lines = {}, 0, text.split("\n")
    for i, line in enumerate(lines, 1):
        if re.search(r"\b(?:run|seed|epoch)\b.*\d", line, re.I):
            runs += 1
        for k, v in re.findall(r"([A-Za-z_][\w.-]*)\s*[=:]\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", line):
            pairs.setdefault(k.lower(), (v, i))
    return pairs, runs, len(lines)


def to_num(v):
    if isinstance(v, (int, float)):
        return float(v)
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*$", str(v))
    return float(m.group(1)) if m else None


def find_mentions(section, key):
    """Every place the section states this parameter, with the number it states.

    The number can sit on either side — '10 epochs' but 'batch size 32' — so both windows are
    searched and the *nearest* number wins. Reading only forward turned 'for 10 epochs with batch
    size 32' into 'epochs = 32', which is exactly the kind of silent mismatch this tool exists for.
    """
    out = []
    pats = SYNONYMS.get(key, [re.escape(key.replace("_", " "))])
    for s_i, sent in enumerate(section):
        for p in pats:
            for m in re.finditer(p, sent, re.I):
                best, best_d = None, 10 ** 6
                before = sent[max(0, m.start() - 24):m.start()]
                after = sent[m.end():m.end() + 20]
                for mm in NUM.finditer(before):
                    gap = before[mm.end():]
                    # a comma between the number and the parameter means the number belongs to
                    # the previous clause ("lr 2e-05, warmup 500 steps" must not read 2e-05)
                    penalty = 6 if "," in gap else 0
                    d = (m.start() - (max(0, m.start() - 24) + mm.end())) + penalty
                    if d < best_d:
                        best, best_d = mm.group(1), d
                for mm in NUM.finditer(after):
                    gap = after[:mm.start()]
                    penalty = 6 if "," in gap else 0
                    d = mm.start() + 1 + penalty
                    if d < best_d:
                        best, best_d = mm.group(1), d
                out.append({"sentence": s_i, "value": to_num(best) if best else None,
                            "raw": sent})
    return out


def check(section_text, cfg, log_pairs, log_runs):
    section = sentences(section_text)
    findings = []
    compared = []

    for key, (cval, cline) in sorted(cfg.items()):
        base = key.split(".")[-1]
        if base not in SYNONYMS:
            continue
        mentioned = find_mentions(section, base)
        cnum = to_num(cval)
        if not mentioned:
            findings.append({"code": "M03", "severity": "warning", "parameter": key,
                             "message": f"config sets {key}={cval} but the section never mentions it",
                             "evidence": f"{key}={cval} (config line {cline})",
                             "action": "state the value, or drop it from the config description"})
            compared.append({"parameter": key, "config": cval, "section": None, "status": "unmentioned"})
            continue
        stated = [m for m in mentioned if m["value"] is not None]
        if not stated:
            compared.append({"parameter": key, "config": cval, "section": "text-only",
                             "status": "no number stated"})
            continue
        ok = any(cnum is not None and abs(m["value"] - cnum) <= max(1e-9, abs(cnum) * 1e-6)
                 for m in stated)
        compared.append({"parameter": key, "config": cval,
                         "section": [m["value"] for m in stated],
                         "status": "match" if ok else "MISMATCH"})
        if not ok:
            findings.append({"code": "M01", "severity": "error", "parameter": key,
                             "message": f"section states {[m['value'] for m in stated]} for {key} "
                                        f"but the config says {cval}",
                             "evidence": stated[0]["raw"][:160],
                             "action": "use the configured value, or update the config and rerun"})

    # M02 numbers that no material supports
    supported = {to_num(v) for v, _ in list(cfg.values())}
    supported |= {to_num(v) for v, _ in log_pairs.values()}
    supported.discard(None)
    for s_i, sent in enumerate(section):
        for key in SYNONYMS:
            if not re.search("|".join(SYNONYMS[key]), sent, re.I):
                continue
            for m in NUM.finditer(sent):
                val = to_num(m.group(1))
                if val is None:
                    continue
                if key not in [k.split(".")[-1] for k in cfg] and not any(
                        abs(val - s) <= 1e-9 for s in supported):
                    findings.append({"code": "M02", "severity": "warning", "parameter": key,
                                     "message": f"sentence states {m.group(1)} for {key}, which the "
                                                f"config and log do not contain",
                                     "evidence": sent[:160],
                                     "action": "quote the source of this number, or remove it"})
                    break
            break

    # M04 reproducibility checklist
    joined = " ".join(section)
    missing = [name for name, (pat, _hint) in CHECKLIST.items() if not re.search(pat, joined, re.I)]
    for name in missing:
        findings.append({"code": "M04", "severity": "warning", "parameter": name,
                         "message": f"reproducibility item missing: {name} — "
                                    f"{CHECKLIST[name][1]}",
                         "evidence": "absent from the whole section",
                         "action": f"add the {name} so another group can rerun this"})

    # M05 limitations that name no failure scenario
    for s_i, sent in enumerate(section):
        if re.search(r"\blimitation|未来工作|局限", sent, re.I) or GENERIC_LIMIT.search(sent):
            if not CONCRETE_CONDITION.search(sent):
                findings.append({"code": "M05", "severity": "warning", "parameter": "limitation",
                                 "message": "limitation statement names no failure scenario",
                                 "evidence": sent[:160],
                                 "action": "state the concrete condition where this breaks "
                                           "(dataset size, sequence length, domain, memory)"})

    # M06 run count: what the section claims vs how many run rows the log actually has
    stated_runs = [int(m.group(1)) for m in RUN_COUNT.finditer(joined)]
    if log_runs and stated_runs:
        if max(stated_runs) != log_runs:
            findings.append({"code": "M06", "severity": "error", "parameter": "runs",
                             "message": f"section claims {max(stated_runs)} runs but the log has "
                                        f"{log_runs} run rows",
                             "evidence": f"section values {stated_runs}, log rows {log_runs}",
                             "action": "state the true repetition count; it drives the error bars"})

    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    return {
        "findings": findings,
        "comparison": compared,
        "summary": {"errors": errors, "warnings": warnings,
                    "parameters_compared": len(compared),
                    "checklist_missing": missing,
                    "log_runs": log_runs,
                    "config_keys": len(cfg),
                    "by_code": {c: sum(1 for f in findings if f["code"] == c)
                                for c in sorted({f["code"] for f in findings})}},
    }


def checklist_md(result, cfg, log_pairs):
    lines = ["# Methods reproducibility checklist", "",
             "Generated from the section text, the config and the run log.", "",
             "| item | state | source |", "|-|-|-|"]
    missing = set(result["summary"]["checklist_missing"])
    for name, (pat, hint) in CHECKLIST.items():
        state = "MISSING" if name in missing else "present"
        lines.append(f"| {name} | {state} | {hint} |")
    lines += ["", "## Parameter comparison", "", "| parameter | config | section | status |",
              "|-|-|-|-|"]
    for c in result["comparison"]:
        lines.append(f'| {c["parameter"]} | {c["config"]} | {c["section"]} | {c["status"]} |')
    lines += ["", "## Findings", ""]
    for f in result["findings"]:
        lines.append(f'- [{f["code"]}] {f["message"]}')
    if not result["findings"]:
        lines.append("- none")
    lines += ["", "## Values seen in the run log", ""]
    for k, (v, ln) in sorted(log_pairs.items()):
        lines.append(f"- `{k}` = {v} (log line {ln})")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "report"])
    ap.add_argument("--section", required=True)
    ap.add_argument("--config", default=None)
    ap.add_argument("--log", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    section_text = read(a.section)
    cfg = parse_config(a.config)
    log_pairs, log_runs, log_lines = parse_log(a.log)
    rep = check(section_text, cfg, log_pairs, log_runs)
    payload = {
        "schema": SCHEMA, "skill": {"name": "methods-audit", "version": VERSION},
        "case_id": os.path.splitext(os.path.basename(a.section))[0],
        "section": os.path.basename(a.section),
        "config": os.path.basename(a.config) if a.config else None,
        "log": os.path.basename(a.log) if a.log else None,
        **rep,
        "status": "success" if rep["summary"]["errors"] == 0 else "partial",
        "uncertainties": [
            {"kind": "config_is_ground_truth",
             "detail": "the audit assumes the committed config is the one that produced the numbers; "
                       "if the run used different overrides, a 'mismatch' may be a stale config, and "
                       "the finding points at both values so that can be checked"},
        ],
    }
    if a.cmd == "report" and a.out.endswith(".md"):
        open(a.out, "w", encoding="utf-8").write(checklist_md(rep, cfg, log_pairs) + "\n")
        print(json.dumps({"checklist": a.out, "errors": rep["summary"]["errors"],
                          "warnings": rep["summary"]["warnings"]}, ensure_ascii=False))
        return 0
    json.dump(payload, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(payload["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
