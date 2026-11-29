# 论文（LaTeX）

题目：基于多智能体协同的知识图谱自动构建 Web 系统

论文用 LaTeX 撰写，源文件在本目录，编译得到 `毕业论文.pdf`。

## 文件

| 文件 | 内容 |
| --- | --- |
| `main.tex` | 主文件：封面、原创性声明、各章的装配顺序 |
| `setup.tex` | 版式设置：页面、字体、标题、页眉页脚、图表题注、表格列型、代码与算法的样式 |
| `chapters/abstract.tex` | 中英文摘要与关键词 |
| `chapters/ch01-introduction.tex` | 第 1 章 绪论：研究背景与意义、国内外研究现状、本文工作、组织结构 |
| `chapters/ch02-background.tex` | 第 2 章 相关技术 |
| `chapters/ch03-requirements.tex` | 第 3 章 需求分析 |
| `chapters/ch04-design.tex` | 第 4 章 系统总体设计 |
| `chapters/ch05-method.tex` | 第 5 章 多智能体协同构建方法（核心章节） |
| `chapters/ch06-implementation.tex` | 第 6 章 系统实现与测试 |
| `chapters/ch07-experiments.tex` | 第 7 章 实验与分析 |
| `chapters/ch08-conclusion.tex` | 第 8 章 总结与展望 |
| `chapters/acknowledgements.tex` | 致谢（草稿，需本人改写） |
| `refs.bib` | 参考文献数据库，由 `literature/make_bib.py` 根据 `literature/verified_refs.json` 生成 |
| `figures/` | 结构图：Mermaid 源文件（`.mmd`）及渲染结果，`draw_figures.py` 绘制的用例图、业务流程图、功能模块图 |
| `毕业论文.pdf` | 编译好的论文 |

第 7 章的实验图在 `../experiments/figures/`，第 6 章的系统截图在 `../docs/screenshots/`，`setup.tex` 里的 `\graphicspath` 已包含这两个目录。

## 编译

需要 TeX Live 2022 及以上版本（或 MacTeX、MiKTeX），用 XeLaTeX 编译：

```bash
cd thesis
latexmk -xelatex main.tex        # 或者：xelatex main && bibtex main && xelatex main && xelatex main
```

也可以直接运行 `make`。中文字体由 ctex 宏包按操作系统自动选择（Windows 用中易宋体和黑体，macOS 用华文宋体和黑体，Linux 和 Overleaf 用 Fandol 字体）；西文用 Times New Roman，系统里没有时用 TeX Gyre Termes。

在 Overleaf 上编译：把 `thesis/`、`experiments/figures/` 和 `docs/screenshots/` 按原来的相对位置上传，编译器选 XeLaTeX，主文件选 `thesis/main.tex`。

仓库里的 `毕业论文.pdf` 是在 Alpine Linux 的 TeX Live 2024 下编译的，中文为 Fandol 字体。

## 版式

按本科毕业论文的通用规范设置，集中在 `setup.tex`：

- A4，页边距上下 2.5 cm、左 3 cm、右 2.5 cm；
- 章标题黑体三号居中，节标题黑体四号，小节标题黑体小四；
- 正文宋体小四（西文 Times），首行缩进 2 字符，1.5 倍行距；
- 图题、表题黑体五号，图表按章编号（图 1-1、表 1-1）；表格为三线表；
- 参考文献用 `gbt7714` 宏包按 GB/T 7714—2015 著录，正文中为上标的顺序编码；
- 封面和声明页不编页码，摘要和目录用罗马数字页码，正文用阿拉伯数字页码并带页眉。

各学校的模板细则不同。学校提供 LaTeX 模板时，把 `chapters/` 下的各章和 `refs.bib` 搬进模板即可（正文只用了常见宏包：`booktabs`、`tabularx`、`listings`、`algorithm`、`algpseudocode`、`amsmath`）；没有 LaTeX 模板时，按学校的格式要求改 `setup.tex` 和 `main.tex` 中的封面、声明。封面上的学院、姓名、学号等需要自己填写。

## 写作约定

- 图、表、算法、章节都用 `\label` 和 `\ref` 交叉引用，编号自动生成，不要手写编号。
- 表格用 `tabularx`，列型 `L{比例}`、`C{比例}` 是可折行的左对齐、居中列，一张表各列的比例之和等于列数。
- 文献用 `\cite{文献键}` 引用；新增文献时先在 `literature/verified_refs.json` 中登记并核实，再运行 `python literature/make_bib.py` 重新生成 `refs.bib`。没有被引用的条目不会出现在参考文献表中。
- 修改 `figures/` 下的 `.mmd` 后运行 `python thesis/figures/render_mermaid.py` 重新渲染；用例图、业务流程图和功能模块图由 `python thesis/figures/draw_figures.py` 绘制。

## 数据来源

- 第 7 章的数字取自 `experiments/results/summary.md`（由 `experiments/make_report.py` 根据原始结果生成）以及 `experiments/results/` 下的 `audit_analysis.json`、`error_analysis.json`、`run_variance.json`。
- 第 6 章的性能数据取自 `experiments/results/perf_graph.json`；系统截图由 `src/scripts/take_screenshots.py` 驱动真实运行的系统生成；示例文本的构建结果表是生成截图那次运行的任务统计。
- 第 7 章的图由 `experiments/make_report.py` 生成。
