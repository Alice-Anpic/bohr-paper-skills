# product-arena-07-865de7e4 — 写作13｜LaTeX 写作与编译

参赛作品：`latex-doctor`，一个**从源码定位 LaTeX 编译错误根因、并驱动多遍编译**的 Agent Skill。

## 为什么不是直接读报错

TeX 在第一个致命错误处停下，报错行号常常是**症状**：第 12 行少一个花括号，报错出现在第 87 行
（`Missing $ inserted`）。所以本 Skill 把「源码上可判定的事」先做完，再进编译：

- 括号配平（区分 `\{` 与注释）、环境开始/结束配对与嵌套、交叉环境、未闭合环境
- `$`/`$$`/`\[`/`\(` 数学定界符配对
- `\ref` 指向的 `\label` 是否存在、`\label` 是否重复
- `\cite` 的 key 是否在 `.bib` 里、哪些 `.bib` 条目从未被引用
- `\usepackage` 是否误放在 `\begin{document}` 之后
- `tabular` 列声明与实际 `&` 单元格数是否一致
- `\includegraphics` 目标文件是否存在
- CJK 正文是否加载了 `ctex`/`xeCJK` 一类宏包
- 片段文件（无 `\documentclass`）、缺 `\end{document}`

每条给出 `file:line:col` + `root_cause` + `fix`，并输出 `fix_order`：按因果深度排序
（括号 → 环境 → 数学 → 导言区 → 表格/图 → 引用），修第一条通常消掉后面一串报错。

## 编译层

`build` 自动选引擎（latexmk → pdflatex → xelatex → lualatex），按传参轮次执行，解析 `.log`
得到错误（文件/行/片段）与告警，检测是否收敛（无错误且无 `Rerun to get cross-references right`）。
**若本机没有 TeX 引擎，返回 `status: "unavailable"` 并写明原因，绝不假装产出过 PDF。**

## 怎么跑

```bash
python3 scripts/latex_doctor.py scan   --project ./paper --out scan.json
python3 scripts/latex_doctor.py build  --project ./paper --main main.tex --passes 3
python3 scripts/latex_doctor.py report --project ./paper --out report.json

# 复现本次记录运行（含故障语料打分）
python3 examples/make_corpus.py            # 生成 13 例带标注的故障语料
python3 src/reproduce.py --project examples/paper --corpus examples/corpus --out results
```

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 故障语料 | 13 例（1 例干净 + 12 例各注入 1 个已知缺陷） |
| 检出率（recall） | 1.0（12/12） |
| 干净工程误报 | 0 |
| 本机编译 | unavailable（无 TeX 引擎，如实标注，未声称编译产物） |
| 诊断规则 | 0 条，全部按 `file:line:col` 定位 |

## 已知限制

- 静态层只覆盖上述 15 类缺陷；**其余缺陷不会假称「文档正确」**，只会报
  「未发现阻断性缺陷」，编译层才是最终判据。两层结论分开报告。
- 本机无 TeX 引擎，因此**编译层未经真机验证**；这一点写进 `result.json` 的 `uncertainties`，
  而不是含糊带过。
- 宏展开层面的错误（宏是否展开成合法排版）静态层无法判定。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、诊断规则表、编译流程、限制、失败处理 |
| `scripts/latex_doctor.py` | 扫描 / 编译 / 报告 |
| `examples/make_corpus.py` | 生成带标注的故障语料（13 例） |
| `examples/paper/` | 一个干净可编译的最小工程 |
| `results/` | 运行日志、result.json（含语料打分与逐条诊断） |
