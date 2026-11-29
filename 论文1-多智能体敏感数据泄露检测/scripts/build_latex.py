"""把 Markdown 稿件转换为 LaTeX 工程（XeLaTeX + ctex）。

用法：
  python scripts/build_latex.py thesis     # 生成 thesis/latex/（main.tex、chapters/*.tex、figures/）
  python scripts/build_latex.py proposal   # 生成 docs/latex/（proposal.tex、figures/）
  python scripts/build_latex.py check      # 只对已生成的 .tex 做静态检查

论文各章的 Markdown 是内容的上游：实验重跑后先由 scripts/sync_tables.py 把数据表写进 Markdown，再运行本脚本
得到 LaTeX。版式集中在 thesis/latex/thesis-style.tex，学校有 LaTeX 模板时把 \\input{chapters/...} 这些行
挪进模板的主文件即可。编译：在 thesis/latex/ 下运行 `latexmk -xelatex main.tex`（或在 Overleaf 里把编译器
选成 XeLaTeX）。

转换时顺带做一致性检查：章节、图、表、算法的编号必须与 LaTeX 自动编号一致，表格各行列数一致，
正文引用的图表与文献都有对应的标签，否则直接报错。
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_WIDTH_CM = 15.5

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


INLINE = re.compile(r"(`[^`\n]+`|\*\*.+?\*\*|(?<![*\w])\*[^*\s][^*]*\*(?![*\w])|(?<!^)\[\d+\](?:\[\d+\])*|(?<![A-Za-z0-9_])[Ke]_(?:\{[^}]+\}|[a-z0-9])(?![A-Za-z0-9_]))")
XREF = re.compile(r"(表|图|算法) (\d+|[A-Z])-(\d+)")
KIND = {"表": "tab", "图": "fig", "算法": "alg"}


class Ctx:
    def __init__(self, literal_cites: bool = False):
        self.labels: set[str] = set()
        self.refs: list[tuple[str, str]] = []
        self.cites: list[str] = []
        self.literal_cites = literal_cites
        self.xref = True
        self.in_table = False


def inline(text: str, ctx: Ctx) -> str:
    out = []
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) > 2:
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
                out.append(r"\upcite{" + ",".join(f"ref{n}" for n in nums) + "}")
        elif re.fullmatch(r"[Ke]_(\{[^}]+\}|[a-z0-9])", part):
            out.append(f"${part[0]}_{{{part[2:].strip('{}')}}}$")
        else:
            out.append(plain(part, ctx))
    return "".join(out)


LONG_TOKEN = re.compile(r"([!-~]{15,})")


def esc_cell(text: str) -> str:
    """表格单元格里的文字：很长的西文串（邮箱、键值对等）在分隔符后允许换行，避免撑出列宽。"""
    parts = LONG_TOKEN.split(text)
    return "".join(re.sub(r"(@|\\_|\.|/|=|-|:)(?=[A-Za-z0-9\\])", r"\1\\allowbreak{}", esc(p)) if k % 2 else esc(p) for k, p in enumerate(parts))


def plain(text: str, ctx: Ctx) -> str:
    """普通文字：转义，并把“表 6-2”这样的引用换成 \\ref。"""
    if ctx.in_table:
        return esc_cell(text)
    if not ctx.xref:
        return esc(text)
    out, pos = [], 0
    for m in XREF.finditer(text):
        out.append(esc(text[pos:m.start()]))
        label = f"{KIND[m.group(1)]}:{m.group(2)}-{m.group(3)}"
        ctx.refs.append((label, m.group(0)))
        out.append(f"{m.group(1)}~\\ref{{{label}}}")
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def vis_len(s: str) -> float:
    s = re.sub(r"\*\*|`", "", s)
    return sum(2 if ord(ch) > 0x2E80 else 1.1 for ch in s)


NUMERIC = re.compile(r"[\d.\s/%\[\],+\-–—（）()]*|放行|脱敏|摘要|阻断|转人工|—")


LINE_BP = TEXT_WIDTH_CM / 2.54 * 72  # 版心宽度（bp）


def column_fractions(rows: list[list[str]], fs: float) -> tuple[list[float], list[bool]]:
    """按内容分配列宽，返回各列占版心的比例和是否居中。

    短内容的列（数字、处置名称等）按自然宽度给，保证表头不被折成一字一行；其余宽度按内容长度分给文字列。
    """
    ncol = len(rows[0])

    def need(cell: str) -> float:  # 单元格不折行所需的宽度（bp），含两侧列间距
        return vis_len(cell) / 2 * fs + 13

    centered, nat, weight = [], [], []
    for j in range(ncol):
        body = [r[j] for r in rows[1:]]
        c = all(NUMERIC.fullmatch(x.strip()) or vis_len(x) <= 16 for x in body)
        centered.append(c)
        cells = [r[j] for r in rows] if c else [rows[0][j]]
        # 文字列里最长的不可断开的西文串（号码、键值对等）也要放得下
        token = max((len(t) for r in rows for t in re.findall(r"[!-~]+", re.sub(r"`[^`]*`|\*\*", " ", r[j]))), default=0)
        nat.append(min(max([need(x) for x in cells] + [token * 0.55 * fs + 13]), (0.28 if c else 0.42) * LINE_BP))
        lens = sorted(vis_len(r[j]) for r in rows)
        weight.append(min(max(lens[-1] * 0.35 + lens[len(lens) // 2] * 0.65, 4), 60))
    text_cols = [j for j in range(ncol) if not centered[j]]
    width = list(nat)
    total_w = 0.985 * LINE_BP
    if text_cols:
        short_cols = [j for j in range(ncol) if centered[j]]
        room = total_w - sum(width[j] for j in short_cols)
        if room < 0.38 * LINE_BP:  # 短列太多：先把短列收到“表头不折行”的宽度，仍不够再整体压缩
            head = {j: need(rows[0][j]) for j in short_cols}
            excess = sum(max(width[j] - head[j], 0) for j in short_cols)
            want = 0.38 * LINE_BP - room
            if excess > 0:
                f = min(1.0, want / excess)
                for j in short_cols:
                    width[j] -= max(width[j] - head[j], 0) * f
            room = total_w - sum(width[j] for j in short_cols)
            floor = max(sum(nat[j] for j in text_cols), 0.3 * LINE_BP)
            if room < floor:
                scale = total_w / (sum(width[j] for j in short_cols) + floor)
                for j in short_cols:
                    width[j] *= scale
                room = total_w - sum(width[j] for j in short_cols)
        wsum = sum(weight[j] for j in text_cols)
        share = {j: room * weight[j] / wsum for j in text_cols}
        short = [j for j in text_cols if share[j] < nat[j]]
        if short and len(short) < len(text_cols) and sum(nat[j] for j in short) < 0.8 * room:  # 个别文字列放不下长串：先满足它，其余再分
            rest = room - sum(nat[j] for j in short)
            wrest = sum(weight[j] for j in text_cols if j not in short)
            share = {j: (nat[j] if j in short else rest * weight[j] / wrest) for j in text_cols}
        for j in text_cols:
            width[j] = share[j]
    else:
        scale = min(total_w / sum(width), 1.3)
        width = [w * scale for w in width]
    return [w / LINE_BP for w in width], centered


def table(rows: list[list[str]], ctx: Ctx, caption: str | None, label: str | None) -> str:
    ncol = len(rows[0])
    if any(len(r) != ncol for r in rows):
        raise ValueError(f"表格各行列数不一致：{rows[0]}")
    size, fs = (r"\small", 10.5) if ncol <= 5 else ((r"\footnotesize", 9.0) if ncol <= 7 else (r"\scriptsize", 7.5))
    fr, centered = column_fractions(rows, fs)
    cols, heads = [], []
    for j in range(ncol):
        width = f"p{{\\dimexpr {fr[j]:.4f}\\linewidth-2\\tabcolsep\\relax}}"
        cols.append((r">{\centering\arraybackslash}" if centered[j] else r">{\raggedright\arraybackslash}") + width)
        heads.append(f"\\multicolumn{{1}}{{>{{\\centering\\arraybackslash}}{width}}}{{\\heiti {inline(rows[0][j], ctx)}}}")
    head = " & ".join(heads) + r" \\"
    L = ["{" + size, r"\begin{longtable}{" + "".join(cols) + "}"]
    if caption:
        L.append(f"\\caption{{{caption}}}\\label{{{label}}}\\\\")
    L += [r"\toprule", head, r"\midrule", r"\endfirsthead", r"\toprule", head, r"\midrule", r"\endhead"]
    for r in rows[1:]:
        ctx.in_table = True
        cells = [inline(c, ctx) for c in r]
        ctx.in_table = False
        if cells[0][:1] in ("[", "*"):
            cells[0] = "{}" + cells[0]
        L.append(" & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{longtable}", "}"]
    return "\n".join(L)




CODE_COLS = 86  # 小五号等宽字体下，版心内一行大约能放的西文字符数（汉字按 2 个计）


def _cols(s: str) -> int:
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in s)


def wrap_code(line: str) -> list[str]:
    """把过长的代码行折成几行（优先在空格、逗号、中文标点之后断开），续行比原行多缩进 2 格。

    折行在这里做而不交给 LaTeX，是为了让代码块可以用最朴素的 Verbatim 环境排版。
    """
    if _cols(line) <= CODE_COLS:
        return [line]
    indent = " " * (len(line) - len(line.lstrip(" ")) + 2)
    out, cur = [], line
    while _cols(cur) > CODE_COLS:
        width, cut, best = 0, 0, 0
        for k, ch in enumerate(cur):
            width += 2 if ord(ch) > 0x2E80 else 1
            if width > CODE_COLS:
                break
            cut = k + 1
            if ch in " ,;，。；、：）" and k > len(indent) + 8:
                best = k + 1
        cut = best if best > CODE_COLS // 2 else cut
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
    return "\\begin{Verbatim}\n" + "\n".join(body) + "\n\\end{Verbatim}"


def image_width(path: Path) -> float:
    from PIL import Image
    with Image.open(path) as im:
        w, _ = im.size
    return round(min(1.0, w / 200 * 2.54 / TEXT_WIDTH_CM), 2)


CAPTION = re.compile(r"^\*\*((表|图|算法) ((?:\d+|[A-Z])-\d+|\d+)[ 　](.*))\*\*$")
IMG = re.compile(r"^!\[.*?\]\((.+?)\)$")


def convert(md_path: Path, ctx: Ctx, mode: str, fig_dir: Path, state: dict) -> str:
    """mode: chapter（正文章，标题带编号）、plain（参考文献之外的无编号章）、appendix、proposal。"""
    lines = md_path.read_text(encoding="utf-8").split("\n")
    out: list[str] = []
    para: list[str] = []
    i, n = 0, len(lines)
    pending_caption: tuple[str, str, str] | None = None  # (kind, number, title)

    def flush():
        if para:
            text = "".join(x.strip() for x in para).strip()
            para.clear()
            if text:
                out.append(inline(text, ctx) + "\n")

    def take_caption(kind: str):
        nonlocal pending_caption
        if pending_caption and pending_caption[0] == kind:
            c, pending_caption = pending_caption, None
            return c
        return None

    def numbered_caption(kind: str, num: str, title: str) -> tuple[str, str]:
        key = KIND[kind]
        state[key] = state.get(key, 0) + 1
        expect = f"{state['chapter']}-{state[key]}"
        if num != expect:
            raise ValueError(f"{md_path.name}: {kind} {num} 的编号与出现顺序不符（应为 {expect}）")
        label = f"{key}:{num}"
        ctx.labels.add(label)
        ctx.xref = False
        cap = inline(title, ctx)
        ctx.xref = True
        return cap, label

    while i < n:
        s = lines[i].strip()
        if s.startswith("```"):
            flush()
            j, code = i + 1, []
            while j < n and not lines[j].strip().startswith("```"):
                code.append(lines[j].rstrip())
                j += 1
            cap = take_caption("算法")
            if cap:
                c, label = numbered_caption("算法", cap[1], cap[2])
                out.append(f"\\begin{{algorithm}}[H]\n\\caption{{{c}}}\\label{{{label}}}\n{code_block(code)}\n\\end{{algorithm}}\n")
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
                out.append(table(rows, ctx, c, label) + "\n")
            else:
                out.append(table(rows, ctx, None, None) + "\n")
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
            out.append(f"\\begin{{figure}}[H]\n\\centering\n\\includegraphics[width={image_width(src)}\\linewidth,height=0.82\\textheight,keepaspectratio]{{figures/{src.name}}}\n{cap_tex}\n\\end{{figure}}\n")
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
            if q and mode != "skipquote":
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
                return f"\\chapter{{{inline(m.group(2), ctx)}}}\n"
            m = re.match(r"^([A-Z])\.(\d+) (.+)$", title)
            if level == 3 and m:
                state["section"] += 1
                if m.group(1) != state["chapter"] or int(m.group(2)) != state["section"]:
                    raise ValueError(f"{fname}: 附录小节编号不连续：{title}")
                return f"\\section{{{inline(m.group(3), ctx)}}}\n"
            raise ValueError(f"{fname}: 无法识别的附录标题：{title}")
        if mode == "plain":
            t = inline(title, ctx)
            return f"\\chapter*{{{t}}}\n\\addcontentsline{{toc}}{{chapter}}{{{t}}}\n\\markboth{{{t}}}{{{t}}}\n"
        if level == 1:
            m = re.match(r"^第 (\d+) 章 (.+)$", title)
            if not m:
                raise ValueError(f"{fname}: 章标题格式应为“第 N 章 标题”：{title}")
            state["chapter_no"] = state.get("chapter_no", 0) + 1
            if int(m.group(1)) != state["chapter_no"]:
                raise ValueError(f"{fname}: 章编号不连续：{title}")
            state.update(chapter=m.group(1), tab=0, fig=0, alg=0, section=0, subsection=0)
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


STYLE = r"""% 版式设置。学校有 LaTeX 模板时，以模板为准：保留下面“本文用到的命令”一段，其余可删。
\usepackage[top=2.54cm,bottom=2.54cm,left=3cm,right=2.5cm]{geometry}
\usepackage{graphicx,booktabs,longtable,array,float,enumitem,amsmath,amssymb,xcolor,fancyvrb,fancyhdr}
\usepackage{caption}
\usepackage[hidelinks]{hyperref}

% 西文字体：有 Times New Roman 就用它，否则用 TeX 发行版自带的 TeX Gyre Termes（Overleaf 上是后者）
\IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{%
  \setmainfont{texgyretermes}[Extension=.otf, UprightFont=*-regular, BoldFont=*-bold, ItalicFont=*-italic, BoldItalicFont=*-bolditalic]}
% 中文字体由 ctex 按操作系统自动选择（Windows 为中易宋体/黑体，macOS 为华文宋体/黑体，其他为 Fandol）

\linespread{1.35}
\setlength{\parindent}{2em}
\setlength{\LTcapwidth}{\linewidth}
\setlength{\LTpre}{6pt}
\setlength{\LTpost}{8pt}
\setlist{nosep,leftmargin=2em,itemsep=2pt}
\captionsetup{font=small,labelsep=quad,skip=6pt}
\captionsetup[table]{position=top}
\captionsetup[longtable]{position=top}
\pagestyle{plain}
\setcounter{tocdepth}{2}
\setcounter{secnumdepth}{2}
\setlength{\emergencystretch}{3em}

% ---------- 本文用到的命令 ----------
\DeclareRobustCommand{\upcite}[1]{\textsuperscript{\cite{#1}}}  % 上角标形式的文献引用
\DeclareRobustCommand{\code}[1]{\texttt{#1}}                    % 行内代码
\floatstyle{ruled}
\newfloat{algorithm}{H}{loa}
\floatname{algorithm}{算法}
% 代码块：朴素的 Verbatim，过长的行在生成 .tex 时已经折好
\fvset{fontsize=\footnotesize, frame=single, rulecolor=\color{black!35}, framesep=5pt, baselinestretch=1.1}
% 含数学符号的代码块（算法）：逐行排版，第一个参数是该行的缩进
\newenvironment{codelines}{\par\begingroup\footnotesize\ttfamily\linespread{1.15}\selectfont\setlength{\parindent}{0pt}\setlength{\parskip}{0pt}\raggedright}{\par\endgroup}
\newcommand{\codeline}[2]{\hangindent=\dimexpr #1+2em\relax\hangafter=1\noindent\hspace*{#1}#2\par}
"""

THESIS_MAIN = r"""% !TEX program = xelatex
% 由 scripts/build_latex.py 从 thesis/*.md 生成。编译：latexmk -xelatex main.tex
\documentclass[UTF8,a4paper,zihao=-4,openany,oneside]{ctexbook}
\input{thesis-style}
\ctexset{
  chapter={name={第,章}, number=\arabic{chapter}, format=\centering\heiti\zihao{3}, beforeskip=18pt, afterskip=24pt},
  section={format=\heiti\zihao{4}, beforeskip=14pt, afterskip=8pt},
  subsection={format=\heiti\zihao{-4}, beforeskip=10pt, afterskip=6pt},
  appendix={name={附录~,}, number=\Alph{chapter}},
}
\renewcommand{\thefigure}{\thechapter-\arabic{figure}}
\renewcommand{\thetable}{\thechapter-\arabic{table}}
\numberwithin{algorithm}{chapter}
\renewcommand{\thealgorithm}{\thechapter-\arabic{algorithm}}

\begin{document}
\frontmatter
\input{chapters/cover}
\input{chapters/abstract}
\tableofcontents

\mainmatter
__CHAPTERS__

{\small
\input{chapters/references}
}

\input{chapters/acknowledgements}

\appendix
\input{chapters/appendix}

\end{document}
"""

COVER = r"""% 封面与声明页：信息需本人填写，或直接换成学校模板的封面
\begin{titlepage}
\centering
\vspace*{2cm}
{\heiti\zihao{2} （学校名称）\par}
\vspace{0.6cm}
{\heiti\zihao{1} 本科毕业设计（论文）\par}
\vspace{2.5cm}
{\heiti\zihao{-2} __TITLE_CN__\par}
\vspace{0.8cm}
{\zihao{4} __TITLE_EN__\par}
\vfill
{\zihao{4}
\begin{tabular}{rl}
学\qquad 院： & \underline{\makebox[7cm]{}} \\[6pt]
专\qquad 业： & \underline{\makebox[7cm]{}} \\[6pt]
学生姓名： & \underline{\makebox[7cm]{}} \\[6pt]
学\qquad 号： & \underline{\makebox[7cm]{}} \\[6pt]
指导教师： & \underline{\makebox[7cm]{}} \\[6pt]
完成日期： & \underline{\makebox[7cm]{}} \\
\end{tabular}\par}
\vspace{2cm}
\end{titlepage}

\chapter*{原创性声明与使用授权说明}
{\kaishu （此页请替换为学校规定的原创性声明与论文使用授权书，并由本人和指导教师签字。）}
"""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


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
    # 摘要
    lines = (th / "00-摘要.md").read_text(encoding="utf-8").split("\n")
    cut = lines.index("---")
    title_cn, title_en = lines[0].lstrip("# ").strip(), next(l for l in lines[cut:] if l.startswith("# ")).lstrip("# ").strip()
    parts = []
    for seg, head in ((lines[:cut], "摘　要"), (lines[cut + 1:], "Abstract")):
        tmp = out / "_tmp.md"
        write(tmp, "\n".join(l for l in seg if not l.startswith("#")))
        body = convert(tmp, ctx, "plain", fig, state)
        tmp.unlink()
        parts.append(f"\\chapter*{{{head}}}\n\\addcontentsline{{toc}}{{chapter}}{{{head}}}\n\\markboth{{{head}}}{{{head}}}\n\n{body}")
    write(out / "chapters" / "abstract.tex", "% 来源：thesis/00-摘要.md\n" + "\n\n".join(parts))
    write(out / "chapters" / "cover.tex", COVER.replace("__TITLE_CN__", esc(title_cn)).replace("__TITLE_EN__", esc(title_en)))
    # 参考文献
    refs = []
    for l in (th / "参考文献.md").read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^\[(\d+)\] (.+)$", l.strip())
        if m:
            ctx.labels.add(f"ref{m.group(1)}")
            refs.append(f"\\bibitem{{ref{m.group(1)}}} {esc(m.group(2))}")
    if [int(re.search(r'ref(\d+)', r).group(1)) for r in refs] != list(range(1, len(refs) + 1)):
        raise ValueError("参考文献编号不连续")
    write(out / "chapters" / "references.tex", "% 来源：thesis/参考文献.md（GB/T 7714 著录，按首次引用顺序编号）\n\\cleardoublepage\\phantomsection\n\\addcontentsline{toc}{chapter}{参考文献}\n"
          f"\\begin{{thebibliography}}{{{len(refs)}}}\n\\setlength{{\\itemsep}}{{2pt}}\n" + "\n\n".join(refs) + "\n\\end{thebibliography}")
    write(out / "chapters" / "acknowledgements.tex", "% 来源：thesis/致谢.md\n" + convert(th / "致谢.md", ctx, "plain", fig, state))
    write(out / "chapters" / "appendix.tex", "% 来源：thesis/附录.md\n" + convert(th / "附录.md", ctx, "appendix", fig, state))
    write(out / "thesis-style.tex", STYLE)
    write(out / "main.tex", THESIS_MAIN.replace("__CHAPTERS__", "\n".join(inputs)))
    write(out / "README.md", README_TEX)
    write(out / ".gitignore", GITIGNORE)
    check_refs(ctx)
    return out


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
    write(out / "thesis-style.tex", STYLE)
    write(out / ".gitignore", GITIGNORE)
    write(out / "proposal.tex", PROPOSAL_MAIN.replace("__TITLE__", esc(title)).replace("__BODY__", body + "\n\n" + ref_tex))
    return out


README_TEX = """# LaTeX 工程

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

学校有 LaTeX 模板时，把 `main.tex` 里 `\\input{chapters/...}` 这些行挪到模板的主文件中，并在模板导言区加上
`thesis-style.tex` 里“本文用到的命令”一段（`\\upcite`、`\\code`、`algorithm` 与 `codelines` 环境、`\\fvset`）以及 `longtable`、`booktabs`、`float`、`fancyvrb` 等宏包。
图表编号为“章号-序号”（如表 6-2），与正文中的引用一致。
"""


GITIGNORE = "# 编译产生的中间文件不入库；成品 PDF 由 scripts/build_pdf.sh 复制到上一级目录\n*.aux\n*.log\n*.toc\n*.out\n*.loa\n*.fls\n*.fdb_latexmk\n*.xdv\n*.pdf\n_prev/\n"


def check_refs(ctx: Ctx) -> None:
    missing = sorted({f"{text}（{label}）" for label, text in ctx.refs if label not in ctx.labels})
    if missing:
        raise ValueError(f"正文引用了不存在的图表：{missing}")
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
        text = re.sub(r"\\begin\{Verbatim\}.*?\\end\{Verbatim\}", lambda m: "\n" * m.group().count("\n"), raw, flags=re.S)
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
            for k, line in enumerate(text.split("\n"), 1):
                if line.lstrip().startswith("%"):
                    continue
                body = re.sub(r"\$[^$]*\$", "", line)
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
