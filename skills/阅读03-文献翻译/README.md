# product-arena-01-5a9928c1 — 阅读03｜文献翻译

参赛作品：`translate-kit`，一个把科研 PDF 翻译成**可核验的段落级双语对照**的 Agent Skill。

## 这是什么

它不是把整篇文本丢给模型的包装器，而是把翻译拆成可检查的结构：

- **分段**：按版面切段（先分栏、再分段），每段带 `seg_id` + `page` + `bbox`；
  跨页/跨栏被拆开的段落会拼回来并标记 `spans_pages`；示意图里的 `E_{1}`、`[SEP]`
  这类标签会被判定为非散文并剔除，计入 `dropped_fragments`。
- **术语锁定**：抽出候选术语表，人工/Agent 填写译名并标 `locked=1`，之后**全文强制生效**，
  不一致会逐段报出，而不是靠提示词自觉。
- **译后核验**：逐段核对数字、单位、代表性符号、文献引用、公式编号、锁定术语、长度比例；
  结果分为 `issues[]`（机器判定有问题）与 `review_list[]`（需人工确认）。
- **自证核验器**：`selftest` 会往译文副本里注入「丢数字 / 丢引用 / 换术语」三类故障，
  报告核验器抓到多少 —— 核验器抓不到东西，就证明不了任何事。

## 怎么跑

```bash
pip install pymupdf
python3 src/reproduce.py --pdf <论文.pdf> --out results --pages 1-3 \
        --glossary inputs/glossary.csv --translations inputs/translations.jsonl
```

分步调用的完整说明见 `SKILL.md`；数据契约见 `references/contract.md`。

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 分段 | 15 段（其中 13 段可译，2 段为元数据不译） |
| 覆盖率 | 1.0 |
| 数字保留 | 76 / 76（丢失 0） |
| 引用保留 | 丢失 0 |
| 术语一致率 | 1.0（锁定 14 条） |
| 核验器检出率 | 数字 1.0 · 引用 1.0 · 术语 1.0 |
| 剔除碎片 | 37 个（示意图标签、上标残片） |
| 跨页/跨栏续段 | 7 处 |

## 已知限制

- 分段与核验是确定性的；**翻译本身由 Agent 完成**，核验只能证明「数字/引用/符号/术语没走样」，
  不能证明译文通顺或译法最优 —— 这一条写进了 `result.json` 的 `uncertainties`。
- 连字符歧义（`representa-/tion`）：只有拼合后的词在全文中出现过才合并，否则保留连字符，
  不靠猜测造词。
- 扫描件无文字层：直接标注，不做 OCR。
- 作者块与脚注 URL 不翻译，原样保留并排除在覆盖率之外。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、调用方式、核验口径、限制、失败处理 |
| `scripts/translate_kit.py` | 分段 / 术语表 / 核验 / 自测 / 组装 |
| `scripts/pdf_layout_read.py` | 版面解析（分栏、阅读顺序、图注分离） |
| `references/contract.md` | 三个数据文件的字段与译写规则 |
| `inputs/glossary.csv` | 本次运行的锁定术语表 |
| `inputs/translations.jsonl` | 本次运行的译文（Agent 产出，作为证据保留） |
| `results/` | 运行日志、result.json、bilingual.md、verify.json、selftest.json |
