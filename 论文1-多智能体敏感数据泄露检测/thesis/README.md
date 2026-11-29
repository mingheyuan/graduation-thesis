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
| `致谢.md` | 致谢（结构示例，需本人改写） |
| `附录.md` | 附录 A–D：策略矩阵、提示词、用例示例、复现步骤；由 `scripts/build_appendix.py` 从代码与数据自动生成 |
| `全文.md` | 由 `scripts/build_thesis.sh` 合并生成的 Markdown 全文 |
| `毕业论文.docx` | **提交用的 Word 版**，由 `scripts/build_docx.py thesis` 生成：含封面、摘要、目录域、正文、参考文献、致谢、附录 |

图片在 `../experiments/figures/`，由 `experiments/make_figures.py`（结果图）和 `experiments/make_diagrams.py`（示意图）生成。第 6 章的全部数字来自 `../experiments/results/`：数据表由 `scripts/sync_tables.py` 直接从结果文件写入各章（案例表 6-12 至 6-16 除外，用 `scripts/compare_case.py` 核对），正文里引用的派生数字可对照 `scripts/facts.py` 的输出（`experiments/results/facts.txt`）。

**提交的是 Word 版，Markdown 是便于版本管理的工作稿。** 修改流程：

```bash
# 1. 改各章的 .md；新增图表时题注和引用先写临时编号，如“表 4-@x”
python scripts/renumber.py          # 2. 按出现顺序重排图、表、算法编号并同步引用
python scripts/sync_tables.py       #    实验重跑后：把第 5、6 章的数据表按结果文件刷新
python scripts/facts.py             #    实验重跑后：列出正文引用的派生数字，对照修改正文
python scripts/build_appendix.py    # 3. 代码或数据有变时重新生成附录
scripts/build_thesis.sh             # 4. 合并 Markdown 全文
python scripts/build_docx.py thesis # 5. 导出 Word
```

打开 `毕业论文.docx` 后，在目录处右键选择“更新域”即可生成带页码的目录；封面信息、原创性声明页需要本人填写或替换为学校的版本。版式（宋体小四、1.5 倍行距、黑体标题、三线表等）按通行做法设置，学校模板有不同要求时，改 `scripts/build_docx.py` 开头的参数，或把内容粘贴进学校模板。
