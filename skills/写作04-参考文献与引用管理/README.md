# product-arena-03-429cc14d — 写作04｜参考文献与引用管理

参赛作品：`cite-audit`，一个把「引用改完还能对齐」变成可检查动作的 Agent Skill。

## 为什么需要它

增删、调序引用之后最容易出的事不是语法错，而是内部不一致：编号出现空洞、正文编号与文末列表错位、
同一篇文献以「预印本 + 正式版」两条记录重复出现、某条引用指向不存在的条目。这些用拼写检查发现不了。

本 Skill 做四件事：

1. **一致性检查（9 类）**：C01 引用无条目 / 数字越界、C02 条目未被引用、C03 重复键、
   C04 必填字段缺失、C05 同一文献两条记录、C07 编号非首次出现顺序或有空号、
   C08 引用挂在过短收尾句上、C09 有数字断言但同句无引用
2. **重复记录判定（带证据）**：相同 DOI、或规范化题名相似度 ≥0.90、或 ≥0.75 且第一作者与年份相同。
   规范化会折叠大小写、标点、全半角与多余空格，所以英文题名与中文题名的排版差异不会被当成两篇。
   合并建议优先保留带 DOI、字段最全的那条记录。
3. **重排编号**：按首次出现顺序重写所有数字引用（含 `[3-5]` 区间与 `[2,5]` 多号），
   输出**可直接编辑的 `main.renumbered.tex`**，并给出 old→new 映射与位移清单。
4. **改后复核**：对重排后的稿件再跑一次检查，结论以「重排后」为准，而不是以原稿为准。

## 怎么跑

```bash
python3 scripts/cite_audit.py audit    --tex main.tex --bib refs.bib --out audit.json
python3 scripts/cite_audit.py renumber --tex main.tex --bib refs.bib --out main.renumbered.tex
python3 src/reproduce.py --tex examples/paper/main.tex --bib examples/paper/refs.bib \
        --corpus examples/corpus_cite --out results
```

纯标准库，无网络。

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 语料 | 9 例（2 干净 + 7 例各注入 1 类缺陷） |
| 规则检出率 | 1.0（7/7） |
| 干净稿误报 | 0 |
| 去重准确率 | 1.0（预印本/正式版该合并，不该合并的两条不能动） |
| 重排后编号连续率 | 1.0 |
| 示例稿重排 | 移动 3 处，重排后编号 [1, 2, 3]，连续=True |

## 已知限制

- 「这条引用是否真的支撑这句话」需要被引论文的正文内容，本工具**只检查位置、编号与元数据**，
  这一条写进 `result.json` 的 `uncertainties`，不冒充做过主题匹配。
- `success` 表示「重排后不存在所列缺陷」，不等于「每条引用都恰到好处」。
- 混合使用 key 式与数字式引用时，只重写数字式；两者分别统计。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、检查表、去重判据、重排语义、边界 |
| `scripts/cite_audit.py` | 解析 / 检查 / 去重 / 重排 |
| `examples/paper/` | 本次记录运行用的稿件与参考文献（编号故意乱序） |
| `examples/make_corpus.py` | 生成带标注的故障语料 |
| `results/` | run.log、result.json、**main.renumbered.tex** |
