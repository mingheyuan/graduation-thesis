# 论文（LaTeX，重庆大学本科毕业论文格式）

题目：基于多智能体协同的知识图谱自动构建 Web 系统

论文用 LaTeX 撰写，源文件在本目录，编译得到 `毕业论文.pdf`。版式按重庆大学普通本科毕业论文（设计）的格式设置。

## 需要自己填写的地方

- 封面信息（学生姓名、学号、指导教师、专业、学院、日期及其英文）：`setup.tex` 开头的 `\thesisauthor`、`\thesisstudentid` 等命令，现在都是 `XXX` 占位。
- 致谢：`chapters/acknowledgements.tex`，现在是草稿，需要本人改写并写上指导教师的姓名。
- 原创性声明和使用授权书：`chapters/declaration.tex`，打印后手写签名和日期；“保密 / 不保密”现在勾的是不保密。

## 文件

| 文件 | 内容 |
| --- | --- |
| `main.tex` | 主文件：各部分的装配顺序 |
| `setup.tex` | 论文信息和版式设置：页面、字体、标题、页眉页脚、目录、图表题注、表格列型、代码与算法的样式 |
| `chapters/cover.tex` | 中文题名页、英文题名页 |
| `chapters/abstract.tex` | 中英文摘要与关键词 |
| `chapters/ch01-introduction.tex` | 第 1 章 绪论：研究背景与意义、国内外研究现状、本文工作、组织结构 |
| `chapters/ch02-background.tex` | 第 2 章 相关技术 |
| `chapters/ch03-requirements.tex` | 第 3 章 需求分析 |
| `chapters/ch04-design.tex` | 第 4 章 系统总体设计 |
| `chapters/ch05-method.tex` | 第 5 章 多智能体协同构建方法（核心章节） |
| `chapters/ch06-implementation.tex` | 第 6 章 系统实现与测试 |
| `chapters/ch07-experiments.tex` | 第 7 章 实验与分析 |
| `chapters/ch08-conclusion.tex` | 第 8 章 总结与展望 |
| `chapters/appendix.tex` | 附录 A 实验运行条件的补充说明 |
| `chapters/acknowledgements.tex` | 致谢（草稿） |
| `chapters/declaration.tex` | 原创性声明和使用授权书 |
| `refs.bib` | 参考文献数据库，由 `literature/make_bib.py` 根据 `literature/verified_refs.json` 生成 |
| `figures/` | 结构图（共 11 张，全部由 `draw_figures.py` 绘制）和封面用的校徽 `cqu-emblem.png` |
| `毕业论文.pdf` | 编译好的论文 |

第 7 章的实验图在 `../experiments/figures/`，第 6 章的系统截图在 `../docs/screenshots/`，`setup.tex` 里的 `\graphicspath` 已包含这两个目录。

## 编译

需要 TeX Live 2022 及以上版本（或 MacTeX、MiKTeX），用 XeLaTeX 编译：

```bash
cd thesis
latexmk -xelatex main.tex        # 或者：xelatex main && bibtex main && xelatex main && xelatex main
```

也可以直接运行 `make`。

字体：学校要求中文用宋体、黑体，西文用 Times New Roman。中文字体由 ctex 宏包按操作系统选择，在 Windows 上编译得到的就是中易宋体和黑体；macOS 默认用华文宋体和黑体，Linux 和 Overleaf 默认用 Fandol 字体，要得到与学校模版一致的字形，需要安装中易宋体、黑体、楷体、仿宋后，在 `main.tex` 第一行的文档类选项里加上 `fontset=windows` 再编译。西文在系统里没有 Times New Roman 时用 TeX Gyre Termes 代替。

仓库里的 `毕业论文.pdf` 是用 TeX Live 2024 在 `fontset=windows` 下编译的，内嵌中易宋体、黑体和 Times New Roman。

在 Overleaf 上编译：把 `thesis/`、`experiments/figures/` 和 `docs/screenshots/` 按原来的相对位置上传，编译器选 XeLaTeX，主文件选 `thesis/main.tex`。

## 版式

依据学校教务处下发的《重庆大学普通本科毕业论文（设计）撰写规范化要求（2023 年修订）》及配套的 Word、LaTeX 模版设置，集中在 `setup.tex`：

- A4、双面印制；页边距上 3 cm、下 4 cm、左右 2.5 cm，另留 1 cm 装订线；
- 结构顺序：中文题名页、英文题名页、摘要、ABSTRACT、目录、正文、参考文献、附录、致谢、原创性声明和使用授权书；
- 正文宋体小四，西文 Times New Roman，行距固定值 20 磅，首行缩进 2 字符；
- 章标题黑体三号居中（“1  绪论”），节标题黑体小三（“1.1”），小节标题黑体四号（“1.1.1”）；
- 页眉小五宋体：偶数页为“重庆大学本科学生毕业论文（设计）”，奇数页为章题；页码在页脚居中，摘要至目录用罗马数字，正文起用阿拉伯数字；正文每章从奇数页开始；
- 图、表、公式、算法按章编号（图 1.1、表 1.1），题注五号；表格为三线表；
- 中文摘要 300 至 500 个汉字（现为 485 个）；关键词 3 至 5 个，词间用分号；
- 参考文献用 `gbt7714` 宏包按 GB/T 7714—2015 的顺序编码制著录，正文中为上标编号。

各学院可能有补充规定（例如封面栏目、是否要求任务书和开题报告装订在内），定稿前请对照本学院当年下发的模版逐项核对；需要调整时改 `setup.tex` 和 `chapters/cover.tex`。校徽图片取自学校的论文模版。

## 写作约定

- 图、表、算法、章节都用 `\label` 和 `\ref` 交叉引用，编号自动生成，不要手写编号。
- 图表都是浮动体（`[htbp]`），LaTeX 会把放不下的图表移到下一页顶部，正文不要写“如下图”“见上表”，一律写“如图~\ref{...} 所示”。
- 表格用 `tabularx`，列型 `L{比例}`、`C{比例}` 是可折行的左对齐、居中列，一张表各列的比例之和等于列数。
- 文献用 `\cite{文献键}` 引用；新增文献时先在 `literature/verified_refs.json` 中登记并核实，再运行 `python literature/make_bib.py` 重新生成 `refs.bib`。没有被引用的条目不会出现在参考文献表中。
- 结构图由 `python thesis/figures/draw_figures.py` 绘制（matplotlib，按坐标手工排版，图中字号即成品字号）；改图时改这个脚本后重新运行。
- 统一的叫法：配置名用“完整流水线”（“系统”只指 Web 系统）；审核的两层叫“规则校验”和“大模型核验”；三条回路总称“协作回路”，“反馈回路”专指审核向关系抽取反馈疑似遗漏这一条；人工环节叫“人工复核”，待定状态叫“待复核”。

## 数据来源

- 第 7 章的数字取自 `experiments/results/summary.md`（由 `experiments/make_report.py` 根据原始结果生成）以及 `experiments/results/` 下的 `audit_analysis.json`、`error_analysis.json`、`run_variance.json`。
- 第 6 章的性能数据取自 `experiments/results/perf_graph.json`；系统截图由 `src/scripts/take_screenshots.py` 驱动真实运行的系统生成；示例文本的构建结果表是生成截图那次运行的任务统计。
- 第 7 章的图由 `experiments/make_report.py` 生成。
