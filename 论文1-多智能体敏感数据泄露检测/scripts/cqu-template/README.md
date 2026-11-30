# 重庆大学毕业论文模板文件

这里存放论文 LaTeX 工程用到的学校模板文件，`scripts/build_latex.py` 每次生成 `thesis/latex/` 时把它们复制过去。

| 文件 | 来源与用途 |
| --- | --- |
| `cquthesis.cls`、`cquthesis.cfg` | **cquthesis**：重庆大学毕业论文 LaTeX 模板（作者 Zhennan Li，CTAN 收录的 1.50 版，LPPL 1.3 许可），由发行包里的 `cquthesis.dtx` 用 docstrip 原样生成，**没有改动**。文档类按《重庆大学本科设计（论文）撰写规范化要求》规定页边距、页眉页脚、标题与题注格式、封面和声明页 |
| `CQUbadge.pdf` | 模板自带的校徽，封面使用 |
| `CQUbadge.png` | 由 `CQUbadge.pdf` 转出的位图，备用的 Word 版封面使用 |
| `texshim/newtxtext.sty` | 本课题自己写的替代文件，不属于模板。模板用 `newtxtext` 宏包设置 Times 风格的西文字体；仓库里的 PDF 是在一个精简的 TeX Live 容器里编译的，其中没有这个宏包，`scripts/build_pdf.sh` 检测到缺失时才把这个目录加入搜索路径，用同为 Times 风格的 TeX Gyre Termes 代替。在完整的 TeX Live、MacTeX 或 Overleaf 上编译时用不到它 |

模板的完整发行包（说明文档、示例、参考文献样式等）见 <https://ctan.org/pkg/cquthesis>。
本文在模板之上补充的设置（算法环境、代码块、宽表字号、数学字体）写在 `thesis/latex/thesis-style.tex` 里，模板文件本身不动。
