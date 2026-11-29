# LaTeX 工程

由 `scripts/build_latex.py thesis` 从 `thesis/*.md` 生成，不要直接改这里的 `chapters/*.tex`（下次生成会覆盖）；
要改内容请改对应的 Markdown 后重新生成。确定以后只用 LaTeX 维护时，停止运行该脚本即可。

| 文件 | 内容 |
| --- | --- |
| `main.tex` | 主文件：文档类、章节顺序 |
| `thesis-style.tex` | 版式与本文用到的命令（页边距、字体、题注、代码块、算法环境） |
| `chapters/cover.tex` | 封面与声明页占位，需本人填写或换成学校的封面 |
| `chapters/abstract.tex` | 中英文摘要 |
| `chapters/ch01.tex` … `ch07.tex` | 第 1–7 章 |
| `chapters/references.tex` | 参考文献（`thebibliography`，GB/T 7714 著录） |
| `chapters/acknowledgements.tex`、`appendix.tex` | 致谢、附录 A–D |
| `figures/` | 全部插图（从 `experiments/figures/` 复制） |

## 编译

需要 XeLaTeX 和 ctex 宏包（TeX Live、MacTeX 或 Overleaf 都自带）。

```bash
latexmk -xelatex main.tex
```

仓库里的 `thesis/毕业论文.pdf` 是用 `scripts/build_pdf.sh` 编译出来的（TeX Live 2024，中文为 Fandol 字体）。
在 Windows 或 macOS 上自行编译时，ctex 会自动换用系统自带的宋体、黑体，版面会略有差别。

没有 latexmk 时连续运行三次 `xelatex main.tex`。在 Overleaf 上：把整个 `latex/` 文件夹打包上传，菜单里把编译器改成 XeLaTeX。

## 套用学校模板

学校有 LaTeX 模板时，把 `main.tex` 里 `\input{chapters/...}` 这些行挪到模板的主文件中，并在模板导言区加上
`thesis-style.tex` 里“本文用到的命令”一段（`\upcite`、`\code`、`algorithm` 与 `codelines` 环境、`\fvset`）以及 `longtable`、`booktabs`、`float`、`fancyvrb` 等宏包。
图表编号为“章号-序号”（如表 6-2），与正文中的引用一致。
