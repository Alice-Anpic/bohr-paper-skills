# product-arena-02-7051d92d — 写作02｜学术语言潦色

参赛作品：`polish-audit`，一个**润色可复核**的 Agent Skill：改语言，但用机器证明没改事实。

## 为什么需要它

润色最容易在「读起来更顺」的同时把事实改掉：`3.2%` 变 `3.5%`、`may` 变 `will`、`[12]` 消失、
`Table 2` 漂成 `Table 3`。润色工具通常只保证「通顺」，不保证「等价」。

本 Skill 做两件事：

1. **审稿**（8 条规则，给行号 + 原文证据 + 处理建议）
   PL01 超长句 / PL02 多余空格与标点前空格 / PL03 重复词 / PL04 术语拼写不一致 /
   PL05 缩写未定义 / PL06 同一句混用强弱断言 / PL07 性能数字无出处 / PL08 句首悬空 This
2. **改后对账**（逐句对齐 + 7 类事实漂移）
   FD01 数字变化 / FD02 引用增删 / FD03 断言加强 / FD04 断言减弱 /
   FD05 否定翻转 / FD06 单位或百分号丢失 / FD07 图表交叉引用漂移

关键实现细节：比较数字前先剥掉「引用括号、`Table N`、单位后缀」，否则 `[12]` 消失会被误报成
「数字变了」，真正的数值篡改就被噪声淹没。

## 怎么跑

```bash
python3 scripts/polish_audit.py audit --before draft.md --out audit.json
python3 scripts/polish_audit.py diff  --before draft.md --after polished.md --out diff.json
python3 scripts/polish_audit.py report --before draft.md --after polished.md --out report.json

# 复现本次记录运行（含语料打分）
python3 examples/make_corpus.py
python3 src/reproduce.py --draft examples/draft.md --polished examples/polished.md \
        --corpus examples/corpus --out results
```

纯标准库，无网络、无模型调用。

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 规则语料 | 9 例（1 干净 + 8 例各注入 1 个缺陷） |
| 规则检出率 | 1.0（8/8） |
| 干净稿误报 | 0 |
| 漂移语料 | 6 对（含 1 对「只改措辞、不动事实」） |
| 漂移检出率 | 1.0（6/6） |
| 无漂移对照误报 | 0 |
| 示例稿润色后 | 1 处错误 → 0 处；改动 2 处，事实漂移 0 |

## 已知限制

- 8 条规则之外的缺陷不会报；**「审稿干净」不等于「文笔好」**，这一点写进 `uncertainties`。
- 漂移检测只覆盖数字/引用/强弱断言/否定/单位/交叉引用；把句子重组但仍保持这些要素的改写，
  可能仍改变了含义 —— 这是工具边界，不是承诺之外的疏漏。
- 结论以**润色后**文本的审稿结果为准（`audit_after`），不是以草稿为准。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、规则表、漂移类型、边界、失败处理 |
| `scripts/polish_audit.py` | 审稿 / 对账 / 报告 |
| `examples/draft.md` · `examples/polished.md` | 一组真实润色示例（标记为示例） |
| `examples/make_corpus.py` | 生成带标注的规则与漂移语料 |
| `results/` | 运行日志与 result.json（含语料打分、逐条改动、漂移明细） |
