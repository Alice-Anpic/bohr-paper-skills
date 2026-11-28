# product-arena-04-4b82ad21 — 写作08｜引言与相关工作写作

参赛作品：`related-work-synth`，一个**先把引用证据摆平，再谈分组与缺口**的 Agent Skill。

## 它治的是什么病

相关工作最常见的失败不是写不通顺，而是**逐篇摘要拼接**冒充综述：一句一篇、各说各的，
最后补一句「然而尚无工作……」就算研究缺口。这种段落过得了拼写检查，过不了审稿。

本 Skill 不替你写正文，它做三件事：

1. **证据绑定**：每条引用绑定到「它出现的那个句子」和「它所引工作的题名/年份/出处」，
   形成一张可核对的证据矩阵（哪篇被用在哪句、用来支撑什么）。
2. **路线分组（可解释、确定性）**：分组依据是**被引题名中至少被两篇共享的词**。
   每篇归入与它共享最多作品的那个路线，无共享词的进 `__ungrouped__` 而**不硬塞**。
   每个分组输出 `shared_words` 与成员题名 —— 为什么是两条路线一眼可见。
   同一份文献表，永远得到同一个分组。
3. **规则检查（6 条）**：RW01 空转铺垫无引用、RW02 一句一篇且比较句不足、RW03 缺口句前两句无引用、
   RW04 贡献句无图表章节锚点、RW05 存在多条路线却几乎没有比较句、RW06 全节零引用。

输出 `related_work_outline.md`：按路线列出的写作骨架 + 每条引用的落点，直接可拿来填句。

## 怎么跑

```bash
python3 scripts/related_synth.py matrix --section related.md --bib refs.bib --out matrix.json
python3 scripts/related_synth.py audit  --section related.md --bib refs.bib --out audit.json
python3 src/reproduce.py --section examples/related.md --bib examples/refs.bib \
        --corpus examples/corpus_related --out results
```

纯标准库；支持 `[12]`/`[3-5]` 数字式与 `\cite{...}` 键式引用。

## 数字式引用怎么映射到文献

数字式稿件没有键，唯一诚实的映射是**文献表顺序**：若文献表条目数 ≥ 最大引用编号，则第 n 条即第 n 号；
否则编号保持不透明（`ref-N`）并**不声称分组**，而不是硬猜。

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 语料 | 6 例（1 干净 + 5 例各注入 1 类缺陷） |
| 规则检出率 | 1.0（6/6） |
| 干净稿误报 | 0 |
| 分组准确率 | 1.0（该合并的合并、不同路线不合并） |
| 示例稿 | 6 句、4 句带引用、4 篇被引、2 条多篇路线 |

## 已知限制

- RW03 检查的是**缺口句前的引用邻接性**，不是逻辑蕴含：两句话引过文献 ≠ 缺口由它们推出。
- RW02 数的是句子形态，一篇本来就该逐篇综述的文章也会被提示。
- 分组依据题名共享词，若某条路线没有任何共享词，会被漏掉并归入 `__ungrouped__`。
- 「转述是否忠实于被引工作」需要被引论文正文，本工具只做绑定、分组与邻接判断。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、分组算法、检查表、边界 |
| `scripts/related_synth.py` | 证据矩阵 / 分组 / 检查 / 骨架生成 |
| `examples/related.md` · `examples/refs.bib` | 本次记录运行用的相关工作段与文献表 |
| `results/` | run.log、result.json、**related_work_outline.md** |
