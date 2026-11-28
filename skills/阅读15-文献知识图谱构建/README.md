# product-arena-10-760d1a0b — 阅读15｜文献知识图谱构建

参赛作品：`kg-kit`，把论文变成**可查询、可回原文**的小型知识图谱。

## 这题真正的失败模式

不是「抽不出边」，而是图谱**看起来对、其实错**：

| 失败 | 本 Skill 的对策 |
|-|-|
| 实体是从背景知识补的，论文里没有 | 只从正文出现过的字符串建节点，**不引入任何外部知识** |
| 同一实体的两种写法成了两个节点 | 建立 `全称 (缩写)` 别名表，缩写为规范 id |
| 缩写被错误合并到相近名字上 | **不按字符串相似度合并**；同一缩写有两种不同全称时记入 `conflicts` 而不合并 |
| 关系方向/限定条件丢失 | 谓词尾部按 `on/over/by/to` 拆成「宾语 + 限定语」，如 `accuracy` + `SST-2, 1.2%` |
| 边回不到原文 | 每条边带 `page + bbox + block_id + quote`，运行期做子串校验并核对页码 |

## 怎么跑

```bash
python3 scripts/kg_kit.py build --pdf paper.pdf --out work/ --query "BERT|improve|-"
python3 src/reproduce.py --pdf <paper.pdf> --corpus examples/corpus_kg --out results
```

输出 `results/kg.json`（图谱）与 `results/result.json`（含查询结果）。

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 节点 / 边 | 3 / 2 |
| 别名对 | 7 |
| 冲突（同缩写不同全称） | 1 |
| **边证据绑定率** | 1.0 |
| 查询 | 1/2 个查询命中并带回证据 |
| 合成语料三元组准确率 | 1.0（基础 / 缩写合并 / 防误合并 / 无关系 四种形态） |
| 合成语料节点与别名准确率 | 1.0 |

## 关键设计取舍

- **宁可少抽，不可造实体**：图谱可能比读者预期的更小，因为只有正文出现过的对象才成为节点。
- **别名只按定义合并**：`Generative Pre-trained Transformer (GPT)` 的展开里含 `Transformer`，
  但 GPT 与 Transformer 仍是两个节点 —— 这正是语料 `02_no_false_merge` 要测的。

## 已知限制

- 边来自**单一句式族 + 固定动词表**（improve/reduce/increase/outperform/achieve/degrade/require/enable），
  其它表述会漏，边数就是可见的信号。
- 限定语只拆一层（`on/over/by/to`），多层限定会被并进限定语字符串。
- 不判断断言是否成立。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、抽取规则、别名策略、指标、边界 |
| `scripts/kg_kit.py` | 别名表 / 三元组抽取 / 节点解析 / 证据校验 / 查询 |
| `scripts/pdf_layout_read.py` | 版面解析（分栏、阅读顺序） |
| `examples/make_corpus.py` | 生成 4 例合成语料（含 PDF） |
| `results/` | run.log、result.json、**kg.json** |
