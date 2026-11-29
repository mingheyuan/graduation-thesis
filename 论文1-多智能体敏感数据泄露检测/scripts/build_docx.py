"""把 Markdown 稿件导出为排好版的 Word 文档（python-docx）。

用法：
  python scripts/build_docx.py thesis     # 生成 thesis/毕业论文.docx
  python scripts/build_docx.py proposal   # 生成 docs/开题报告.docx

版式按本科毕业论文的通行做法设置：A4；正文宋体小四、西文 Times New Roman、1.5 倍行距、首行缩进 2 字符；
一级标题黑体三号居中，二级黑体四号，三级黑体小四；表格为三线表、五号字，表题在上、图题在下；
文献引用标注为上角标；页脚居中页码。学校如有模板，以模板为准（把本文件开头的参数改成模板的要求，或把生成的
文档内容粘贴进模板）。目录是 Word 的目录域，打开文档后在目录上右键选择“更新域”即可得到页码。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
SONG, HEI, KAI, LATIN, MONO = "宋体", "黑体", "楷体", "Times New Roman", "Courier New"
BODY_PT, SMALL_PT, CODE_PT = 12, 10.5, 9
TEXT_WIDTH_CM = 15.5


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


def setup(doc: Document) -> None:
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.54)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.5)
    st = doc.styles
    style_font(st["Normal"], SONG, LATIN, BODY_PT)
    pf = st["Normal"].paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_before = pf.space_after = Pt(0)
    for name, size, before, after, align in (("Heading 1", 16, 24, 18, WD_ALIGN_PARAGRAPH.CENTER), ("Heading 2", 14, 14, 8, None), ("Heading 3", 12, 10, 6, None)):
        style_font(st[name], HEI, LATIN, size, bold=False)
        pf = st[name].paragraph_format
        pf.space_before, pf.space_after = Pt(before), Pt(after)
        pf.keep_with_next = True
        pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        pf.first_line_indent = Pt(0)
        if align is not None:
            pf.alignment = align
    for name in ("List Bullet", "List Number"):
        style_font(st[name], SONG, LATIN, BODY_PT)
    # 页脚页码
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(p, "PAGE", size=SMALL_PT)
    # 打开时提示更新域（目录）
    settings = doc.settings.element
    zoom = settings.find(qn("w:zoom"))
    if zoom is not None and zoom.get(qn("w:percent")) is None:
        zoom.set(qn("w:percent"), "100")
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


def add_field(paragraph, instr: str, size=None):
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
    r = paragraph.add_run("（打开文档后在此处右键选择“更新域”，即可生成目录）" if instr.startswith("TOC") else "1")
    set_font(r, size=size)
    run_with(fld("end"))


INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|(?<![*\w])\*[^*\s][^*]*\*(?![*\w])|(?<!^)\[\d+\](?:\[\d+\])*|(?<![A-Za-z0-9_])[Ke]_(?:\{[^}]+\}|[a-z0-9])(?![A-Za-z0-9_]))")


def add_inline(p, text: str, east=SONG, size=BODY_PT, bold=False, cite=True):
    """处理行内的加粗、行内代码、文献引用上角标、少量下标。"""
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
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
    add_inline(p, text, east=HEI, size=SMALL_PT, cite=False)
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
    s = re.sub(r"\*\*|`", "", s)
    return sum(2 if ord(ch) > 0x2E80 else 1.1 for ch in s)


def add_table(doc, rows: list[list[str]]):
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    size = SMALL_PT if ncol <= 5 else 9
    if ncol >= 8:
        size = 8
    table = doc.add_table(rows=len(rows), cols=ncol)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    # 列宽：按内容长度分配，并限制最小与最大比例
    weights = []
    for j in range(ncol):
        lens = sorted(vis_len(r[j]) for r in rows)
        w = max(lens[-1] * 0.35 + lens[len(lens) // 2] * 0.65, 4)
        weights.append(min(w, 60))
    total = sum(weights)
    widths = [max(TEXT_WIDTH_CM * w / total, 1.2) for w in weights]
    scale = TEXT_WIDTH_CM / sum(widths)
    widths = [w * scale for w in widths]
    for j, w in enumerate(widths):
        table.columns[j].width = Cm(w)
    for i, row in enumerate(rows):
        for j, text in enumerate(row):
            cell = table.cell(i, j)
            cell.width = Cm(widths[j])
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(2)
            numeric = bool(re.fullmatch(r"[\d.\s/%\[\],+\-–—]*|放行|脱敏|摘要|阻断|转人工", text.strip()))
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (i == 0 or numeric or vis_len(text) <= 14) else WD_ALIGN_PARAGRAPH.LEFT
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
    p.add_run().add_picture(str(path), width=Cm(width))


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


CAPTION = re.compile(r"^\*\*((表|图|算法) [\dA-Z]+-\d+[ 　].*)\*\*$")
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
                body_par(doc, text)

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
            add_table(doc, rows)
            i = j
            continue
        m = IMG.match(s)
        if m:
            flush()
            add_image(doc, (md_path.parent / m.group(1)).resolve())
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
            h = doc.add_heading(level=min(level, 3))
            add_inline(h, title, east=HEI, size={1: 16, 2: 14, 3: 12}[min(level, 3)], cite=False)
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
    r = p.add_run(text)
    set_font(r, east=east, size=size, bold=bold)
    return p


def build_thesis():
    doc = Document()
    setup(doc)
    th = ROOT / "thesis"
    title_cn = "多智能体协作中的敏感数据泄露检测研究与实现"
    title_en = "Research and Implementation of Sensitive Data Leakage Detection in Multi-Agent Collaboration"
    # 封面（信息需本人填写，或直接换成学校的封面页）
    centered(doc, "（学校名称）", size=22, before=40, after=6)
    centered(doc, "本科毕业设计（论文）", size=26, after=60)
    centered(doc, title_cn, size=20, after=10)
    centered(doc, title_en, east=SONG, size=13, after=70)
    for label in ("学　　院", "专　　业", "学生姓名", "学　　号", "指导教师", "完成日期"):
        centered(doc, f"{label}：____________________", east=SONG, size=14, after=8)
    page_break(doc)
    centered(doc, "原创性声明与使用授权说明", size=16, before=12, after=18)
    body_par(doc, "（此页请替换为学校规定的原创性声明与论文使用授权书，并由本人和指导教师签字。）", indent=False, east=KAI)
    # 中英文摘要
    abs_lines = (th / "00-摘要.md").read_text(encoding="utf-8").split("\n")
    cut = abs_lines.index("---")
    for part, heading, name in ((abs_lines[:cut], "摘　要", "_abs_cn.md"), (abs_lines[cut + 1:], "Abstract", "_abs_en.md")):
        body = [l for l in part if not l.startswith("#")]
        tmp = th / name
        tmp.write_text("\n".join(body), encoding="utf-8")
        page_break(doc)
        h = doc.add_heading(level=1)
        add_inline(h, heading, east=HEI, size=16, cite=False)
        render(doc, tmp, first_h1_break=False)
        tmp.unlink()
    # 目录
    page_break(doc)
    centered(doc, "目　录", size=16, before=12, after=18)
    add_field(doc.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u')
    state = {"h1": 1}
    for f in ["01-绪论.md", "02-相关技术与研究现状.md", "03-泄露路径模型.md", "04-检测与处置系统设计.md", "05-系统实现.md", "06-实验与分析.md", "07-总结与展望.md",
              "参考文献.md", "致谢.md", "附录.md"]:
        if (th / f).exists():
            render(doc, th / f, state=state, skip_quotes=(f == "参考文献.md"))
    out = th / "毕业论文.docx"
    doc.save(out)
    return out


def build_proposal():
    doc = Document()
    setup(doc)
    src = ROOT / "docs" / "开题报告.md"
    render(doc, src, first_h1_break=False)
    out = ROOT / "docs" / "开题报告.docx"
    doc.save(out)
    return out


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "thesis"
    out = build_thesis() if what == "thesis" else build_proposal()
    print("written", out.relative_to(ROOT), f"{out.stat().st_size / 1024:.0f} KB")
