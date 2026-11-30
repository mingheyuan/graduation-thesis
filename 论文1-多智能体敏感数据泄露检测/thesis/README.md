# 论文正文

| 文件 | 内容 |
| --- | --- |
| `00-摘要.md` | 中英文摘要与关键词 |
| `01-绪论.md` | 第 1 章 绪论 |
| `02-相关技术与研究现状.md` | 第 2 章 相关技术与研究现状 |
| `03-泄露路径模型.md` | 第 3 章 泄露路径模型 |
| `04-检测与处置系统设计.md` | 第 4 章 检测与处置系统设计 |
| `05-系统实现.md` | 第 5 章 系统实现 |
| `06-实验与分析.md` | 第 6 章 实验与分析 |
| `07-总结与展望.md` | 第 7 章 总结与展望 |
| `参考文献.md` | 参考文献 50 条，按首次引用顺序编号 |
| `附录.md` | 附录 A–D：策略矩阵、提示词、用例示例、复现步骤；由 `scripts/build_appendix.py` 从代码与数据自动生成 |
| `致谢.md` | 致谢（结构示例，需本人改写）；按学校规范排在附录之后 |
| `全文.md` | 由 `scripts/build_thesis.sh` 合并生成的 Markdown 全文 |
| `latex/` | **LaTeX 工程**（套用重庆大学毕业论文模板 cquthesis，并按学校 2023 年修订的撰写规范调整），由 `scripts/build_latex.py thesis` 从各章 Markdown 生成（说明见 `latex/README.md`） |
| `毕业论文.pdf` | **正式稿**：由 `scripts/build_pdf.sh` 编译 `latex/` 得到 |
| `毕业论文.docx` | 备用的 Word 版，由 `scripts/build_docx.py thesis` 生成，版式按重庆大学 2023 年修订的撰写规范设置 |

图片在 `../experiments/figures/`，由 `experiments/make_figures.py`（结果图）和 `experiments/make_diagrams.py`（示意图）生成。第 6 章的全部数字来自 `../experiments/results/`：数据表由 `scripts/sync_tables.py` 直接从结果文件写入各章（案例表 6.12 至表 6.17 和表 6.21 除外，用 `scripts/compare_case.py` 核对），正文里引用的派生数字可对照 `scripts/facts.py` 的输出（`experiments/results/facts.txt`）。

**正式稿是 LaTeX 工程与它编译出的 PDF；各章 Markdown 是内容的来源，LaTeX 和 Word 都由它生成。** 修改流程：

```bash
# 1. 改各章的 .md；新增图表时题注和引用先写临时编号，如“表 4.@x”
python scripts/renumber.py          # 2. 按出现顺序重排图、表、算法编号并同步引用
python scripts/sync_tables.py       #    实验重跑后：把第 5、6 章的数据表按结果文件刷新
python scripts/facts.py             #    实验重跑后：列出正文引用的派生数字，对照修改正文
python scripts/build_appendix.py    # 3. 代码或数据有变时重新生成附录
scripts/build_thesis.sh             # 4. 合并 Markdown 全文
scripts/build_pdf.sh                # 5. 生成 LaTeX 工程并编译 PDF（论文与开题报告），编译后自动检查图表顺序
python scripts/build_docx.py thesis # 6. 导出备用的 Word 版
```

**书写约定**（学校规范：图、表、公式按章编号，章号与序号之间用圆点）：题注写作 `**表 6.2 标题**`，正文引用写作“表 6.2”“图 4.1”“算法 4.2”；数学式用 `$...$`，单独成行并编号的公式写成独占一行的 `$$...$$`，引用写作“式 (3.3)”。章标题在 Markdown 里写作“第 1 章 绪论”，排版时按学校规范输出为“1　绪论”。

**学校的要求**：版式依据《重庆大学普通本科毕业论文（设计）撰写规范化要求（2023 年修订）》：A4 双面，页眉为“重庆大学本科学生毕业论文（设计）”和章名，中文摘要 300～500 个汉字（现稿约 460 个），关键词 3～5 个，后置部分依次为参考文献、附录、致谢、原创性声明和使用授权书。没有拿到教务处下发的官方模版文件，哪些地方是按公开资料整理的、需要对照学院模版核对，见 `latex/README.md`。

**需要本人填写的地方**：封面上的姓名、学号、指导教师、专业、学院和日期（`latex/chapters/info.tex`）；论文末页的原创性声明和使用授权书需签字；`致谢.md` 是结构示例，需按实际情况改写。

使用 Word 版时，打开 `毕业论文.docx` 后全选（Ctrl+A）按 F9 更新域，即可得到带页码的目录和页眉中的章名。
