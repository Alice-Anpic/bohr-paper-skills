# product-arena-05-64faa4a2 — 写作09｜方法与实验章节写作

参赛作品：`methods-audit`，一个把「方法与实验章节是否写全、写准、能复现」变成可核对动作的 Agent Skill。

## 它区分的三类失败

这三件事经常被混为一谈，导致「章节看起来没问题」和「实验复现不了」同时成立：

| 代码 | 含义 | 性质 |
|-|-|-|
| M01 | 正文写的值 ≠ 配置里的值 | **写错** |
| M02 | 正文出现的数字，配置和日志里都没有 | **无出处** |
| M03 | 配置里有值，正文从没提 | **写漏** |
| M04 | 复现件缺失：数据集 / 划分 / 硬件 / 框架 / 种子 / 命令 / 指标 / 重复次数 | 写漏 |
| M05 | 局限性没指出具体失效场景 | 写虚 |
| M06 | 声称的重复次数与日志里的 run 行数不符 | 写错 |

## 为什么「取值绑定」是难点

参数的数字可能在词的**前面**（`10 epochs`），也可能在**后面**（`batch size 32`）。
只往后找，会把 `for 10 epochs with batch size 32` 读成 `epochs = 32` —— 凭空造出一个 mismatch。
所以两边窗口都搜、取更近的那个，并且**数字与参数之间若有逗号就判负**
（`lr 2e-05, warmup 500 steps` 不能把 2e-05 读成 warmup）。数字按浮点比较，`2e-5` 与 `2e-05` 视为同值。

自然语言到配置键的映射走**显式同义词表**（batch size / mini-batch → `batch_size`，learning rate / lr → `lr` …）；
表外的参数不比较，并在报告里说明，而不是静默放过。

## 怎么跑

```bash
python3 scripts/methods_audit.py check  --section methods.md --config config.json --log run.log --out check.json
python3 scripts/methods_audit.py report --section methods.md --config config.json --log run.log --out checklist.md
python3 src/reproduce.py --section examples/methods.md --config examples/config.json \
        --log examples/run.log --corpus examples/corpus_methods --out results
```

输出 `methods_checklist.md`：逐项复现清单 + 参数对照表 + 运行日志里的值，直接可交给合作者照着跑。

## 本次记录运行（真实数据）

| 指标 | 数值 |
|-|-|
| 语料 | 8 例（1 干净 + 7 例各注入 1 类缺陷，覆盖 M01/M02/M03/M04/M05/M06） |
| 检出率 | 1.0（7/7） |
| 干净稿误报 | 0 |
| 示例稿 | 参数对照 6 项（匹配 6 / 不符 0） |
| 复现清单缺失项 | 无 |
| 日志 run 行数 | 3 |

## 已知限制

- 假定**提交的配置就是产出这些数字的那份配置**。若实际运行用了 override，M01 可能是「配置过期」而不是「正文写错」——
  所以每条 finding 都同时打印两边的值，让人能判断该改哪边。
- 不能判断实验设计是否足以支撑结论，也不判断数值是否科学合理。
- 同义词表之外的参数不参与比较。

## 目录

| 路径 | 内容 |
|-|-|
| `SKILL.md` | 触发条件、检查表、取值绑定规则、边界 |
| `scripts/methods_audit.py` | 配置/日志解析、参数对照、清单检查 |
| `examples/methods.md` · `config.json` · `run.log` | 本次记录运行用的三件套 |
| `results/` | run.log、result.json、**methods_checklist.md** |
