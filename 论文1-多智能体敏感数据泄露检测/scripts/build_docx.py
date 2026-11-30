"""把 Markdown 稿件导出为排好版的 Word 文档（python-docx）。

用法：
  python scripts/build_docx.py thesis     # 生成 thesis/毕业论文.docx
  python scripts/build_docx.py proposal   # 生成 docs/开题报告.docx

论文的正式稿是 LaTeX 工程（thesis/latex/，套用重庆大学模板 cquthesis）；这里的 Word 版是备用稿，版式按
《重庆大学普通本科毕业论文（设计）撰写规范化要求（2023 年修订）》尽量与之一致：A4 双面；上边距 30 mm、下边距 40 mm、
左右各 25 mm、装订线 10 mm（对称页边距）；偶数页页眉为“重庆大学本科学生毕业论文（设计）”、奇数页页眉为章名，
摘要起用罗马数字页码，正文起用阿拉伯数字页码；正文宋体小四、西文 Times New Roman、行距固定 20 磅；
章标题“1　绪论”黑体三号居中，节黑体小三，小节黑体四号；表格为三线表、五号字，表题在上、图题在下，编号为“章号.序号”；
文献引用为上角标；后置部分的顺序为参考文献、附录、致谢、原创性声明和使用授权书。
目录和页眉里的章名是 Word 的域，打开文档后全选（Ctrl+A）按 F9 更新即可。Word 版没有做到“每章从奇数页开始”，
需要时在各章标题前把分页符改成“奇数页分节符”。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))  # 复用 build_latex.py 里的表格布局
SONG, HEI, KAI, LATIN, MONO, HEI_LATIN, MATH = "宋体", "黑体", "楷体", "Times New Roman", "Courier New", "Arial", "Cambria Math"
BODY_PT, SMALL_PT, CODE_PT = 12, 10.5, 9
TEXT_WIDTH_CM = 15.0
LINE_PT = 20  # 正文行距：固定值 20 磅
THESIS_NAME = "重庆大学本科学生毕业论文（设计）"
TEMPLATE = ROOT / "scripts" / "cqu-template"


def set_font(run, east=SONG, latin=LATIN, size=None, bold=None, italic=None, color=None):
    run.font.name = latin
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for k in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(k), latin)
    rfonts.set(qn("w:eastAsia"), east)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def style_font(style, east, latin, size, bold=False):
    style.font.name = latin
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = False
    style.font.color.rgb = RGBColor(0, 0, 0)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for k in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(k), latin)
    rfonts.set(qn("w:eastAsia"), east)
    for k in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(k)) is not None:
            del rfonts.attrib[qn(k)]


def page_setup(sec) -> None:
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(3.0), Cm(4.0)
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.gutter = Cm(1.0)
    sec.header_distance, sec.footer_distance = Cm(1.6), Cm(1.5)


def setup(doc: Document) -> None:
    page_setup(doc.sections[0])
    st = doc.styles
    style_font(st["Normal"], SONG, LATIN, BODY_PT)
    pf = st["Normal"].paragraph_format
    pf.line_spacing = Pt(LINE_PT)
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.space_before = pf.space_after = Pt(0)
    for name, size, before, after, align in (("Heading 1", 16, 13, 24, WD_ALIGN_PARAGRAPH.CENTER), ("Heading 2", 15, 18, 6, None), ("Heading 3", 14, 12, 8, None)):
        style_font(st[name], HEI, HEI_LATIN, size, bold=False)
        pf = st[name].paragraph_format
        pf.space_before, pf.space_after = Pt(before), Pt(after)
        pf.keep_with_next = True
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.first_line_indent = Pt(0)
        if align is not None:
            pf.alignment = align
    for name in ("List Bullet", "List Number"):
        style_font(st[name], SONG, LATIN, BODY_PT)
    # 打开时提示更新域（目录、页眉章名）
    settings = doc.settings.element
    zoom = settings.find(qn("w:zoom"))
    if zoom is not None and zoom.get(qn("w:percent")) is None:
        zoom.set(qn("w:percent"), "100")
    # 双面：奇偶页页眉不同，页边距对称（装订线在内侧）
    doc.settings.odd_and_even_pages_header_footer = True
    mirror = OxmlElement("w:mirrorMargins")
    if zoom is not None:
        zoom.addnext(mirror)
    else:
        settings.insert(0, mirror)
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    later = ("hdrShapeDefaults", "footnotePr", "endnotePr", "compat", "docVars", "rsids", "mathPr", "attachedSchema", "themeFontLang", "clrSchemeMapping",
             "doNotIncludeSubdocsInStats", "doNotAutoCompressPictures", "forceUpgrade", "captions", "readModeInkLockDown", "smartTagType", "schemaLibrary",
             "shapeDefaults", "doNotEmbedSmartTags", "decimalSymbol", "listSeparator")
    anchor = next((ch for ch in settings if ch.tag.split("}")[1] in later), None)
    if anchor is not None:
        anchor.addprevious(upd)
    else:
        settings.append(upd)


def page_number(sec, fmt: str | None, start: int | None = 1) -> None:
    """页脚居中页码。fmt 为 None 表示这一节不要页码；否则是 Word 的页码格式名（decimal、upperRoman）。"""
    for footer in (sec.footer, sec.even_page_footer):
        footer.is_linked_to_previous = False
        p = footer.paragraphs[0]
        for r in list(p.runs):
            r._element.getparent().remove(r._element)
        if fmt is None:
            continue
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        add_field(p, "PAGE", size=9)
    if fmt is None:
        return
    sectPr = sec._sectPr
    num = sectPr.find(qn("w:pgNumType"))
    if num is None:
        num = OxmlElement("w:pgNumType")
        anchor = next((sectPr.find(qn(f"w:{t}")) for t in ("cols", "docGrid") if sectPr.find(qn(f"w:{t}")) is not None), None)
        if anchor is not None:
            anchor.addprevious(num)
        else:
            sectPr.append(num)
    num.set(qn("w:fmt"), fmt)
    if start is not None:
        num.set(qn("w:start"), str(start))


def page_header(sec, name: str | None) -> None:
    """页眉（小五号，居中，下有横线）：偶数页为论文类别名，奇数页为当前章名（STYLEREF 域）。name 为 None 表示这一节不要页眉。"""
    for header, even in ((sec.header, False), (sec.even_page_header, True)):
        header.is_linked_to_previous = False
        if name is None:
            continue
        p = header.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pPr = p._element.get_or_add_pPr()
        bdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        for k, v in (("val", "single"), ("sz", "4"), ("space", "1"), ("color", "000000")):
            bottom.set(qn(f"w:{k}"), v)
        bdr.append(bottom)
        style = pPr.find(qn("w:pStyle"))  # 元素顺序：pStyle 在前，pBdr 要排在 spacing、jc 之前
        if style is not None:
            style.addnext(bdr)
        else:
            pPr.insert(0, bdr)
        if even:
            set_font(p.add_run(name), size=9)
        else:
            add_field(p, "STYLEREF 1", size=9, placeholder="")


def add_field(paragraph, instr: str, size=None, placeholder: str | None = None):
    """插入一个域（页码或目录）。域的各部分分别放在独立的 run 里。"""
    def run_with(el):
        r = paragraph.add_run()
        set_font(r, size=size)
        r._element.append(el)

    def fld(kind):
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
        return el

    run_with(fld("begin"))
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    run_with(it)
    run_with(fld("separate"))
    if placeholder is None:
        placeholder = "（打开文档后在此处右键选择“更新域”，即可生成目录）" if instr.startswith("TOC") else "1"
    r = paragraph.add_run(placeholder)
    set_font(r, size=size)
    run_with(fld("end"))


INLINE = re.compile(r"(\$[^$\n]+\$|\*\*.+?\*\*|`[^`]+`|(?<![*\w])\*[^*\s][^*]*\*(?![*\w])|(?<!^)\[\d+\](?:\[\d+\])*|(?<![A-Za-z0-9_])[Ke]_(?:\{[^}]+\}|[a-z0-9])(?![A-Za-z0-9_]))")


MATH_SYMBOL = {"tau": "τ", "rho": "ρ", "Phi": "Φ", "in": " ∈ ", "notin": " ∉ ", "cup": " ∪ ", "cap": " ∩ ", "subseteq": " ⊆ ", "nsubseteq": " ⊈ ", "to": " → ",
               "cdot": "·", "cdots": "⋯", "ldots": "…", "times": "×", "geq": " ≥ ", "leq": " ≤ ", "neq": " ≠ ", "varnothing": "∅", "mid": " | ", "setminus": " \\ "}
MATH_ITALIC = {"tau", "rho"}


def math_runs(tex: str) -> list[tuple[str, bool, str]]:
    """把 $...$ 里的 LaTeX 数学式转成（文字，是否斜体，上下标）片段。只支持 MATH_SYMBOL 里登记的命令和 \\mathrm、上下标。"""
    out: list[tuple[str, bool, str]] = []

    def emit(t: str, italic: bool, script: str):
        if script:
            t = t.strip() or t
        if out and out[-1][1:] == (italic, script):
            out[-1] = (out[-1][0] + t, italic, script)
        else:
            out.append((t, italic, script))

    def arg(s: str, i: int) -> tuple[str, int]:
        if i < len(s) and s[i] == "{":
            depth, j = 1, i + 1
            while j < len(s) and depth:
                depth += {"{": 1, "}": -1}.get(s[j], 0)
                j += 1
            return s[i + 1:j - 1], j
        return s[i:i + 1], i + 1

    def parse(s: str, script: str, upright: bool):
        i = 0
        while i < len(s):
            ch = s[i]
            if ch == "\\":
                name = re.match(r"\\([A-Za-z]+)", s[i:]).group(1)
                i += len(name) + 1
                if name == "mathrm":
                    inner, i = arg(s, i)
                    parse(inner, script, True)
                else:
                    emit(MATH_SYMBOL[name], name in MATH_ITALIC, script)
            elif ch in "_^":
                inner, i = arg(s, i + 1)
                parse(inner, "sub" if ch == "_" else "sup", upright)
            elif ch in "{} ":
                i += 1
            else:
                if ch == "=":
                    emit(" = ", False, script)
                elif ch == ",":
                    emit(", ", False, script)
                elif ch == "-":
                    emit("−", False, script)
                else:
                    emit(ch, ch.isascii() and ch.isalpha() and not upright, script)
                i += 1

    parse(tex, "", False)
    return out


def add_math(p, tex: str, east=SONG, size=BODY_PT):
    for text, italic, script in math_runs(tex):
        r = p.add_run(text)
        set_font(r, east=east, latin=LATIN if text.isascii() else MATH, size=size, italic=italic)
        r.font.subscript, r.font.superscript = script == "sub", script == "sup"


def add_inline(p, text: str, east=SONG, size=BODY_PT, bold=False, cite=True):
    """处理行内的公式、加粗、行内代码、文献引用上角标；<br> 是单元格内的强制换行。"""
    if "<br>" in text:
        for k, piece in enumerate(re.split(r"\s*<br\s*/?>\s*", text)):
            if k:
                p.add_run().add_break()
            add_inline(p, piece, east=east, size=size, bold=bold, cite=cite)
        return
    prev = ""
    for part in INLINE.split(text):
        if not part:
            continue
        if prev.endswith(("。**", "：**", "？**")) and not part.startswith(("*", "`", "$", "[")):
            part = part.lstrip(" ")  # 加粗的段首语以句号结尾时，去掉 Markdown 里为了标记而留的空格
            if not part:
                continue
        prev = part
        if part.startswith("$") and part.endswith("$") and len(part) > 2:
            add_math(p, part[1:-1], east=east, size=size)
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            add_inline(p, part[2:-2], east=HEI if east == SONG else east, size=size, bold=False, cite=cite)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = p.add_run(part[1:-1])
            set_font(r, east=KAI, size=size)
        elif part.startswith("`") and part.endswith("`"):
            r = p.add_run(part[1:-1])
            set_font(r, east=east, latin=MONO, size=size - 1)
        elif cite and re.fullmatch(r"(\[\d+\])+", part):
            r = p.add_run(part)
            set_font(r, east=east, size=size, bold=bold)
            r.font.superscript = True
        elif re.fullmatch(r"[Ke]_(\{[^}]+\}|[a-z0-9])", part):
            r = p.add_run(part[0])
            set_font(r, east=east, size=size, italic=True)
            r2 = p.add_run(part[2:].strip("{}"))
            set_font(r2, east=east, size=size, italic=True)
            r2.font.subscript = True
        else:
            r = p.add_run(part)
            set_font(r, east=east, size=size, bold=bold)


def body_par(doc, text, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, east=SONG, size=BODY_PT, cite=True):
    p = doc.add_paragraph()
    p.alignment = align
    if indent:
        p.paragraph_format.first_line_indent = Pt(size * 2)
    add_inline(p, text, east=east, size=size, cite=cite)
    return p


def caption(doc, text, above: bool):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6 if above else 3)
    p.paragraph_format.space_after = Pt(3 if above else 9)
    p.paragraph_format.keep_with_next = above
    add_inline(p, text, east=SONG, size=SMALL_PT, cite=False)
    return p


def equation(doc, tex: str, number: str):
    """行间公式：居中，编号靠右。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = pf.space_after = Pt(6)
    pf.tab_stops.add_tab_stop(Cm(TEXT_WIDTH_CM / 2), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Cm(TEXT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run("\t")
    add_math(p, tex)
    set_font(p.add_run(f"\t({number})"))
    return p


def set_cell_border(cell, **kw):
    tcPr = cell._element.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    for edge, (val, sz) in kw.items():
        el = borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            borders.append(el)
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")


def vis_len(s: str) -> float:
    s = max(re.split(r"\s*<br\s*/?>\s*", re.sub(r"\*\*|`|\$|\\mathrm", "", s)), key=len)
    return sum(2 if ord(ch) > 0x2E80 else 1.1 for ch in s)


def add_table(doc, rows: list[list[str]], fixed_size: bool = False):
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    # 字号与列宽沿用 LaTeX 版的算法（scripts/build_latex.py），两种稿子的表格观感一致
    from build_latex import choose_layout
    _, size, _, widths_bp, centered, _ = choose_layout(rows, fixed_size)
    widths = [w / 72 * 2.54 for w in widths_bp]
    table = doc.add_table(rows=len(rows), cols=ncol)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for j, w in enumerate(widths):
        table.columns[j].width = Cm(w)
    for i, row in enumerate(rows):
        for j, text in enumerate(row):
            cell = table.cell(i, j)
            cell.width = Cm(widths[j])
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(2)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (i == 0 or centered[j]) else WD_ALIGN_PARAGRAPH.LEFT
            add_inline(p, text, east=HEI if i == 0 else SONG, size=size, cite=True)
            edges = {"top": ("single", 12) if i == 0 else ("nil", 0), "left": ("nil", 0),
                     "bottom": ("single", 6) if i == 0 else (("single", 12) if i == len(rows) - 1 else ("nil", 0)), "right": ("nil", 0)}
            set_cell_border(cell, **edges)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_code(doc, lines: list[str]):
    for k, line in enumerate(lines):
        p = doc.add_paragraph()
        pPr = p._element.get_or_add_pPr()
        shd = OxmlElement("w:shd")  # 先加底纹，再设间距与缩进，保证元素顺序符合规范
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), "F2F2F2")
        pPr.append(shd)
        pf = p.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.left_indent = Cm(0.4)
        pf.space_before = Pt(4 if k == 0 else 0)
        pf.space_after = Pt(6 if k == len(lines) - 1 else 0)
        r = p.add_run(line if line else " ")
        set_font(r, east=SONG, latin=MONO, size=CODE_PT)


def add_image(doc, path: Path):
    from PIL import Image  # matplotlib 的依赖，已随环境安装
    with Image.open(path) as im:
        w, h = im.size
    width = min(TEXT_WIDTH_CM, w / 200 * 2.54)
    if h / w * width > 20:
        width = 20 * w / h
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE  # 图片所在段落不能用固定行距，否则被裁掉
    p.add_run().add_picture(str(path), width=Cm(width))


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


CAPTION = re.compile(r"^\*\*((表|图|算法) [\dA-Z]+\.\d+[ 　].*)\*\*$")
IMG = re.compile(r"^!\[.*?\]\((.+?)\)$")
LIST_B = re.compile(r"^[-*] (.+)$")
LIST_N = re.compile(r"^(\d+)\. (.+)$")
REF = re.compile(r"^\[\d+\] ")


def render(doc, md_path: Path, first_h1_break=True, skip_h1=False, state=None, skip_quotes=False):
    """把一个 Markdown 文件渲染进文档。"""
    state = state if state is not None else {"h1": 0}
    lines = md_path.read_text(encoding="utf-8").split("\n")
    i, n = 0, len(lines)
    para: list[str] = []

    def flush():
        if para:
            text = "".join(x.strip() for x in para).strip()
            para.clear()
            if not text:
                return
            m = CAPTION.match(text)
            if m:
                caption(doc, m.group(1), above=m.group(2) != "图")
            elif REF.match(text):
                p = body_par(doc, text, indent=False, size=SMALL_PT, cite=False)
                p.paragraph_format.left_indent = Pt(SMALL_PT * 2)
                p.paragraph_format.first_line_indent = Pt(-SMALL_PT * 2)
                p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                p.paragraph_format.space_after = Pt(3)
            else:
                # 行间公式后面以“其中”“并且”“或者”接着说的话不另起缩进
                cont = state.pop("after_eq", False) and text.startswith(("其中", "并且", "或者"))
                body_par(doc, text, indent=not cont)
            state.pop("after_eq", None)

    while i < n:
        line = lines[i]
        s = line.strip()
        if s.startswith("```"):
            flush()
            j = i + 1
            code = []
            while j < n and not lines[j].strip().startswith("```"):
                code.append(lines[j].rstrip())
                j += 1
            add_code(doc, code)
            i = j + 1
            continue
        if s.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            flush()
            rows = []
            j = i
            while j < n and lines[j].strip().startswith("|"):
                if j != i + 1:
                    rows.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                j += 1
            add_table(doc, rows, fixed_size=md_path.name == "附录.md")
            i = j
            continue
        m = IMG.match(s)
        if m:
            flush()
            add_image(doc, (md_path.parent / m.group(1)).resolve())
            i += 1
            continue
        if s.startswith("$$") and s.endswith("$$") and len(s) > 4:
            flush()
            state["eq"] = state.get("eq", 0) + 1
            equation(doc, s[2:-2], f"{state.get('chapter', '')}.{state['eq']}")
            state["after_eq"] = True
            i += 1
            continue
        if s.startswith("#"):
            flush()
            level = len(s) - len(s.lstrip("#"))
            title = s.lstrip("#").strip()
            if level == 1:
                if skip_h1:
                    i += 1
                    continue
                if state["h1"] > 0 or first_h1_break:
                    page_break(doc)
                state["h1"] += 1
                mc = re.match(r"^第 (\d+) 章 (.+)$", title)
                if mc:  # 学校规范的章标题形式是“1　绪论”
                    title = f"{mc.group(1)}　{mc.group(2)}"
                    state.update(chapter=mc.group(1), eq=0)
                elif len(title) == 2:
                    title = f"{title[0]}　{title[1]}"
            h = doc.add_heading(level=min(level, 3))
            add_inline(h, title, east=HEI, size={1: 16, 2: 15, 3: 14}[min(level, 3)], cite=False)
            i += 1
            continue
        if s == "---":
            flush()
            i += 1
            continue
        if s.startswith(">"):
            flush()
            text = s.lstrip("> ").strip()
            if text and not skip_quotes:
                p = body_par(doc, text, indent=False, east=KAI, size=SMALL_PT + 0.5)
                p.paragraph_format.left_indent = Cm(0.8)
            i += 1
            continue
        mb, mn = LIST_B.match(s), LIST_N.match(s)
        if mb or mn:
            flush()
            if mb:
                p = doc.add_paragraph(style="List Bullet")
                add_inline(p, mb.group(1))
            else:
                p = body_par(doc, f"{mn.group(1)}. {mn.group(2)}", indent=False)
                p.paragraph_format.left_indent = Pt(BODY_PT * 2)
                p.paragraph_format.first_line_indent = Pt(-BODY_PT * 1.5)
            i += 1
            continue
        if not s:
            flush()
            i += 1
            continue
        if s.startswith("*") and s.endswith("*") and not s.startswith("**"):
            flush()
            body_par(doc, s.strip("*"), indent=False, east=KAI, size=SMALL_PT)
            i += 1
            continue
        # 段落内的单独加粗行（题注等）独立成段
        if CAPTION.match(s) or REF.match(s):
            flush()
            para.append(s)
            flush()
            i += 1
            continue
        para.append(line)
        i += 1
    flush()
    return state


def centered(doc, text, east=HEI, size=16, before=0, after=0, bold=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(before), Pt(after)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    r = p.add_run(text)
    set_font(r, east=east, latin=HEI_LATIN if east == HEI else LATIN, size=size, bold=bold)
    return p


def cover_field(doc, label: str, size=16):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.paragraph_format.left_indent = Cm(4.2)
    p.paragraph_format.space_after = Pt(4)
    set_font(p.add_run(label), east=HEI, latin=HEI_LATIN, size=size)
    return p


def picture(doc, path: Path, width_cm: float, before=0, after=0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(before), Pt(after)
    p.add_run().add_picture(str(path), width=Cm(width_cm))


DECLARATION = ("郑重声明：所呈交的论文（设计）《多智能体协作中的敏感数据泄露检测研究与实现》，是本人在导师的指导下，独立进行研究取得的成果。"
               "除论文（设计）中已经标注引用的内容外，本论文（设计）不包含其他人或集体已经发表或撰写过的作品成果。对本文的研究做出贡献的个人和集体，"
               "均已在文中以明确方式标明。本人完全意识到本声明的法律后果，并承诺因本声明而产生的法律结果由本人承担。")
AUTHORIZATION = ("本论文（设计）作者完全了解学校有关保留、使用论文（设计）的规定，同意学校保留并向国家有关部门或机构送交论文（设计）复印件和电子版，"
                 "允许论文（设计）被查阅和借阅。本人授权重庆大学将本论文（设计）的全部或部分内容编入有关数据库进行检索，"
                 "可以采用影印、缩印或扫描等复制方式保存和汇编本论文（设计）。")


def build_thesis():
    doc = Document()
    setup(doc)
    th = ROOT / "thesis"
    title_cn = ["多智能体协作中的敏感数据", "泄露检测研究与实现"]
    title_en = "Research and Implementation of Sensitive Data Leakage Detection in Multi-Agent Collaboration"
    badge = TEMPLATE / "CQUbadge.png"
    # 中文封面（仿照学校模板的版式；姓名等信息需本人填写）
    page_header(doc.sections[0], None)
    page_number(doc.sections[0], None)
    centered(doc, THESIS_NAME, size=18, before=42, after=30)
    for k, line in enumerate(title_cn):
        centered(doc, line, size=22, after=6 if k == 0 else 36)
    picture(doc, badge, 3.5, before=10, after=60)
    for label in ("学　　生：", "学　　号：", "指导教师：", "专　　业："):
        cover_field(doc, label)
    centered(doc, "重庆大学　　　　　学院", size=18, before=70, after=4)
    centered(doc, "20　　年　　月", size=16)
    page_break(doc)
    # 英文封面
    centered(doc, "Undergraduate Thesis (Design) of Chongqing University", east=SONG, size=16, before=42, after=40, bold=True)
    centered(doc, title_en, east=SONG, size=22, after=30, bold=True)
    picture(doc, badge, 3.5, before=10, after=50)
    for label in ("By", "　", "Supervised by", "　"):
        centered(doc, label, east=SONG, size=16, after=4, bold=True)
    centered(doc, "School of ", east=SONG, size=18, before=50, after=4, bold=True)
    centered(doc, "Chongqing University", east=SONG, size=18, after=4, bold=True)
    # 前置部分：中英文摘要、目录（罗马数字页码）
    front = doc.add_section(WD_SECTION.NEW_PAGE)
    page_setup(front)
    page_header(front, THESIS_NAME)
    page_number(front, "upperRoman", 1)
    abs_lines = (th / "00-摘要.md").read_text(encoding="utf-8").split("\n")
    cut = abs_lines.index("---")
    for k, (part, heading, name) in enumerate(((abs_lines[:cut], "摘　要", "_abs_cn.md"), (abs_lines[cut + 1:], "ABSTRACT", "_abs_en.md"))):
        body = [l.replace("**关键词**：", "**关键词**：").replace("**Keywords**: ", "**Key words**: ") for l in part if not l.startswith("#")]
        tmp = th / name
        tmp.write_text("\n".join(body), encoding="utf-8")
        if k:
            page_break(doc)
        h = doc.add_heading(level=1)
        add_inline(h, heading, east=HEI, size=16, cite=False)
        render(doc, tmp, first_h1_break=False)
        tmp.unlink()
    page_break(doc)
    centered(doc, "目　录", size=16, before=13, after=24)
    add_field(doc.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u')
    # 主体与后置部分（阿拉伯数字页码）：各章、致谢、参考文献、附录
    main = doc.add_section(WD_SECTION.NEW_PAGE)
    page_setup(main)
    page_header(main, THESIS_NAME)
    page_number(main, "decimal", 1)
    state = {"h1": 0}
    for f in ["01-绪论.md", "02-相关技术与研究现状.md", "03-泄露路径模型.md", "04-检测与处置系统设计.md", "05-系统实现.md", "06-实验与分析.md", "07-总结与展望.md",
              "参考文献.md", "附录.md", "致谢.md"]:
        render(doc, th / f, first_h1_break=False, state=state, skip_quotes=f in ("参考文献.md", "致谢.md"))  # 致谢开头的说明不进成品
    # 原创性声明和使用授权书（文字按学校现行规范中的固定表单整理，签字前请对照学院下发的模版核对）
    page_break(doc)
    centered(doc, "原创性声明", size=16, before=20, after=14)
    body_par(doc, DECLARATION)
    body_par(doc, "", indent=False)
    body_par(doc, "论文（设计）作者签名：____________", indent=False)
    body_par(doc, "日期：____________", indent=False)
    centered(doc, "使用授权书", size=16, before=40, after=14)
    body_par(doc, AUTHORIZATION)
    body_par(doc, "本论文（设计）属于：")
    body_par(doc, "保　密 □　在______年解密后适用本授权书")
    body_par(doc, "不保密 □")
    body_par(doc, "", indent=False)
    body_par(doc, "论文（设计）作者签名：____________　　　　指导教师签名：____________", indent=False)
    body_par(doc, "", indent=False)
    body_par(doc, "日期：____________　　　　　　　　　　　　日期：____________", indent=False)
    out = th / "毕业论文.docx"
    doc.save(out)
    return out


def build_proposal():
    doc = Document()
    setup(doc)
    page_number(doc.sections[0], "decimal", 1)
    src = ROOT / "docs" / "开题报告.md"
    render(doc, src, first_h1_break=False)
    out = ROOT / "docs" / "开题报告.docx"
    doc.save(out)
    return out


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "thesis"
    out = build_thesis() if what == "thesis" else build_proposal()
    print("written", out.relative_to(ROOT), f"{out.stat().st_size / 1024:.0f} KB")
