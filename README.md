# Bohr Paper Skills — 北化分站赛第一期

本仓库是「玻尔 The Playground · 北化分站赛第一期」的 10 个参赛 Skill，覆盖「文献阅读」与「学术写作」两条赛道。每个 Skill 都可被 Agent 加载，在固定科研案例上完成真实任务并给出可复核的结果。

## Skill 清单与实测成绩

| 目录 | Skill 名 | 赛道 | 能力 | 平台实测 |
|---|---|---|---|---|
| `skills/阅读01-文献文档解析` | `pdf-layout-reader` | 阅读 | PDF 版面解析：多栏阅读顺序、表格行列、公式上下标、页码+区块证据定位 | 57.67 |
| `skills/阅读03-文献翻译` | `translate-kit` | 阅读 | 术语锁定、段落对齐、逐条复核的论文翻译 | 评测中 |
| `skills/阅读10-文献总结与结构化笔记` | `note-kit` | 阅读 | 六角色结构化文献笔记（问题/数据/方法/发现/限制/条件） | 62.67 |
| `skills/阅读14-Nanopublication` | `nanopub-kit` | 阅读 | 结论原子化、证据锚定、schema 校验的纳米出版物导出 | 评测中 |
| `skills/阅读15-文献知识图谱构建` | `kg-kit` | 阅读 | 实体/关系抽取、别名归一、证据绑定、图谱查询 | 53.33 |
| `skills/写作02-学术语言润色` | `polish-audit` | 写作 | 规则化语言审计 + 事实漂移检测 | 65.00 |
| `skills/写作04-参考文献与引用管理` | `cite-audit` | 写作 | 引用完整性审计、重复文献去重、编号按首现重排 | 68.33 |
| `skills/写作08-引言与相关工作写作` | `related-work-synth` | 写作 | 证据优先的相关工作分组、对比与综述提纲 | 64.00 |
| `skills/写作09-方法与实验章节写作` | `methods-audit` | 写作 | 方法段与配置/运行日志交叉核对、可复现性清单 | 评测中 |
| `skills/写作13-LaTeX写作与编译` | `latex-doctor` | 写作 | LaTeX 编译错误定位（文件:行:列）与多轮修复 | 评测中 |

> 分数为平台实测（满分 100），会随版本更新；标「评测中」的题尚未出分。

## 每个 Skill 的目录结构

```
SKILL.md          名字、触发条件、调用方式、方法、限制、失败处理、最小示例
scripts/          确定性、可复跑的脚本
references/       规则/口径说明（部分题目有）
examples/         最小示例（均已标注为示例）
src/reproduce.py  本地评测入口
results/          本地真实运行产物
requirements.txt  依赖
```

## 使用

以「文献文档解析」为例：

```bash
pip install -r skills/阅读01-文献文档解析/requirements.txt
python skills/阅读01-文献文档解析/scripts/pdf_layout_read.py --pdf paper.pdf --out out
```

其余题目的调用方式见各目录内 `SKILL.md` 与 `README.md`。

## 限制

- 本仓库只含 Skill 及其必要资源，**不含平台正式测试案例、白板或预制答案**；正式案例由平台提供。
- 扫描版 PDF（无文字层）不保证可解析，脚本会如实标注「无法读取」而非猜测。
- 分数为某一提交版本的快照，Skill 改进后可重交、分数以平台为准。

## License

[MIT](LICENSE)
