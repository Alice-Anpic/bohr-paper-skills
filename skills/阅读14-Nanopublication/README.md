# product-arena-09-0e8befd4 — 阅读14｜Nanopublication

参赛作品：`nanopub-kit`，把论文结论拆成**可判真假的原子断言**，每条挂最小证据片段，并导出为下游可直接解析的结构。

## 四件事都做成可检查的

| 要求 | 做法 |
|-|-|
| **拆得细** | 结论句按分号与并列连词确定性拆分，每个断言的 `split_how` 记录拆分依据；同一句里的两个结果不会挤成一条 |
| **对得上** | 每条断言带 `page + bbox + block_id + section + quote`，运行时**回到该 block 用子串校验**，并核对页码 |
| **追得回** | `provenance` 携带论文 sha256、标题、作者、年份、页数、工具名与版本，随每条断言一起导出 |
| **读得懂** | 导出为 `nanopub.json`，并用 Skill 自带的 `references/nanopub-schema.json` **校验自身输出**；另出 `nanopub.trig` 供 RDF 工具读取 |

## 拆分规则（确定性）

1. 分号必然拆（`semicolon`）
2. `and / whereas / while / but` 仅当**两侧都含动词或数字且长度 ≥15** 时拆（`coordination`）
3. 其余保持整句（`whole`）

拆完按规范化文本去重，避免同一断言重复计数。

## 怎么跑

```bash
python3 scripts/nanopub_kit.py build --pdf paper.pdf --out work/ --title "..." --authors "..." --year 2021
python3 src/reproduce.py --pdf <paper.pdf> --corpus examples/corpus_nanopub --out results
```

输出 `results/nanopub.json`、`results/nanopub.trig`、`results/result.json`。

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 原子断言 | 25 条（其中 6 条由拆分产生） |
| **证据绑定率** | 1.0（每条都回 block 校验并核对页码） |
| schema 校验 | 0 处错误 |
| provenance 字段 | 7 个 |
| 合成语料断言数准确性 | 1.0（单句/双从句/分号/无结论 四种形态） |
| 语料 schema 通过 | 3/4 |

## 已知限制

- 原子性是**句法层面**的：分号与并列连词能识别，语义复合但写成一个从句的断言不会拆。
- 证据片段以**句法从句**为粒度，不是短语级最小片段。
- 只证明断言锚定在原文，不证明断言为真。
- 无结论句的论文会得到 0 条断言，这会触发 schema 的 `minItems: 1`，如实报为 `partial`。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、拆分规则、schema、指标、边界 |
| `scripts/nanopub_kit.py` | 结论抽取 / 原子拆分 / 证据校验 / schema 校验 / TriG 导出 |
| `scripts/pdf_layout_read.py` | 版面解析（分栏、阅读顺序） |
| `references/nanopub-schema.json` | 导出结构的 JSON Schema |
| `examples/make_corpus.py` | 生成 4 例合成语料（含 PDF） |
| `results/` | run.log、result.json、**nanopub.json**、**nanopub.trig** |
