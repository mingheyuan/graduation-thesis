# 论文正文

题目：基于多智能体协同的知识图谱自动构建 Web 系统

## 文件

| 文件 | 内容 |
| --- | --- |
| `00-摘要.md` | 中英文摘要与关键词 |
| `01-绪论.md` | 研究背景与意义、国内外研究现状、本文工作、组织结构 |
| `02-相关技术.md` | 知识图谱与图数据库、大语言模型与提示工程、多智能体系统、Web 技术 |
| `03-需求分析.md` | 系统目标、用户角色、功能与非功能需求、业务流程 |
| `04-系统总体设计.md` | 架构、技术选型、功能模块、数据模型、接口、安全设计 |
| `05-多智能体协同构建方法.md` | 协同机制与四个智能体的方法设计（核心章节） |
| `06-系统实现与测试.md` | 后端与前端实现、系统截图、功能测试与性能测试 |
| `07-实验与分析.md` | 三个数据集上的对比实验、消融、开销与局限性 |
| `08-总结与展望.md` | 工作总结、不足与展望 |
| `09-参考文献.md` | 61 篇参考文献（中文 11 篇、外文 50 篇），GB/T 7714 著录格式 |
| `10-致谢.md` | 致谢草稿（需本人改写） |
| `论文全稿.md` | 以上各部分合并的全稿 |
| `figures/` | 架构图、流程图的 Mermaid 源文件（`.mmd`）与渲染出的 PNG |
| `src/` | 各章的源文件，文献用 `[@文献键]` 引用 |
| `build.py` | 由 `src/` 生成上述成品文件 |

## 修改方法

章节成品文件是生成的，**请修改 `src/` 下的源文件**，然后运行：

```bash
python thesis/build.py            # 重新编号引用，生成各章、参考文献和全稿
python thesis/build.py --docx     # 另外导出 Word 底稿（需先 pip install pypandoc-binary）
python thesis/figures/render_mermaid.py   # 修改了 .mmd 后重新渲染图片
```

文献键对应 `literature/verified_refs.json` 中的 `key` 字段。脚本按首次引用的顺序编号，没有被引用的文献不会出现在参考文献表中。

## 数据来源

- 第 7 章的全部数字取自 `experiments/results/summary.md`（由 `experiments/make_report.py` 根据原始结果生成）和 `experiments/results/audit_analysis.json`、`error_analysis.json`。
- 第 6 章的性能数据取自 `experiments/results/perf_graph.json`；系统截图在 `docs/screenshots/`，由 `src/scripts/take_screenshots.py` 驱动真实运行的系统生成；表 6-7 的数据是生成截图那次运行的任务统计。
- 第 7 章的图在 `experiments/figures/`。

## 篇幅

正文（摘要至第 8 章）约 3.4 万字（汉字、英文单词和数字合计，不含代码块）。
