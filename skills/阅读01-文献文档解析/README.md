# product-arena-08-3027d350 — 阅读01｜文献文档解析

参赛作品：`pdf-layout-reader`，一个把科研 PDF 还原成「版面忠实」结构化结果的 Agent Skill。

## 这是什么

输入一篇论文 PDF，输出一份 `result.json`：分栏正确的阅读顺序、章节层级、表格单元格结构、
公式重组、图注与示意图文字分离，以及**每条内容都带 page + bbox 定位**的可核验证据。
不含 OCR，不做猜测：读不出来的部分写进 `uncertainties`，不补白。

## 怎么跑

```bash
pip install pymupdf          # 唯一依赖
python3 src/reproduce.py --pdf <论文.pdf> --out results --pages 2-4
python3 scripts/verify_result.py --result results/result.json --pdf <论文.pdf>
```

评测环境中的标准调用（读取 `/input/case.json`、按 `output_contract` 映射、写 `/app/output`）：

```bash
python3 scripts/run_case.py --input /input --output /app/output
```

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | Skill 本体：触发条件、调用方式、输入输出约定、限制、失败处理 |
| `scripts/pdf_layout_read.py` | 解析器核心（分栏、章节、表格、公式、证据） |
| `scripts/run_case.py` | 评测用例驱动：发现 PDF、按 output_contract 映射、落盘 |
| `scripts/verify_result.py` | 自检：bbox 合法、order 稠密、引用一致、页数与字数交叉核对 |
| `references/method.md` | 算法说明与已知上限 |
| `examples/` | 最小调用示例（输出标注为示例） |
| `results/run.log` | 本次真实运行日志（含输入 sha256） |
| `characterization.json` | 实测指标与失败模式，每项都指向证据文件 |

## 实测（见 characterization.json）

213 个 block、12 个章节、4 张表、11 个公式；
文本覆盖率 0.9771；可定位率 1.0000；多栏顺序准确率 1.0。

## 已知限制

扫描件或无文字层页面不做 OCR，直接如实标注；TeX 扩展字体中无 Unicode 映射的符号以
`〈U+XXXX〉` 占位；booktabs 无竖线表格依赖对齐推断单元格，弱路径由 `method` 字段暴露。
