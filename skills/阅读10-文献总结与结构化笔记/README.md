# product-arena-06-6d8cf72b — 阅读10｜文献总结与结构化笔记

参赛作品：`note-kit`，把一篇论文变成**骨架来自原文、每条笔记可回指原文**的结构化笔记。

## 为什么不用摘要模板

套模板的笔记有两个后患：骨架与论文自身的论证顺序脱节；结论找不到出处。
本 Skill 因此只做两件事，但都做成可验证的：

1. **骨架取自文档本身**：章节树直接读自论文的标题层级与页码，论文有 35 节，笔记就有 35 节，
   不套通用模板。
2. **每条笔记带可验证锚点**：`page + bbox + block_id + 节路径`。运行时会**回到该 block 重读文本**，
   用同一套归一化（换行合并、行末连字符处理）确认笔记内容确实在里面、页码也一致；
   验证不过的笔记会被列进 `verify.failures`，**不会**被当成可信笔记留下。

## 六类角色

| 角色 | 识别依据 |
|-|-|
| question | we ask / investigate / whether / ? |
| data | dataset、N examples、benchmark 名 |
| method | we propose / train / use、architecture、objective |
| finding | improve/achieve/reduce + 数字或百分比 |
| limitation | limitation / remains open / future work / cannot |
| condition | under the assumption / when / if |

一句话命中多个角色就分别记一条 —— 这是文本本身的样子，不是 bug。输出**每节 × 每角色**的计数矩阵，
哪一节缺哪个角色是数字，不是印象。

## 怎么跑

```bash
python3 scripts/note_kit.py notes --pdf paper.pdf --out work/
python3 examples/make_corpus.py   # 生成合成语料（含示例 PDF）
python3 src/reproduce.py --pdf <paper.pdf> --corpus examples/corpus_notes --out results
```

只依赖 PyMuPDF。输出 `notes.md`（骨架 + 笔记 + 角色矩阵）与 `result.json`。

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 输入 | 一篇真实的 16 页双栏论文（仅随包提供 4 页生成的示例 PDF；真实论文以 sha 记录在 run.log） |
| 骨架 | 35 节 |
| 笔记 | 143 条 |
| **锚点保真率** | 1.0（每条笔记都回到其 block 校验过） |
| 角色覆盖 | ['condition', 'data', 'finding', 'limitation', 'method', 'question'] |
| 缺角色 | 无 |
| 无笔记小节 | 10 |
| 角色检出（合成语料） | 1.0（4 例：完整、缺局限、缺数据、缺发现） |

## 已知限制

- 角色是**句式匹配**：没有比较动词或数字的「发现」不会被捕获，此时矩阵显示缺口，而不是编一条笔记。
- 锚点保真只证明「这段文字在该 block 里」，不证明它是该角色的最佳证据。
- 扫描件无文字层则无 block、无笔记，如实反映。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、角色定义、锚点校验、边界 |
| `scripts/note_kit.py` | 骨架 / 角色匹配 / 锚点校验 / 矩阵 |
| `scripts/pdf_layout_read.py` | 版面解析（分栏、阅读顺序、图注分离） |
| `examples/paper.pdf` | 4 节完整示例（生成的小论文，非正式案例） |
| `results/` | run.log、result.json、**notes.md** |
