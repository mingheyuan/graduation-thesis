"""把 Markdown 稿件转换为 LaTeX 工程（XeLaTeX）。论文套用重庆大学毕业论文模板 cquthesis。

用法：
  python scripts/build_latex.py thesis     # 生成 thesis/latex/（main.tex、chapters/*.tex、figures/、模板文件）
  python scripts/build_latex.py proposal   # 生成 docs/latex/（proposal.tex、figures/）
  python scripts/build_latex.py check      # 只对已生成的 .tex 做静态检查

论文各章的 Markdown 是内容的上游：实验重跑后先由 scripts/sync_tables.py 把数据表写进 Markdown，再运行本脚本
得到 LaTeX。论文的版式（页边距、页眉页脚、标题与题注格式、封面、声明页）由 cquthesis 文档类规定，模板文件
原样存放在 scripts/cqu-template/；本文自己补充的宏包与命令集中在 thesis/latex/thesis-style.tex。
编译：scripts/build_pdf.sh，或在 thesis/latex/ 下运行 `latexmk -xelatex main.tex`。

转换时顺带做一致性检查：章节、图、表、算法的编号必须与 LaTeX 自动编号一致，表格各行列数一致，
正文引用的图表与文献都有对应的标签，否则直接报错。
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_WIDTH_CM = 15.0  # cquthesis 的版心宽度：210 − 25 − 25 − 10（装订线）毫米

# ---------- 字符处理 ----------
SPECIAL = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#", "_": r"\_", "%": r"\%",
           "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", '"': r"\textquotedbl{}"}
# 正文里出现的数学符号统一转成数学模式，避免依赖正文字体里有没有这些字形
SYMBOL = {"→": r"$\rightarrow$", "←": r"$\leftarrow$", "×": r"$\times$", "Φ": r"$\Phi$", "ρ": r"$\rho$", "τ": r"$\tau$", "∈": r"$\in$", "∉": r"$\notin$",
          "∪": r"$\cup$", "∩": r"$\cap$", "⊆": r"$\subseteq$", "⊄": r"$\not\subset$", "∅": r"$\varnothing$", "≥": r"$\geq$", "≤": r"$\leq$", "≠": r"$\neq$",
          "∥": r"$\parallel$", "²": r"$^{2}$", "·": r"$\cdot$", "–": "--"}
SUBSCRIPT = {"₁": "1", "₂": "2", "ᵢ": "i", "ₙ": "n", "₊": "+"}
ALLOWED_NON_ASCII = set("“”‘’—…ĆéÈ")


def is_cjk(ch: str) -> bool:
    o = ord(ch)
    return 0x4E00 <= o <= 0x9FFF or 0x3000 <= o <= 0x303F or 0xFF00 <= o <= 0xFFEF or 0x2E80 <= o <= 0x2EFF


def esc(text: str) -> str:
    out = []
    text = re.sub("[" + "".join(SUBSCRIPT) + "]+", lambda m: "\x00" + "".join(SUBSCRIPT[c] for c in m.group()) + "\x01", text)  # 连续的下标合成一个
    for ch in text:
        if ch == "\x00":
            out.append("$_{")
        elif ch == "\x01":
            out.append("}$")
        elif ch in SPECIAL:
            out.append(SPECIAL[ch])
        elif ch in SYMBOL:
            out.append(SYMBOL[ch])
        else:
            if ord(ch) > 127 and not is_cjk(ch) and ch not in ALLOWED_NON_ASCII:
                raise ValueError(f"未登记的字符 {ch!r} (U+{ord(ch):04X})，请在 SYMBOL 或 ALLOWED_NON_ASCII 中登记")
            out.append(ch)
    return "".join(out)


def esc_code(text: str) -> str:
    """行内代码：等宽，并在分隔符后允许换行，避免长路径、长命令撑出版心。"""
    s = esc(text)
    if len(text) > 8:
        s = re.sub(r"(/|\\_|\.|=|,|:|-)(?=[^\s}])", r"\1\\allowbreak{}", s)
    return s


INLINE = re.compile(r"(\$[^$\n]+\$|`[^`\n]+`|\*\*.+?\*\*|(?<![*\w])\*[^*\s][^*]*\*(?![*\w])|(?<!^)\[\d+\](?:\[\d+\])*|(?<![A-Za-z0-9_])[Ke]_(?:\{[^}]+\}|[a-z0-9])(?![A-Za-z0-9_]))")
XREF = re.compile(r"(表|图|算法) (\d+|[A-Z])\.(\d+)")
KIND = {"表": "tab", "图": "fig", "算法": "alg"}


class Ctx:
    def __init__(self, literal_cites: bool = False):
        self.labels: set[str] = set()
        self.refs: list[tuple[str, str]] = []
        self.cites: list[str] = []
        self.literal_cites = literal_cites
        self.equations: set[str] = set()
        self.eq_refs: list[str] = []
        self.cite_cmd = "cite"  # cquthesis 里 \\cite 本身就是上角标
        self.xref = True
        self.in_table = False


def inline(text: str, ctx: Ctx) -> str:
    out = []
    if ctx.in_table and BR.search(text):
        return r"\newline{}".join(inline(x, ctx) for x in BR.split(text))
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("$") and part.endswith("$") and len(part) > 2:
            out.append("$" + check_math(part[1:-1]) + "$")
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append(r"\code{" + esc_code(part[1:-1]) + "}")
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append(r"\textbf{" + inline(part[2:-2], ctx) + "}")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2 and not part.startswith("**"):
            out.append(r"{\kaishu " + inline(part[1:-1], ctx) + "}")
        elif re.fullmatch(r"(\[\d+\])+", part):
            nums = re.findall(r"\d+", part)
            if ctx.literal_cites:
                out.append(r"\textsuperscript{" + "".join(f"[{n}]" for n in nums) + "}")
            else:
                ctx.cites += nums
                out.append("\\" + ctx.cite_cmd + "{" + ",".join(f"ref{n}" for n in nums) + "}")
        elif re.fullmatch(r"[Ke]_(\{[^}]+\}|[a-z0-9])", part):
            out.append(f"${part[0]}_{{{part[2:].strip('{}')}}}$")
        else:
            if out and out[-1].endswith(("。}", "：}", "？}")) and part.startswith(" "):
                part = part.lstrip(" ")
            out.append(plain(part, ctx))
    return "".join(out)


MATH_CMDS = {"tau", "rho", "Phi", "in", "notin", "cup", "cap", "subseteq", "nsubseteq", "to", "cdot", "cdots", "ldots", "times", "geq", "leq", "neq",
             "mathrm", "varnothing", "mid", "setminus"}


def check_math(tex: str) -> str:
    """Markdown 里 $...$ 之间是 LaTeX 数学式，原样输出；只允许用登记过的命令（Word 版要把它们转成 Unicode 文字）。"""
    bad = sorted(set(re.findall(r"\\([A-Za-z]+)", tex)) - MATH_CMDS)
    if bad:
        raise ValueError(f"数学式里有未登记的命令 {bad}：{tex}（在 build_latex.py 的 MATH_CMDS 和 build_docx.py 的 MATH_SYMBOL 中登记）")
    if tex.count("{") != tex.count("}"):
        raise ValueError(f"数学式花括号不配对：{tex}")
    return tex.strip()


LONG_TOKEN = re.compile(r"([!-~]{15,})")


SHORT_HYPHEN = re.compile(r"(?<![!-~])([A-Za-z0-9]+(?:-[A-Za-z0-9]+)+)(?![!-~])")


def esc_cell(text: str) -> str:
    """表格单元格里的文字：很长的西文串（邮箱、键值对等）在分隔符后允许换行，避免撑出列宽；
    带连字符的短编号（C-Mem、final-0007）不在连字符处断开；<br> 是强制换行。"""
    if BR.search(text):
        return r"\newline{}".join(esc_cell(x) for x in BR.split(text))
    parts = LONG_TOKEN.split(text)
    out = []
    for k, part in enumerate(parts):
        if k % 2:
            out.append(re.sub(r"(@|\\_|\.|/|=|-|:)(?=[A-Za-z0-9\\])", r"\1\\allowbreak{}", esc(part)))
        else:
            pieces = SHORT_HYPHEN.split(part)
            out.append("".join(r"\mbox{" + esc(x) + "}" if j % 2 else esc(x) for j, x in enumerate(pieces)))
    return "".join(out)


def plain(text: str, ctx: Ctx) -> str:
    """普通文字：转义，并把“表 6.2”这样的引用换成 \\ref。"""
    if ctx.in_table:
        return esc_cell(text)
    if not ctx.xref:
        return esc(text)
    ctx.eq_refs += re.findall(r"式 \((\d+\.\d+)\)", text)
    out, pos = [], 0
    for m in XREF.finditer(text):
        out.append(esc(text[pos:m.start()]))
        label = f"{KIND[m.group(1)]}:{m.group(2)}-{m.group(3)}"
        ctx.refs.append((label, m.group(0)))
        out.append(f"{m.group(1)}~\\ref{{{label}}}")
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


# ---------- 表格排版 ----------
# 宽度单位：1 个汉字 = 2。西文按 Times 字体的大致字宽估计，行内代码按等宽字体估计。
_NARROW, _MID = set(" .,:;'!|`"), set("()[]/-\\*")


def _ch(ch: str, mono: bool) -> float:
    if ord(ch) > 0x2E80 or ch in "—…→←×“”‘’":
        return 2.0
    if mono:
        return 1.06
    if ch.isdigit() or ch == "_":
        return 1.0
    if ch in _NARROW:
        return 0.56
    if ch in _MID:
        return 0.7
    if ch.isupper():
        return 1.36
    if ch.islower():
        return 0.92
    return 1.2 if ch in "%@+=<>~&#" else 1.0


def _segments(cell: str) -> list[tuple[str, bool]]:
    """把单元格拆成（文字，是否行内代码）片段，去掉 Markdown 的加粗、斜体标记。"""
    out = []
    cell = re.sub(r"\$([^$]+)\$", lambda m: re.sub(r"\\mathrm|\\[A-Za-z]+|[{}_^]", lambda t: "" if t.group() in (r"\mathrm", "{", "}", "_", "^") else "x", m.group(1)), cell)
    for k, part in enumerate(re.split(r"`([^`]*)`", cell)):
        if part:
            out.append((part if k % 2 else re.sub(r"\*\*|(?<![\w*])\*(?=\S)|(?<=\S)\*(?![\w*])", "", part), bool(k % 2)))
    return out


def vis_len(cell: str) -> float:
    return sum(_ch(ch, mono) for text, mono in _segments(cell) for ch in text)


def token_len(cell: str) -> float:
    """单元格里最长的不可断开片段的宽度：汉字之间随处可断，西文在空格处可断，很长的西文串在分隔符后可断。"""
    best = 0.0
    for text, mono in _segments(cell):
        for run in re.findall(r"[!-~]+", text):
            pieces = [run]
            if mono and len(run) > 8:
                pieces = re.split(r"(?<=[/_.=,:\-])", run)
            elif not mono and len(run) >= 15:
                pieces = re.split(r"(?<=[@_./=\-:])", run)
            best = max([best] + [sum(_ch(c, mono) for c in x) for x in pieces])
    return best


NUMERIC = re.compile(r"[\d.\s/%\[\],+\-–—（）()]*|放行|脱敏|摘要|阻断|转人工|—")
LINE_BP = TEXT_WIDTH_CM / 2.54 * 72  # 版心宽度（bp）
TABLE_SIZES = [(r"\small", 10.5), (r"\footnotesize", 9.0), (r"\scriptsize", 7.5)]  # 五号、小五、六号


def _atomic(cell: str) -> bool:
    """不希望被折行的单元格：数字、处置名称、不超过 6 个汉字宽的短语，以及不含汉字的短串（如置信区间）。"""
    c = cell.strip()
    u = vis_len(c)
    return bool(NUMERIC.fullmatch(c)) or u <= 12.5 or (u <= 20 and not any(ord(ch) > 0x2E80 for ch in c))


BR = re.compile(r"\s*<br\s*/?>\s*")  # 单元格内的强制换行


def layout_columns(rows: list[list[str]], fs: float, colsep: float, strict: bool = True) -> tuple[list[float], list[bool], float, float] | None:
    """给定字号，求各列宽度（bp）。返回（列宽，各列是否居中，单元格最多折成几行，平均每行表格占几行文字）；放不下时返回 None。

    做法：每列先取“不能再窄”的宽度（表头不被拆散、短单元格不折行、最长的西文串放得下、长文字每行至少五个字），
    剩余宽度每次分一小份给“能让整张表变得最矮”的那一列（几列并列决定行高时一起加宽），直到没有折行或宽度用完。
    strict=False 时放宽“短单元格不折行”的要求。单元格里的 <br> 是强制换行，各段分别计算。
    """
    ncol, total, pad = len(rows[0]), 0.985 * LINE_BP, 2 * colsep + 1.5
    unit = fs / 2
    parts = [[BR.split(c) for c in r] for r in rows]
    lens = [[[vis_len(x) * unit for x in cell] for cell in r] for r in parts]
    mins, centered = [], []
    for j in range(ncol):
        head = max(vis_len(x) for x in parts[0][j])
        # 四个字以上的表头允许排成两行，十个字以上的允许排成三行
        need = head if head <= 8.5 else (max(head / 2 + 0.5, 6) if head <= 20.5 else head / 3 + 0.5)
        for r in parts[1:]:
            for x in r[j]:
                if strict and _atomic(x):
                    need = max(need, vis_len(x))
                else:
                    need = max(need, min(max(token_len(x), 10 if strict else 8), vis_len(x)))
        need = max(need, max(token_len(x) for r in parts for x in r[j]))
        mins.append((need + 0.6) * unit * 1.04 + pad)
        centered.append(all(_atomic(x) or vis_len(x) <= 16 for r in parts[1:] for x in r[j]))
    if sum(mins) > total:
        return None
    width = list(mins)

    def cell_h(i: int, j: int, w: float) -> float:
        return sum(max(1.0, x * 1.07 / (w - pad)) for x in lens[i][j])

    def heights(w: list[float]) -> list[float]:
        return [max(cell_h(i, j, w[j]) for j in range(ncol)) for i in range(len(rows))]

    step = total / 240
    slack = total - sum(width)
    cur = sum(heights(width))
    while slack >= step:
        best_j, best_gain = -1, 1e-9
        for j in range(ncol):
            width[j] += step
            gain = cur - sum(heights(width))
            width[j] -= step
            if gain > best_gain:
                best_j, best_gain = j, gain
        if best_j >= 0:
            width[best_j] += step
            slack -= step
            cur -= best_gain
            continue
        # 没有哪一列单独加宽能让表变矮：把仍在折行、并列决定行高的那些列一起加宽
        hs = heights(width)
        tied = sorted({j for i in range(len(rows)) if hs[i] > 1.0 + 1e-9 for j in range(ncol)
                       if cell_h(i, j, width[j]) >= hs[i] - 1e-9 and any(x * 1.07 > width[j] - pad for x in lens[i][j])})
        if not tied or slack < step * len(tied):
            break
        for j in tied:
            width[j] += step
        slack -= step * len(tied)
        cur = sum(heights(width))
    # 剩余宽度：表很窄时只略微放宽（居中排），否则撑满版心
    target = total if slack < 0.22 * total else min(total, sum(width) + ncol * 14)
    extra = (target - sum(width)) / ncol
    width = [w + extra for w in width]
    hs = heights(width)
    return width, centered, max(max(cell_h(i, j, width[j]) for j in range(ncol)) for i in range(len(rows))), sum(hs) / len(hs)


def choose_layout(rows: list[list[str]], fixed_size: bool = False):
    """为一张表选字号并求列宽，返回（字号命令，字号 pt，列间距 pt，列宽 bp，各列是否居中，平均每行表格占几行文字）。Word 版也用它。"""
    ncol = len(rows[0])
    if any(len(r) != ncol for r in rows):
        raise ValueError(f"表格各行列数不一致：{rows[0]}")
    for k, (size, fs) in enumerate(TABLE_SIZES):
        if k == 0 and fixed_size:
            continue
        colsep = 6 if ncol <= 5 else (5 if ncol <= 7 else 4)
        if k:
            colsep = min(colsep, 5 if k == 1 else 4)
        lay = layout_columns(rows, fs, colsep)
        if k == 1 and (lay is None or lay[2] > 4.5):  # 小五号下短单元格不折行会把长文字列挤得太窄时，放宽这一要求
            loose = layout_columns(rows, fs, colsep, strict=False)
            if loose and (lay is None or loose[3] < lay[3]):
                lay = loose
        # 五号字排得下且折行不多就用五号；否则退到小五（必要时允许短单元格折行）；小五也放不下才用六号
        if lay and (k == 1 or (k == 0 and lay[2] <= 6.01 and lay[3] <= 2.6)):
            return size, fs, colsep, lay[0], lay[1], lay[3]
    size, fs = TABLE_SIZES[-1]
    for colsep in (4, 2.5):
        lay = layout_columns(rows, fs, colsep) or layout_columns(rows, fs, colsep, strict=False)
        if lay:
            return size, fs, colsep, lay[0], lay[1], lay[3]
    raise ValueError(f"表格太宽，六号字也排不下：{rows[0]}")


def table(rows: list[list[str]], ctx: Ctx, caption: str | None, label: str | None, fixed_size: bool = False, allow_float: bool = True) -> str:
    """fixed_size：同一组并排比较的表（附录的用例表）统一用小五号，不随内容多少变字号。
    allow_float=False：表不浮动，紧跟在引出它的那段话后面（附录里一段说明配一张表，浮动会打乱对应关系）。"""
    ncol = len(rows[0])
    size, fs, colsep, width, centered, mean_h = choose_layout(rows, fixed_size)
    cols, heads = [], []
    for j in range(ncol):
        w = f"p{{\\dimexpr {width[j]:.1f}bp-2\\tabcolsep\\relax}}"
        cols.append((r">{\centering\arraybackslash}" if centered[j] else r">{\raggedright\arraybackslash}") + w)
        heads.append(f"\\multicolumn{{1}}{{>{{\\centering\\arraybackslash}}{w}}}{{\\heiti {inline(rows[0][j], ctx)}}}")
    head = " & ".join(heads) + r" \\"
    n_lines = mean_h * len(rows)
    floating = allow_float and bool(caption) and n_lines <= 17  # 不长的表排成浮动体（整张不跨页，放不下时移到下一页页首，正文接着排）
    sizing = size + f"\\linespread{{1.12}}\\selectfont\\setlength{{\\tabcolsep}}{{{colsep}pt}}"
    if floating:
        L = [r"\begin{table}[htbp]", r"\centering", f"\\caption{{{caption}}}\\label{{{label}}}", sizing, r"\begin{tabular}{" + "".join(cols) + "}", r"\toprule", head, r"\midrule"]
    else:
        L = [r"\FloatBarrier", "{" + sizing, r"\begin{longtable}{" + "".join(cols) + "}"]
        if caption:
            L.append(f"\\caption{{{caption}}}\\label{{{label}}}\\\\")
        cont = [f"\\multicolumn{{{ncol}}}{{@{{}}l@{{}}}}{{\\zihao{{5}}续表~\\thetable}}\\\\[3pt]"] if caption else []  # 跨页时在表上方注明“续表”
        L += [r"\toprule", head, r"\midrule", r"\endfirsthead"] + cont + [r"\toprule", head, r"\midrule", r"\endhead"]
    body = rows[1:]
    keep = n_lines <= 17
    for k, r in enumerate(body):
        ctx.in_table = True
        cells = [inline(c, ctx) for c in r]
        ctx.in_table = False
        if cells[0][:1] in ("[", "*"):
            cells[0] = "{}" + cells[0]
        # 行与行之间用 \addlinespace 留一点空（\\[长度] 在定宽列里只对最后一列起作用）
        if k == len(body) - 1:
            end = r" \\"
        elif floating:
            end = r" \\\addlinespace[4pt]"
        else:  # 跨页表：表头后的第一行、末行的前一行不与相邻行分页；没有题注的短表整张不分页
            end = (r" \\*" if keep or k == 0 or k == len(body) - 2 else r" \\") + r"\addlinespace[4pt]"
        L.append(" & ".join(cells) + end)
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"] if floating else [r"\bottomrule", r"\end{longtable}", "}"]
    return "\n".join(L)


CODE_COLS = 84  # 小五号等宽字体下，版心内一行大约能放的西文字符数（汉字按 2 个计）


def _cols(s: str) -> int:
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in s)


def wrap_code(line: str) -> list[str]:
    """把过长的代码行折成几行，续行比原行多缩进 2 格。

    断点优先选在空格、逗号、中文标点之后；不在西文单词或数字串中间断开，续行不以标点开头。
    折行在这里做而不交给 LaTeX，是为了让代码块可以用最朴素的 Verbatim 环境排版。
    """
    if _cols(line) <= CODE_COLS:
        return [line]
    indent = " " * (len(line) - len(line.lstrip(" ")) + 2)
    closing = "，。；、：）)]}》”’,.;:"
    out, cur = [], line
    while _cols(cur) > CODE_COLS:
        width, limit = 0, 0
        for k, ch in enumerate(cur):
            width += 2 if ord(ch) > 0x2E80 else 1
            if width > CODE_COLS:
                break
            limit = k + 1
        floor = len(indent) + 8
        best = 0
        for k in range(limit, floor, -1):  # 断在 cur[:k] 之后
            prev, nxt = cur[k - 1], cur[k] if k < len(cur) else " "
            if nxt in closing:
                continue
            if prev in " ,;，。；、：）" or (ord(prev) > 0x2E80 and prev not in "（“‘《") or (ord(nxt) > 0x2E80 and prev not in "（“‘《(["):
                best = k
                break
        cut = best if best > CODE_COLS // 3 else limit
        out.append(cur[:cut].rstrip())
        cur = indent + cur[cut:].lstrip()
    out.append(cur)
    return out


def code_lines(lines: list[str]) -> str:
    """含数学符号的代码块（算法）：逐行排成等宽文字，符号走数学模式，缩进按行首空格数还原。"""
    out = [r"\begin{codelines}"]
    for l in lines:
        n = len(l) - len(l.lstrip(" "))
        body = re.sub(r" {2,}", lambda m: "\\hspace*{%.1fem}" % (len(m.group()) * 0.5), esc(l.strip()))
        out.append("\\codeline{%.1fem}{%s}" % (n * 0.5, body) if body else r"\codeline{0em}{\mbox{}}")
    out.append(r"\end{codelines}")
    return "\n".join(out)


def code_block(lines: list[str]) -> str:
    lines = [l.replace("\t", "    ") for l in lines]
    for ch in "".join(lines):
        if ord(ch) > 127 and not is_cjk(ch) and ch not in ALLOWED_NON_ASCII and ch not in SYMBOL:
            raise ValueError(f"代码块中有未登记的字符 {ch!r} (U+{ord(ch):04X})")
    if any(ch in SYMBOL for l in lines for ch in l):
        return code_lines(lines)
    body = [w for l in lines for w in wrap_code(l)]
    if any(r"\end{Verbatim}" in l for l in body):
        raise ValueError("代码块中含有 \\end{Verbatim}")
    opt = "[samepage=true]" if len(body) <= 14 else ""  # 不长的代码块整块不跨页
    return "\\begin{Verbatim}" + opt + "\n" + "\n".join(body) + "\n\\end{Verbatim}"


def image_width(path: Path) -> float:
    from PIL import Image
    with Image.open(path) as im:
        w, _ = im.size
    return round(min(1.0, w / 200 * 2.54 / TEXT_WIDTH_CM), 2)


CAPTION = re.compile(r"^\*\*((表|图|算法) ((?:\d+|[A-Z])\.\d+|\d+)[ 　](.*))\*\*$")
IMG = re.compile(r"^!\[.*?\]\((.+?)\)$")


def convert(md_path: Path, ctx: Ctx, mode: str, fig_dir: Path, state: dict) -> str:
    """mode: chapter（正文章，标题带编号）、plain（参考文献之外的无编号章）、appendix、proposal。"""
    lines = md_path.read_text(encoding="utf-8").split("\n")
    out: list[str] = []
    para: list[str] = []
    i, n = 0, len(lines)
    pending_caption: tuple[str, str, str] | None = None  # (kind, number, title)

    after_eq, joinable = False, -1  # joinable：out 的长度等于它时，out 的最后一项是正文段落或行间公式

    def flush():
        nonlocal after_eq, joinable
        if para:
            text = "".join(x.strip() for x in para).strip()
            para.clear()
            if text:
                # 行间公式后面以“其中”“并且”“或者”接着说的话，仍属于同一句，不另起缩进
                lead = r"\noindent " if after_eq and text.startswith(("其中", "并且", "或者")) else ""
                out.append(lead + inline(text, ctx) + "\n")
                after_eq, joinable = False, len(out)

    def take_caption(kind: str):
        nonlocal pending_caption
        if pending_caption and pending_caption[0] == kind:
            c, pending_caption = pending_caption, None
            return c
        return None

    def numbered_caption(kind: str, num: str, title: str) -> tuple[str, str]:
        key = KIND[kind]
        state[key] = state.get(key, 0) + 1
        expect = f"{state['chapter']}.{state[key]}"
        if num != expect:
            raise ValueError(f"{md_path.name}: {kind} {num} 的编号与出现顺序不符（应为 {expect}）")
        label = f"{key}:{num.replace('.', '-')}"
        ctx.labels.add(label)
        ctx.xref = False
        cap = inline(title, ctx)
        ctx.xref = True
        return cap, label

    while i < n:
        s = lines[i].strip()
        if s.startswith("$$") and s.endswith("$$") and len(s) > 4:
            flush()
            if mode != "chapter":
                raise ValueError(f"{md_path.name}: 行间公式只在正文各章里支持")
            state["eq"] = state.get("eq", 0) + 1
            ctx.equations.add(f"{state['chapter']}.{state['eq']}")
            body = check_math(s[2:-2])
            prev = out[-1] if out and joinable == len(out) else ""
            if prev.startswith("\\begin{equation}"):  # 连续的几个公式排进同一个 gather 环境，间距更匀
                out[-1] = "\\begin{gather}" + prev[len("\\begin{equation}"):-len("\\end{equation}\n")] + r" \\ " + body + "\\end{gather}\n"
            elif prev.startswith("\\begin{gather}"):
                out[-1] = prev[:-len("\\end{gather}\n")] + r" \\ " + body + "\\end{gather}\n"
            else:
                if prev:
                    out[-1] = prev.rstrip("\n")  # 公式紧接在引出它的那句话后面，中间不留空行
                out.append("\\begin{equation}" + body + "\\end{equation}\n")
            after_eq, joinable = True, len(out)
            i += 1
            continue
        if s.startswith("```"):
            flush()
            j, code = i + 1, []
            while j < n and not lines[j].strip().startswith("```"):
                code.append(lines[j].rstrip())
                j += 1
            cap = take_caption("算法")
            if cap:
                c, label = numbered_caption("算法", cap[1], cap[2])
                out.append(f"\\begin{{algorithm}}[htbp]\n\\caption{{{c}}}\\label{{{label}}}\n{code_block(code)}\n\\end{{algorithm}}\n")
            else:
                out.append(code_block(code) + "\n")
            i = j + 1
            continue
        if s.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            flush()
            rows, j = [], i
            while j < n and lines[j].strip().startswith("|"):
                if j != i + 1:
                    rows.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                j += 1
            cap = take_caption("表")
            if cap and mode != "proposal":
                c, label = numbered_caption("表", cap[1], cap[2])
                out.append(table(rows, ctx, c, label, fixed_size=mode == "appendix", allow_float=mode != "appendix") + "\n")
            else:
                out.append(table(rows, ctx, None, None, fixed_size=mode != "proposal") + "\n")
            i = j
            continue
        m = IMG.match(s)
        if m:
            flush()
            src = (md_path.parent / m.group(1)).resolve()
            fig_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, fig_dir / src.name)
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            cm = CAPTION.match(lines[j].strip()) if j < n else None
            if not cm or cm.group(2) != "图":
                raise ValueError(f"{md_path.name}: 图片 {src.name} 后面缺少题注")
            if mode == "proposal":
                cap_tex = f"\\caption*{{{esc(cm.group(1))}}}"
            else:
                c, label = numbered_caption("图", cm.group(3), cm.group(4))
                cap_tex = f"\\caption{{{c}}}\\label{{{label}}}"
            out.append(f"\\begin{{figure}}[{'H' if mode == 'proposal' else 'htbp'}]\n\\centering\n\\includegraphics[width={image_width(src)}\\linewidth,height=0.82\\textheight,keepaspectratio]{{figures/{src.name}}}\n{cap_tex}\n\\end{{figure}}\n")
            i = j + 1
            continue
        cm = CAPTION.match(s)
        if cm:
            flush()
            pending_caption = (cm.group(2), cm.group(3), cm.group(4))
            i += 1
            continue
        if s.startswith("#"):
            flush()
            level = len(s) - len(s.lstrip("#"))
            title = s.lstrip("#").strip()
            out.append(heading(level, title, ctx, mode, state, md_path.name))
            i += 1
            continue
        if s == "---":
            flush()
            i += 1
            continue
        if s.startswith(">"):
            flush()
            q = []
            while i < n and lines[i].strip().startswith(">"):
                t = lines[i].strip().lstrip("> ").strip()
                if t:
                    q.append(inline(t, ctx))
                i += 1
            if q and mode != "plain-noquote":
                out.append("\\begin{quote}\\kaishu\n" + "\n\n".join(q) + "\n\\end{quote}\n")
            continue
        if re.match(r"^[-*] ", s) or re.match(r"^\d+\. ", s):
            flush()
            ordered = bool(re.match(r"^\d+\. ", s))
            pat = re.compile(r"^\d+\. (.+)$") if ordered else re.compile(r"^[-*] (.+)$")
            items = []
            while i < n and pat.match(lines[i].strip()):
                t = inline(pat.match(lines[i].strip()).group(1), ctx)
                items.append(r"\item " + ("{}" if t[:1] == "[" else "") + t)
                i += 1
            env = "enumerate" if ordered else "itemize"
            out.append(f"\\begin{{{env}}}\n" + "\n".join(items) + f"\n\\end{{{env}}}\n")
            continue
        if not s:
            flush()
            i += 1
            continue
        para.append(lines[i])
        i += 1
    flush()
    if pending_caption:
        raise ValueError(f"{md_path.name}: 题注“{pending_caption}”后面没有对应的表、图或代码块")
    return "\n".join(out)


CN_NUM = "一二三四五六七八九十"


def heading(level: int, title: str, ctx: Ctx, mode: str, state: dict, fname: str) -> str:
    ctx.xref = False
    try:
        if mode == "proposal":
            cmd = {1: None, 2: "section", 3: "subsection"}[min(level, 3)]
            return "" if cmd is None else f"\\{cmd}*{{{inline(title, ctx)}}}\n"
        if mode == "appendix":
            if level == 1:
                return ""
            m = re.match(r"^附录 ([A-Z]) (.+)$", title)
            if level == 2 and m:
                state.update(chapter=m.group(1), tab=0, fig=0, alg=0, section=0)
                return f"\\FloatBarrier\n\\section{{{inline(m.group(2), ctx)}}}\n\\setcounter{{table}}{{0}}\\setcounter{{figure}}{{0}}\\setcounter{{algorithm}}{{0}}\n"
            m = re.match(r"^([A-Z])\.(\d+) (.+)$", title)
            if level == 3 and m:
                state["section"] += 1
                if m.group(1) != state["chapter"] or int(m.group(2)) != state["section"]:
                    raise ValueError(f"{fname}: 附录小节编号不连续：{title}")
                return f"\\subsection{{{inline(m.group(3), ctx)}}}\n"
            raise ValueError(f"{fname}: 无法识别的附录标题：{title}")
        if mode in ("plain", "plain-noquote"):
            t = inline(title, ctx)
            if len(title) == 2:  # 两个字的标题（致谢）中间空一格
                t = title[0] + "\\hskip\\ccwd{}" + title[1]
            return f"\\chapter{{{t}}}\n"  # 后置部分的章不编号，文档类自动写入目录和页眉
        if level == 1:
            m = re.match(r"^第 (\d+) 章 (.+)$", title)
            if not m:
                raise ValueError(f"{fname}: 章标题格式应为“第 N 章 标题”：{title}")
            state["chapter_no"] = state.get("chapter_no", 0) + 1
            if int(m.group(1)) != state["chapter_no"]:
                raise ValueError(f"{fname}: 章编号不连续：{title}")
            state.update(chapter=m.group(1), tab=0, fig=0, alg=0, eq=0, section=0, subsection=0)
            return f"\\chapter{{{inline(m.group(2), ctx)}}}\n"
        if level == 2:
            m = re.match(r"^(\d+)\.(\d+) (.+)$", title)
            state["section"] += 1
            state["subsection"] = 0
            if not m or m.group(1) != state["chapter"] or int(m.group(2)) != state["section"]:
                raise ValueError(f"{fname}: 节编号不连续：{title}")
            return f"\\section{{{inline(m.group(3), ctx)}}}\n"
        m = re.match(r"^(\d+)\.(\d+)\.(\d+) (.+)$", title)
        state["subsection"] += 1
        if not m or int(m.group(2)) != state["section"] or int(m.group(3)) != state["subsection"]:
            raise ValueError(f"{fname}: 小节编号不连续：{title}")
        return f"\\subsection{{{inline(m.group(4), ctx)}}}\n"
    finally:
        ctx.xref = True


COMMON = r"""
% ---------- 本文用到的命令 ----------
\DeclareRobustCommand{\code}[1]{\texttt{#1}}                    % 行内代码
% 代码块：朴素的 Verbatim，过长的行在生成 .tex 时已经折好
\fvset{fontsize=\footnotesize, frame=single, rulecolor=\color{black!35}, framesep=5pt, baselinestretch=1.1}
% 含数学符号的代码块（算法）：逐行排版，第一个参数是该行的缩进
\newenvironment{codelines}{\par\begingroup\footnotesize\ttfamily\linespread{1.15}\selectfont\setlength{\parindent}{0pt}\setlength{\parskip}{0pt}\raggedright}{\par\endgroup}
\newcommand{\codeline}[2]{\hangindent=\dimexpr #1+2em\relax\hangafter=1\noindent\hspace*{#1}#2\par}
"""

# 论文：在 cquthesis 文档类之上补充的设置
STYLE = r"""% 本文在 cquthesis 文档类（重庆大学毕业论文 LaTeX 模板）之上补充的设置。
% 页边距、页眉页脚、各级标题与题注的格式、封面和声明页都由文档类规定，这里不改；
% 这里只加载本文另外用到的宏包、定义本文用到的命令，并处理两处与本文内容有关的细节（等宽字体、宽表字号）。
\usepackage{float,fancyvrb,placeins}
\graphicspath{{figures/}}

% 文档类加载的 courier 宏包在 XeLaTeX 下没有对应的字体，等宽字体改回 Latin Modern Mono
\renewcommand{\ttdefault}{lmtt}

% 数学字体：用 Times 风格的 TeX Gyre Termes Math，与正文西文字体一致（TeX Live 自带）
\usepackage{unicode-math}
\setmathfont{texgyretermes-math.otf}

% 表格：文档类把 longtable 一律排成五号字、列间距 12pt。本文有 8、9 列的结果表，五号字排不下，
% 所以列数不多的表仍用五号字，列数多的表由各表自行指定更小的字号；列间距取 LaTeX 的默认值。
\makeatletter
\let\LT@array\cqu@LT@array
\makeatother
\setlength{\tabcolsep}{6pt}
\setlength{\LTcapwidth}{\linewidth}
\setlength{\LTpre}{8pt}
\setlength{\LTpost}{8pt}
\setlist{nosep,leftmargin=2em,itemsep=2pt}
\setlength{\emergencystretch}{3em}

% ---------- 按现行规范对模板做的调整 ----------
% cquthesis 依据的是 2007 年版的撰写规范。学校现行的是《重庆大学普通本科毕业论文（设计）撰写规范化要求（2023 年修订）》，
% 下面几处按现行规范调整（只在这里覆盖模板的设置，不改模板文件）：论文类别的名称、下边距、题注的间隔、
% 摘要在目录中的名称与关键词的分隔符、封面校徽的大小。
\makeatletter
\def\cqu@thesistypenameCN{重庆大学本科学生毕业论文（设计）}
\def\cqu@thesistypenameEN{Undergraduate Thesis (Design) of Chongqing University}
\let\cqu@thesisname\cqu@thesistypenameCN
\def\cqu@cabstract@tocname{摘要}
\def\cqu@eabstract@tocname{ABSTRACT}
\def\cqu@ckeywords@separator{；}
\def\cqu@ekeywords@separator{; }
\patchcmd{\make@cover@CN}{width=6cm}{width=3.5cm}{}{\PackageWarning{thesis-style}{cover patch (CN) failed}}
\patchcmd{\make@cover@EN}{width=5cm}{width=3.5cm}{}{\PackageWarning{thesis-style}{cover patch (EN) failed}}
\patchcmd{\make@cover@EN}{\zihao{-2}\cqu@thesistypenameEN}{\zihao{3}\cqu@thesistypenameEN}{}{\PackageWarning{thesis-style}{cover patch (EN title) failed}}
\makeatother
\geometry{bottom=40mm}
\captionsetup{labelsep=quad}
% 声明页用到的方框和可断行的下划线
\newcommand{\checkbox}{\raisebox{-0.15ex}{\framebox[1em]{\rule{0pt}{0.72em}}}}

% 算法：带上下横线的浮动体，编号方式与图表一致（章号.序号）
\floatstyle{ruled}
\newfloat{algorithm}{H}{loa}[chapter]
\floatname{algorithm}{算法}
\renewcommand{\thealgorithm}{\thechapter.\arabic{algorithm}}
\captionsetup[algorithm]{justification=raggedright,singlelinecheck=false}
""" + COMMON

THESIS_MAIN = r"""% !TEX program = xelatex
% 由 scripts/build_latex.py 从 thesis/*.md 生成。编译：latexmk -xelatex main.tex
%
% 文档类 cquthesis 是重庆大学毕业论文 LaTeX 模板（CTAN，LPPL 1.3），type=bachelor 为本科。
% printmode=twoside：双面版式（学校现行规范要求双面打印），偶数页页眉为论文类别名、奇数页页眉为章名，
%   每章从奇数页开始，blankleft 使因此产生的空白页不带页眉页脚。只要单面的电子版时改成 printmode=oneside。
% seriftoc：目录一级条目用黑体四号、二级用黑体五号。
\documentclass[type=bachelor,printmode=twoside,blankleft,seriftoc,bilinguallist=off]{cquthesis}
\input{thesis-style}
\input{chapters/info}

\begin{document}
\makecover          % 中、英文封面

\frontmatter
\makeabstract       % 中、英文摘要
\tableofcontents

\mainmatter
\hyphenpenalty=10000 \exhyphenpenalty=10000   % 中文正文里夹的西文词不用连字符断开
__CHAPTERS__

\backmatter         % 后置部分的顺序按现行规范：参考文献、附录、致谢、原创性声明和使用授权书
\input{chapters/references}

\appendix
\input{chapters/appendix}

\input{chapters/acknowledgements}
\input{chapters/declaration}
\end{document}
"""

DECLARATION = r"""% 原创性声明和使用授权书。文字按学校现行规范中的固定表单整理，签字前请对照学院下发的模版核对一遍。
\clearpage
\phantomsection
\addcontentsline{toc}{chapter}{原创性声明和使用授权书}
\thispagestyle{empty}
\begin{center}\sffamily\heiti\zihao{3} 原创性声明\end{center}

郑重声明：所呈交的论文（设计）《\CJKunderline{__TITLE_CN__}》，是本人在导师的指导下，独立进行研究取得的成果。除论文（设计）中已经标注引用的内容外，本论文（设计）不包含其他人或集体已经发表或撰写过的作品成果。对本文的研究做出贡献的个人和集体，均已在文中以明确方式标明。本人完全意识到本声明的法律后果，并承诺因本声明而产生的法律结果由本人承担。

\vspace{\baselineskip}
\noindent 论文（设计）作者签名：\underline{\hspace{7em}}

\noindent 日期：\underline{\hspace{7em}}

\vspace{2\baselineskip}
\begin{center}\sffamily\heiti\zihao{3} 使用授权书\end{center}

本论文（设计）作者完全了解学校有关保留、使用论文（设计）的规定，同意学校保留并向国家有关部门或机构送交论文（设计）复印件和电子版，允许论文（设计）被查阅和借阅。本人授权重庆大学将本论文（设计）的全部或部分内容编入有关数据库进行检索，可以采用影印、缩印或扫描等复制方式保存和汇编本论文（设计）。

本论文（设计）属于：

保\hskip\ccwd 密\ \checkbox\quad 在\underline{\hspace{3em}}年解密后适用本授权书

不保密\ \checkbox

\vspace{2\baselineskip}
\noindent\begin{tabular*}{\textwidth}{@{}l@{\extracolsep{\fill}}l@{}}
论文（设计）作者签名：\underline{\hspace{7em}} & 指导教师签名：\underline{\hspace{7em}} \\[1.2em]
日期：\underline{\hspace{7em}} & 日期：\underline{\hspace{7em}}
\end{tabular*}
"""

INFO = r"""% 封面信息与中英文摘要。姓名、学号、指导教师、专业、学院需本人填写：把 \mbox{} 换成相应内容
% （\mbox{} 是占位用的空盒子，模板不接受完全留空的姓名、学号和指导教师）。
% 来源：thesis/00-摘要.md
\cqusetup{%
  ctitle = {__TITLE_CN__},
  etitle = {__TITLE_EN__},
  cauthor = {\mbox{}},        % 姓名
  eauthor = {\mbox{}},        % 姓名拼音
  studentid = {\mbox{}},      % 学号
  csupervisor = {\mbox{}},    % 指导教师姓名与职称，如 {张三~~教授}
  esupervisor = {\mbox{}},    % 指导教师姓名拼音，如 {Prof.~San Zhang}
  cassistsupervisor = {},
  cextrasupervisor = {},
  eassistsupervisor = {},
  cmajor = {\mbox{}},         % 专业
  emajor = {\mbox{}},         % 专业英文名称
  cdepartment = {},    % 学院，如 {计算机学院}（封面落款为“重庆大学计算机学院”）
  edepartment = {\mbox{}},    % 学院英文名称
  mycdate = {20\hskip1.5\ccwd 年\hskip\ccwd 月},   % 封面日期，如 {2027年6月}
  myedate = {\mbox{}},  % 英文封面日期，如 {June, 2027}
}

\begin{cabstract}
__ABSTRACT_CN__
\end{cabstract}
\ckeywords{__KEYWORDS_CN__}

\begin{eabstract}
__ABSTRACT_EN__
\end{eabstract}
\ekeywords{__KEYWORDS_EN__}
"""

TEMPLATE = ROOT / "scripts" / "cqu-template"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


COVER_TITLE = "多智能体协作中的敏感数据|泄露检测研究与实现"  # 封面上中文题目的断行位置（“|”处），二号字一行排不下


def split_title(title: str) -> str:
    if COVER_TITLE.replace("|", "") != title:
        raise ValueError("论文题目改了：请同步修改 COVER_TITLE 里的断行位置")
    return "\\\\".join(esc(x) for x in COVER_TITLE.split("|"))


def abstract_parts(lines: list[str], kw_pat: str, sep: str, ctx: Ctx, tmp: Path) -> tuple[str, str]:
    body = [l for l in lines if not l.startswith("#") and not re.match(kw_pat, l.strip())]
    kw_line = next(l.strip() for l in lines if re.match(kw_pat, l.strip()))
    kws = [k.strip() for k in re.sub(kw_pat, "", kw_line).split(sep) if k.strip()]
    if any("," in k for k in kws):
        raise ValueError(f"关键词里不能含英文逗号：{kws}")
    write(tmp, "\n".join(body))
    tex = convert(tmp, ctx, "plain", tmp.parent / "figures", {})
    tmp.unlink()
    return tex.strip(), ",".join(esc(k) for k in kws)


def build_thesis() -> Path:
    th, out = ROOT / "thesis", ROOT / "thesis" / "latex"
    if out.exists():
        shutil.rmtree(out)
    ctx, fig = Ctx(), out / "figures"
    state: dict = {}
    chapters = ["01-绪论", "02-相关技术与研究现状", "03-泄露路径模型", "04-检测与处置系统设计", "05-系统实现", "06-实验与分析", "07-总结与展望"]
    inputs = []
    for k, name in enumerate(chapters, 1):
        write(out / "chapters" / f"ch{k:02d}.tex", f"% 来源：thesis/{name}.md\n" + convert(th / f"{name}.md", ctx, "chapter", fig, state))
        inputs.append(f"\\input{{chapters/ch{k:02d}}}")
    # 封面信息与摘要
    lines = (th / "00-摘要.md").read_text(encoding="utf-8").split("\n")
    cut = lines.index("---")
    title_cn, title_en = lines[0].lstrip("# ").strip(), next(l for l in lines[cut:] if l.startswith("# ")).lstrip("# ").strip()
    abs_cn, kw_cn = abstract_parts(lines[:cut], r"^\*\*关键词\*\*[:：]\s*", "；", ctx, out / "_tmp.md")
    abs_en, kw_en = abstract_parts(lines[cut + 1:], r"^\*\*Keywords\*\*[:：]\s*", ";", ctx, out / "_tmp.md")
    info = INFO
    for key, val in (("__TITLE_CN__", split_title(title_cn)), ("__TITLE_EN__", esc(title_en)), ("__ABSTRACT_CN__", abs_cn), ("__KEYWORDS_CN__", kw_cn),
                     ("__ABSTRACT_EN__", abs_en), ("__KEYWORDS_EN__", kw_en)):
        info = info.replace(key, val)
    write(out / "chapters" / "info.tex", info)
    # 参考文献
    refs = []
    for l in (th / "参考文献.md").read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^\[(\d+)\] (.+)$", l.strip())
        if m:
            ctx.labels.add(f"ref{m.group(1)}")
            refs.append(f"\\bibitem{{ref{m.group(1)}}} {esc_ref(m.group(2))}")
    if [int(re.search(r'ref(\d+)', r).group(1)) for r in refs] != list(range(1, len(refs) + 1)):
        raise ValueError("参考文献编号不连续")
    write(out / "chapters" / "references.tex", "% 来源：thesis/参考文献.md（GB/T 7714 著录，按首次引用顺序编号）\n\\cleardoublepage\\phantomsection\n\\addcontentsline{toc}{chapter}{参考文献}\n"
          f"{{\\zihao{{5}}\n\\begin{{thebibliography}}{{{len(refs)}}}\n" + "\n\n".join(refs) + "\n\\end{thebibliography}\n}")
    # 致谢稿开头的“说明”是写给学生看的提示（引用块），不排进成品
    write(out / "chapters" / "acknowledgements.tex", "% 来源：thesis/致谢.md（开头的说明性引用块不排进成品）\n" + convert(th / "致谢.md", ctx, "plain-noquote", fig, state))
    write(out / "chapters" / "appendix.tex", "% 来源：thesis/附录.md\n\\chapter{附\\hskip\\ccwd{}录}\n\n" + convert(th / "附录.md", ctx, "appendix", fig, state))
    write(out / "chapters" / "declaration.tex", DECLARATION.replace("__TITLE_CN__", esc(title_cn)))
    write(out / "thesis-style.tex", STYLE)
    write(out / "main.tex", THESIS_MAIN.replace("__CHAPTERS__", "\n".join(inputs)))
    write(out / "README.md", README_TEX)
    write(out / ".gitignore", GITIGNORE)
    for name in ("cquthesis.cls", "cquthesis.cfg"):
        shutil.copyfile(TEMPLATE / name, out / name)
    shutil.copyfile(TEMPLATE / "CQUbadge.pdf", fig / "CQUbadge.pdf")
    check_refs(ctx)
    return out


def esc_ref(text: str) -> str:
    """参考文献条目：网址和 DOI 很长，在斜杠、圆点等处允许换行。"""
    text = re.sub(r"“([!-~ ]+)”", r"``\1''", text)  # 西文题名里的引号用西文字体的弯引号（“”在 xeCJK 下是全角的中文引号）
    parts = re.split(r"(https?://[^\s，。]+|\b10\.\d{4,}/[^\s，。]+)", text)
    return _ref_fix("".join(re.sub(r"(/|\\_|\.|=|-|\?|&)(?=[A-Za-z0-9\\])", r"\1\\allowbreak{}", esc(p)) if k % 2 else esc(p) for k, p in enumerate(parts)))


def _ref_fix(tex: str) -> str:
    """两处细节：汉字之间有意留的空格（标准名称“信息安全技术 个人信息安全规范”）在 xeCJK 下会被吃掉，换成控制空格；
    标准号（GB/T 35273--2020）不在中间断行。"""
    tex = re.sub(r"(?<=[\u4e00-\u9fff]) (?=[\u4e00-\u9fff])", r"\\ ", tex)
    return re.sub(r"(GB/T \d+—\d+)", r"\\mbox{\1}", tex)


# 开题报告：不套论文模板，用 ctexart 的通用版式
PROPOSAL_STYLE = r"""% 开题报告的版式（论文正文套用重庆大学模板，开题报告以学院下发的表格为准，这里只是通用版式）
\usepackage[top=3cm,bottom=2.5cm,left=3cm,right=2.5cm]{geometry}
\usepackage{graphicx,booktabs,longtable,array,float,enumitem,amsmath,amssymb,xcolor,fancyvrb,placeins}
\usepackage{caption}
\usepackage[hidelinks]{hyperref}
\IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{%
  \setmainfont{texgyretermes}[Extension=.otf, UprightFont=*-regular, BoldFont=*-bold, ItalicFont=*-italic, BoldItalicFont=*-bolditalic]}
\linespread{1.35}
\setlength{\parindent}{2em}
\setlength{\LTcapwidth}{\linewidth}
\setlength{\LTpre}{6pt}
\setlength{\LTpost}{8pt}
\setlist{nosep,leftmargin=2em,itemsep=2pt}
\captionsetup{font=small,labelsep=quad,skip=6pt}
\pagestyle{plain}
\setlength{\emergencystretch}{3em}
""" + COMMON

PROPOSAL_MAIN = r"""% !TEX program = xelatex
% 由 scripts/build_latex.py 从 docs/开题报告.md 生成。编译：latexmk -xelatex proposal.tex
\documentclass[UTF8,a4paper,zihao=-4]{ctexart}
\input{thesis-style}
\ctexset{section={format=\heiti\zihao{4}, beforeskip=14pt, afterskip=8pt}, subsection={format=\heiti\zihao{-4}, beforeskip=10pt, afterskip=6pt}}
\begin{document}
\begin{center}
{\heiti\zihao{3} __TITLE__}
\end{center}
\vspace{6pt}

__BODY__

\end{document}
"""


def build_proposal() -> Path:
    src, out = ROOT / "docs" / "开题报告.md", ROOT / "docs" / "latex"
    if out.exists():
        shutil.rmtree(out)
    ctx = Ctx(literal_cites=True)
    ctx.xref = False
    lines = src.read_text(encoding="utf-8").split("\n")
    title = lines[0].lstrip("# ").strip()
    # 文末的参考文献逐条排成悬挂缩进的段落
    body_lines, refs = [], []
    for l in lines[1:]:
        m = re.match(r"^\[(\d+)\] (.+)$", l.strip())
        (refs if m else body_lines).append(l)
    tmp = src.parent / "_tmp_proposal.md"
    write(tmp, "\n".join(body_lines))
    orig_plain = globals()["plain"]
    globals()["plain"] = lambda text, c: esc(text)  # 开题报告的图表不自动编号，“图 1”保持字面
    try:
        body = convert(tmp, ctx, "proposal", out / "figures", {})
    finally:
        globals()["plain"] = orig_plain
        tmp.unlink()
    ref_tex = "{\\small\\setlength{\\parindent}{0pt}\n" + "\n\n".join(f"\\hangindent=2em\\hangafter=1 {esc(r.strip())}" for r in refs) + "\n\n}"
    write(out / "thesis-style.tex", PROPOSAL_STYLE)
    write(out / ".gitignore", GITIGNORE)
    write(out / "proposal.tex", PROPOSAL_MAIN.replace("__TITLE__", esc(title)).replace("__BODY__", body + "\n\n" + ref_tex))
    return out


README_TEX = """# LaTeX 工程（重庆大学本科毕业论文）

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

打开 `chapters/info.tex`，在 `\\cqusetup{...}` 里填上姓名、学号、指导教师、专业、学院和日期（把占位的 `\\mbox{}` 换成内容）。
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
"""


GITIGNORE = ("# 编译产生的中间文件不入库；成品 PDF 由 scripts/build_pdf.sh 复制到上一级目录\n*.aux\n*.log\n*.toc\n*.out\n*.loa\n*.lof\n*.lot\n*.equ\n*.thm\n"
             "*.fls\n*.fdb_latexmk\n*.xdv\n*.pdf\n!figures/CQUbadge.pdf\n_prev/\n")


def check_refs(ctx: Ctx) -> None:
    missing = sorted({f"{text}（{label}）" for label, text in ctx.refs if label not in ctx.labels})
    if missing:
        raise ValueError(f"正文引用了不存在的图表：{missing}")
    bad_eq = sorted(set(ctx.eq_refs) - ctx.equations)
    if bad_eq:
        raise ValueError(f"正文引用了不存在的公式：{bad_eq}（现有 {sorted(ctx.equations)}）")
    bad = sorted({n for n in ctx.cites if f"ref{n}" not in ctx.labels}, key=int)
    if bad:
        raise ValueError(f"正文引用了不存在的文献：{bad}")


def static_check(folder: Path) -> list[str]:
    """不依赖 TeX 的静态检查：语法结构（花括号、环境配对）、标签、引用、图片文件、未转义的特殊字符。"""
    from pylatexenc.latexwalker import LatexEnvironmentNode, LatexMacroNode, LatexWalker

    problems, labels, refs, cites, bibs = [], set(), [], [], set()
    for f in sorted(folder.rglob("*.tex")):
        raw = f.read_text(encoding="utf-8")
        # 代码块内容原样输出，不参与语法检查
        text = re.sub(r"\\begin\{Verbatim\}(\[[^\]]*\])?.*?\\end\{Verbatim\}", lambda m: "\n" * m.group().count("\n"), raw, flags=re.S)
        if text.count("{") - text.count(r"\{") != text.count("}") - text.count(r"\}"):
            problems.append(f"{f.name}: 花括号不配对")
        begins, ends = re.findall(r"\\begin\{(\w+\*?)\}", raw), re.findall(r"\\end\{(\w+\*?)\}", raw)
        if sorted(begins) != sorted(ends):
            problems.append(f"{f.name}: \\begin 与 \\end 不配对 {set(begins) ^ set(ends)}")
        try:
            nodes, _, _ = LatexWalker(text, tolerant_parsing=False).get_latex_nodes()

            def walk(ns, depth=0):
                for nd in ns or []:
                    if isinstance(nd, LatexEnvironmentNode):
                        walk(nd.nodelist, depth + 1)
                    elif isinstance(nd, LatexMacroNode) and nd.nodeargd and nd.nodeargd.argnlist:
                        for a in nd.nodeargd.argnlist:
                            if a is not None and hasattr(a, "nodelist"):
                                walk(a.nodelist, depth + 1)
            walk(nodes)
        except Exception as ex:  # noqa: BLE001
            problems.append(f"{f.name}: 语法解析失败 {str(ex)[:160]}")
        if f.parent.name == "chapters" or f.name == "proposal.tex":  # 转换生成的正文：检查有没有漏掉转义的特殊字符
            in_setup = f.name == "info.tex"  # \\cqusetup 里每行末尾带注释，不参与检查
            for k, line in enumerate(text.split("\n"), 1):
                if in_setup:
                    in_setup = not line.startswith(r"\begin{cabstract}")
                    continue
                if line.lstrip().startswith("%"):
                    continue
                body = re.sub(r"\$[^$]*\$|\\begin\{(equation|gather)\}.*?\\end\{(equation|gather)\}", "", line)
                if re.search(r"(?<!\\)[#^%]", body):
                    problems.append(f"{f.name}:{k}: 未转义的 #、^ 或 %：{line[:60]}")
                if re.search(r"(?<!\\)_", re.sub(r"\\(label|ref|cite|upcite|input|bibitem)\{[^}]*\}|\\includegraphics(\[[^\]]*\])?\{[^}]*\}", "", body)):
                    problems.append(f"{f.name}:{k}: 未转义的 _：{line[:60]}")
        labels |= set(re.findall(r"\\label\{([^}]+)\}", raw))
        bibs |= set(re.findall(r"\\bibitem\{([^}]+)\}", raw))
        refs += re.findall(r"\\ref\{([^}]+)\}", raw)
        for c in re.findall(r"\\(?:up)?cite\{([^}]+)\}", raw):
            cites += [x for x in c.split(",") if "#" not in x]
        for g in re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", raw):
            if not (folder / g).exists():
                problems.append(f"{f.name}: 图片不存在 {g}")
        for inp in re.findall(r"\\input\{([^}]+)\}", raw):
            if not (folder / (inp + ".tex")).exists():
                problems.append(f"{f.name}: \\input 的文件不存在 {inp}")
    problems += [f"引用了未定义的标签 {r}" for r in sorted(set(refs) - labels)]
    problems += [f"引用了未定义的文献 {c}" for c in sorted(set(cites) - bibs)]
    unused = sorted(bibs - set(cites), key=lambda x: int(x[3:]))
    if unused:
        problems.append(f"文献未被引用：{unused}")
    return problems


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "thesis"
    folders = []
    if what in ("thesis", "all"):
        folders.append(build_thesis())
    if what in ("proposal", "all"):
        folders.append(build_proposal())
    if what == "check":
        folders = [ROOT / "thesis" / "latex", ROOT / "docs" / "latex"]
    for folder in folders:
        if not folder.exists():
            continue
        probs = static_check(folder)
        n_tex = len(list(folder.rglob("*.tex")))
        print(f"{folder.relative_to(ROOT)}: {n_tex} 个 .tex，{len(list((folder / 'figures').glob('*')))} 幅图，静态检查问题 {len(probs)} 个")
        for p in probs[:40]:
            print("  -", p)
        if probs:
            sys.exit(1)
