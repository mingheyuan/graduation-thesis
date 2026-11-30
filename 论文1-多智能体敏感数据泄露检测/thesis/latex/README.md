# LaTeX 工程（重庆大学本科毕业论文）

由 `scripts/build_latex.py thesis` 从 `thesis/*.md` 生成，不要直接改这里的 `chapters/ch*.tex` 等文件（下次生成会覆盖）；
要改内容请改对应的 Markdown 后重新生成。确定以后只用 LaTeX 维护时，停止运行该脚本即可。

## 版式的来源

- 文档类用 **cquthesis**：重庆大学毕业论文 LaTeX 模板（作者 Zhennan Li，CTAN 收录，LPPL 1.3 许可）。`cquthesis.cls`、
  `cquthesis.cfg`、`figures/CQUbadge.pdf` 是模板的原始文件，没有改动。
- cquthesis 依据的是 2007 年版的撰写规范。学校现行的是《重庆大学普通本科毕业论文（设计）撰写规范化要求（2023 年修订）》，
  与旧版不同的几处在 `thesis-style.tex` 里覆盖（不改模板文件）：论文类别名改为“重庆大学本科学生毕业论文（设计）”、
  下边距 4 cm、双面版式、目录字体、题注间隔、关键词分隔符、封面校徽大小；后置部分按“参考文献、附录、致谢、
  原创性声明和使用授权书”的顺序排列，声明页按现行表单的文字另写（`chapters/declaration.tex`）。
- **没有拿到学校教务处下发的官方模版文件**（`Latex模版-202401`、`模版_202312.doc`），以上调整依据的是公开资料中对现行规范的描述。
  定稿前请对照学院下发的模版逐项核对：封面版式、声明页文字、各级标题的段前段后间距、页眉页脚。

| 文件 | 内容 |
| --- | --- |
| `main.tex` | 主文件：文档类选项、各部分的顺序 |
| `chapters/info.tex` | **封面信息（姓名、学号、指导教师、专业、学院、日期，需本人填写）**与中英文摘要、关键词 |
| `chapters/ch01.tex` … `ch07.tex` | 第 1–7 章 |
| `chapters/references.tex`、`appendix.tex`、`acknowledgements.tex` | 参考文献（顺序编码制，GB/T 7714 著录）、附录 A–D、致谢 |
| `chapters/declaration.tex` | 原创性声明和使用授权书（打印后由本人和指导教师签字） |
| `thesis-style.tex` | 在模板之上的调整，以及本文用到的宏包与命令（算法环境、代码块、宽表字号、数学字体） |
| `cquthesis.cls`、`cquthesis.cfg` | 模板文档类及其配置 |
| `figures/` | 全部插图（从 `experiments/figures/` 复制）和校徽 `CQUbadge.pdf` |

## 需要本人填写的地方

打开 `chapters/info.tex`，在 `\cqusetup{...}` 里填上姓名、学号、指导教师、专业、学院和日期（把占位的 `\mbox{}` 换成内容）。
注意该文件也是生成的：长期保留的做法是把这几项填进 `scripts/build_latex.py` 的 `INFO` 模板里，或者定稿后不再重新生成。

## 编译

需要 XeLaTeX（TeX Live、MacTeX 或 Overleaf 都自带，用到的宏包都在完整版 TeX Live 里）。

```bash
latexmk -xelatex main.tex
```

没有 latexmk 时连续运行三次 `xelatex main.tex`。在 Overleaf 上：把整个 `latex/` 文件夹打包上传，菜单里把编译器改成 XeLaTeX。

仓库里的 `thesis/毕业论文.pdf` 是用 `scripts/build_pdf.sh` 编译出来的（TeX Live 2024，中文为 Fandol 字体，西文为与
Times New Roman、Arial 同形的 TeX Gyre 字体）。在 Windows 或 macOS 上自行编译时，ctex 会自动换用系统自带的宋体、黑体，
版面会略有差别。编译环境里没有 `newtxtext` 宏包（模板用它设置 Times 风格的西文字体）时，`build_pdf.sh` 会自动用
`scripts/cqu-template/texshim/` 里的替代文件，效果相同。

## 单面与双面

`main.tex` 里的 `printmode=twoside` 是双面版式：偶数页页眉为论文类别名、奇数页页眉为章名，装订线在内侧，每章从奇数页开始，
因此章与章之间可能有空白页（`blankleft` 使空白页不带页眉页脚）。只需要单面的电子版时改成 `printmode=oneside`。

## 与 Markdown 稿的差别

章标题按学校规范排成“1　绪论”（Markdown 里写作“第 1 章 绪论”），图、表、公式编号为“章号.序号”（如表 6.2、式 (3.1)），
附录是一章，其中“附录 A”排成“A. 标题”。这些都由模板自动处理，正文中的引用编号与之一致。
图和不长的表是浮动体，放不下时会被挪到下一页页首，正文接着排；编译后 `scripts/check_pdf.py` 会检查它们的先后顺序。
