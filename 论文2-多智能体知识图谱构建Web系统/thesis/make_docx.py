"""把论文全稿和开题报告排版为 Word 文档（并尝试用本机的 Word 更新目录、导出 PDF）。

用法:
    python thesis/make_docx.py            # 生成 thesis/毕业论文.docx 和 docs/开题报告.docx
    python thesis/make_docx.py --pdf      # 另外调用 Microsoft Word 更新目录并导出 PDF（仅 macOS）

排版按本科毕业论文的通用规范（各校细则不同，以学校模板为准）：
A4；页边距上下 2.5 cm、左 3 cm、右 2.5 cm；章标题黑体三号居中、另起一页；节标题黑体四号；
小节标题黑体小四；正文宋体小四（西文 Times New Roman）、首行缩进 2 字符、1.5 倍行距；
图题表题与表内文字五号；表格为三线表；参考文献五号、悬挂缩进；
封面与声明页不编页码，摘要与目录用罗马数字页码，正文用阿拉伯数字页码并带页眉。

依赖: pip install pypandoc-binary python-docx；先运行 python thesis/build.py 生成各章 Markdown。
"""
from __future__ import annotations

import copy
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pypandoc
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt, RGBColor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TITLE = "基于多智能体协同的知识图谱自动构建 Web 系统"
TITLE_EN = "A Web System for Automatic Knowledge Graph Construction Based on Multi-Agent Collaboration"
SONG, HEI, KAI, LATIN, MONO = "宋体", "黑体", "楷体", "Times New Roman", "Courier New"
CAPTION = re.compile(r"^(图|表) ?\d+(-\d+)? ")
PANDOC_FORMAT = "markdown+tex_math_dollars+pipe_tables-implicit_figures-smart"


# ---------------------------------------------------------------------------
# 样式工具
# ---------------------------------------------------------------------------
def set_fonts(rpr_owner, east: str, latin: str = LATIN, size: float | None = None, bold: bool | None = None) -> None:
    """设置中西文字体。rpr_owner 可以是样式或 run。"""
    font = rpr_owner.font
    font.name = latin
    rpr = rpr_owner.element.get_or_add_rPr() if hasattr(rpr_owner.element, "get_or_add_rPr") else rpr_owner._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for attr in list(fonts.attrib):
        if attr.endswith("Theme"):  # 去掉主题字体，否则会覆盖显式指定的字体
            del fonts.attrib[attr]
    fonts.set(qn("w:ascii"), latin)
    fonts.set(qn("w:hAnsi"), latin)
    fonts.set(qn("w:cs"), latin)
    fonts.set(qn("w:eastAsia"), east)
    if size is not None:
        font.size = Pt(size)
    if bold is not None:
        font.bold = bold
    font.color.rgb = RGBColor(0, 0, 0)


def para_format(obj, *, align=None, first_indent=None, left_indent=None, before=None, after=None, line=None,
                keep_next=None, page_break=None) -> None:
    pf = obj.paragraph_format
    if align is not None:
        pf.alignment = align
    if first_indent is not None:
        pf.first_line_indent = first_indent
    if left_indent is not None:
        pf.left_indent = left_indent
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if line is not None:
        pf.line_spacing = line
    if keep_next is not None:
        pf.keep_with_next = keep_next
    if page_break is not None:
        pf.page_break_before = page_break


def make_reference(path: Path, thesis: bool) -> None:
    """从 pandoc 的默认模板出发，生成带有论文样式的 reference.docx。"""
    data = subprocess.run([pypandoc.get_pandoc_path(), "--print-default-data-file", "reference.docx"],
                          capture_output=True, check=True).stdout
    path.write_bytes(data)
    doc = Document(str(path))
    st = doc.styles
    justify, center, left = WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT

    set_fonts(st["Normal"], SONG, size=12)
    para_format(st["Normal"], before=0, after=0, line=1.5)
    for name in ("Body Text", "First Paragraph"):
        set_fonts(st[name], SONG, size=12)
        para_format(st[name], align=justify, first_indent=Pt(24), before=0, after=0, line=1.5)
    set_fonts(st["Compact"], SONG, size=12)
    para_format(st["Compact"], align=justify, first_indent=Pt(0), before=0, after=0, line=1.5)
    set_fonts(st["Block Text"], KAI, size=12)
    para_format(st["Block Text"], align=justify, first_indent=Pt(24), left_indent=Pt(0), before=6, after=6, line=1.5)

    if thesis:
        set_fonts(st["Heading 1"], HEI, size=16, bold=False)
        para_format(st["Heading 1"], align=center, first_indent=Pt(0), before=24, after=18, line=1.5, keep_next=True, page_break=True)
        set_fonts(st["Heading 2"], HEI, size=14, bold=False)
        para_format(st["Heading 2"], align=left, first_indent=Pt(0), before=12, after=6, line=1.5, keep_next=True)
        set_fonts(st["Heading 3"], HEI, size=12, bold=False)
        para_format(st["Heading 3"], align=left, first_indent=Pt(0), before=6, after=6, line=1.5, keep_next=True)
    else:  # 开题报告：一级标题是文档标题，二级是"一、二、…"
        set_fonts(st["Heading 1"], HEI, size=18, bold=False)
        para_format(st["Heading 1"], align=center, first_indent=Pt(0), before=12, after=18, line=1.5, keep_next=True)
        set_fonts(st["Heading 2"], HEI, size=14, bold=False)
        para_format(st["Heading 2"], align=left, first_indent=Pt(0), before=12, after=6, line=1.5, keep_next=True)
        set_fonts(st["Heading 3"], HEI, size=12, bold=False)
        para_format(st["Heading 3"], align=left, first_indent=Pt(0), before=6, after=6, line=1.5, keep_next=True)

    names = [x.name for x in st]
    if "Source Code" not in names:   # pandoc 默认模板里没有这个样式，代码块会用到
        code = st.add_style("Source Code", WD_STYLE_TYPE.PARAGRAPH)
        code.base_style = st["Normal"]
    set_fonts(st["Source Code"], SONG, latin=MONO, size=9)
    para_format(st["Source Code"], align=left, first_indent=Pt(0), before=0, after=0, line=1.15)
    if "Verbatim Char" not in names:
        st.add_style("Verbatim Char", WD_STYLE_TYPE.CHARACTER)
    set_fonts(st["Verbatim Char"], SONG, latin=MONO)
    doc.save(str(path))


# ---------------------------------------------------------------------------
# 版面元素
# ---------------------------------------------------------------------------
def add_run(par, text: str, east: str = SONG, size: float = 12, bold: bool = False, latin: str = LATIN, underline: bool = False):
    run = par.add_run(text)
    set_fonts(run, east, latin=latin, size=size, bold=bold)
    run.font.underline = underline
    return run


def new_par_before(anchor, text: str = "", **fmt):
    par = anchor.insert_paragraph_before()
    par.style = anchor.part.document.styles["Normal"]
    east, size, bold = fmt.pop("east", SONG), fmt.pop("size", 12), fmt.pop("bold", False)
    underline = fmt.pop("underline", False)
    para_format(par, **{"first_indent": Pt(0), "before": 0, "after": 0, **fmt})
    if text:
        add_run(par, text, east=east, size=size, bold=bold, underline=underline)
    return par


def add_field(par, instr: str, placeholder: str = "", size: float = 10.5) -> None:
    """在段落中插入一个域（如 PAGE、TOC）。"""
    def fld(kind: str):
        run = par.add_run()
        ch = OxmlElement("w:fldChar")
        ch.set(qn("w:fldCharType"), kind)
        run._element.append(ch)
        return run

    fld("begin")
    run = par.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    run._element.append(it)
    fld("separate")
    if placeholder:
        add_run(par, placeholder, size=size)
    fld("end")


def section_break_after(par, template) -> None:
    """在段落之后结束一节（下一页分节）。"""
    sect = copy.deepcopy(template)
    for child in list(sect):
        if child.tag in (qn("w:headerReference"), qn("w:footerReference"), qn("w:pgNumType"), qn("w:titlePg")):
            sect.remove(child)
    typ = OxmlElement("w:type")
    typ.set(qn("w:val"), "nextPage")
    sect.insert(0, typ)
    par._p.get_or_add_pPr().append(sect)


def set_page_number(section, fmt: str | None, start: int | None) -> None:
    sect = section._sectPr
    for old in sect.findall(qn("w:pgNumType")):
        sect.remove(old)
    if fmt is None:
        return
    el = OxmlElement("w:pgNumType")
    el.set(qn("w:fmt"), fmt)
    if start is not None:
        el.set(qn("w:start"), str(start))
    sect.append(el)


def setup_page(section) -> None:
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(2.5)
    section.left_margin, section.right_margin = Cm(3), Cm(2.5)
    section.header_distance, section.footer_distance = Cm(1.5), Cm(1.75)
    section.gutter = Cm(0)


SECT_ORDER = ["headerReference", "footerReference", "footnotePr", "endnotePr", "type", "pgSz", "pgMar", "paperSrc",
              "pgBorders", "lnNumType", "pgNumType", "cols", "formProt", "vAlign", "noEndnote", "titlePg",
              "textDirection", "bidi", "rtlGutter", "docGrid", "printerSettings"]


def normalize_sections(doc) -> None:
    """按 OOXML 规定的顺序重排每个 sectPr 的子元素。"""
    rank = {qn(f"w:{name}"): i for i, name in enumerate(SECT_ORDER)}
    for sect in doc.element.body.iter(qn("w:sectPr")):
        children = sorted(list(sect), key=lambda el: rank.get(el.tag, len(rank)))
        for child in list(sect):
            sect.remove(child)
        for child in children:
            sect.append(child)


def footer_page_number(section, enabled: bool) -> None:
    footer = section.footer
    footer.is_linked_to_previous = False
    par = footer.paragraphs[0]
    for r in list(par.runs):
        r._element.getparent().remove(r._element)
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if enabled:
        add_field(par, "PAGE", "1", size=9)
        for run in par.runs:
            set_fonts(run, SONG, size=9)


def header_text(section, text: str | None) -> None:
    header = section.header
    header.is_linked_to_previous = False
    par = header.paragraphs[0]
    for r in list(par.runs):
        r._element.getparent().remove(r._element)
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ppr = par._p.get_or_add_pPr()
    for old in ppr.findall(qn("w:pBdr")):
        ppr.remove(old)
    if text:
        add_run(par, text, size=9)
        bdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        for k, v in (("val", "single"), ("sz", "6"), ("space", "1"), ("color", "000000")):
            bottom.set(qn(f"w:{k}"), v)
        bdr.append(bottom)
        anchor = ppr.find(qn("w:pStyle"))
        if anchor is not None:
            anchor.addnext(bdr)
        else:
            ppr.insert(0, bdr)


# ---------------------------------------------------------------------------
# 正文后处理：图、表、题注、参考文献
# ---------------------------------------------------------------------------
def border(el_parent, edge: str, size: int | None) -> None:
    el = OxmlElement(f"w:{edge}")
    if size is None:
        el.set(qn("w:val"), "nil")
    else:
        for k, v in (("val", "single"), ("sz", str(size)), ("space", "0"), ("color", "000000")):
            el.set(qn(f"w:{k}"), v)
    el_parent.append(el)


def format_table(table, usable_width: int) -> None:
    """三线表：顶线、底线粗，表头下细线；表内五号字（列多时小五）。"""
    n_cols = len(table.columns)
    size = 10.5 if n_cols <= 6 else (9 if n_cols <= 8 else 8)
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    for tag in ("w:tblStyle", "w:tblBorders", "w:tblW", "w:tblLook", "w:tblLayout", "w:jc"):
        for old in tbl_pr.findall(qn(tag)):
            tbl_pr.remove(old)
    width = OxmlElement("w:tblW")
    width.set(qn("w:type"), "pct")
    width.set(qn("w:w"), "5000")
    tbl_pr.append(width)
    borders = OxmlElement("w:tblBorders")
    border(borders, "top", 12)
    border(borders, "left", None)
    border(borders, "bottom", 12)
    border(borders, "right", None)
    border(borders, "insideH", None)
    border(borders, "insideV", None)
    tbl_pr.append(borders)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(table.rows):
        tr_pr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        tr_pr.append(cant)
        if i == 0:
            hdr = OxmlElement("w:tblHeader")
            tr_pr.append(hdr)
        for cell in row.cells:
            tc_pr = cell._tc.get_or_add_tcPr()
            for old in tc_pr.findall(qn("w:tcBorders")):
                tc_pr.remove(old)
            if i == 0:
                tcb = OxmlElement("w:tcBorders")
                border(tcb, "bottom", 6)
                tc_pr.append(tcb)
            for par in cell.paragraphs:
                para_format(par, align=WD_ALIGN_PARAGRAPH.CENTER if i == 0 else None, first_indent=Pt(0), before=2, after=2, line=1.15)
                for run in par.runs:
                    is_code = run.style is not None and run.style.name == "Verbatim Char"
                    set_fonts(run, SONG, latin=MONO if is_code else LATIN, size=size - (1 if is_code else 0), bold=True if i == 0 else None)
    _ = usable_width


def format_body(doc, thesis: bool) -> None:
    section = doc.sections[-1]
    usable = section.page_width - section.left_margin - section.right_margin
    max_h = Cm(19.5)
    in_refs = False
    body = doc.element.body
    paragraphs = list(doc.paragraphs)
    for idx, par in enumerate(paragraphs):
        text = par.text.strip()
        style = par.style.name if par.style is not None else ""
        if style.startswith("Heading"):
            in_refs = text in ("参考文献",) or text.endswith("主要参考文献")
            continue
        drawings = par._p.findall(".//" + qn("w:drawing"))
        if drawings:  # 图片段落：居中、限制尺寸
            para_format(par, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent=Pt(0), before=6, after=0, keep_next=True, line=1.0)
            for shape in doc.inline_shapes:
                pass
            for ext in par._p.findall(".//" + qn("wp:extent")):
                cx, cy = int(ext.get("cx")), int(ext.get("cy"))
                scale = min(1.0, usable * 0.98 / cx, max_h / cy)
                if scale < 1.0:
                    ncx, ncy = int(cx * scale), int(cy * scale)
                    ext.set("cx", str(ncx)); ext.set("cy", str(ncy))
                    for a_ext in par._p.findall(".//" + qn("a:ext")):
                        a_ext.set("cx", str(ncx)); a_ext.set("cy", str(ncy))
            continue
        # 题注：以"图 x-y"或"表 x-y"开头的短行；以句号结尾的是正文句子，不算
        if CAPTION.match(text) and len(text) < 90 and not text.endswith("。") and not par._p.findall(".//" + qn("m:oMath")):
            is_table = text.startswith("表")
            para_format(par, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent=Pt(0), before=6 if is_table else 3,
                        after=3 if is_table else 9, keep_next=is_table, line=1.25)
            for run in par.runs:
                set_fonts(run, HEI, size=10.5)
            continue
        if text.startswith("注：") or text.startswith("> ") or (text.startswith("（") and text.endswith("）") and "草稿" in text):
            para_format(par, first_indent=Pt(0), line=1.25)
            for run in par.runs:
                set_fonts(run, SONG, size=10.5)
            continue
        if in_refs and re.match(r"^\[\d+\]", text):
            para_format(par, align=WD_ALIGN_PARAGRAPH.LEFT, first_indent=Pt(-21), left_indent=Pt(21), before=0, after=3, line=1.25)
            for run in par.runs:
                set_fonts(run, SONG, size=10.5)
            continue
        if text.startswith("关键词：") or text.startswith("Keywords:"):
            para_format(par, first_indent=Pt(0), before=12)
            continue
        if par._p.findall(qn("m:oMathPara")) or (par._p.findall(".//" + qn("m:oMathPara"))):
            para_format(par, align=WD_ALIGN_PARAGRAPH.CENTER, first_indent=Pt(0), before=6, after=6)
    for table in doc.tables:
        format_table(table, usable)
    _ = (thesis, body, Emu)


# ---------------------------------------------------------------------------
# 论文
# ---------------------------------------------------------------------------
def thesis_markdown() -> str:
    parts = []
    for name in sorted(p.name for p in HERE.glob("[0-9][0-9]-*.md")):
        text = (HERE / name).read_text(encoding="utf-8")
        if name.startswith("00-"):
            text = re.sub(r"^# .*\n", "", text, count=1)          # 题目放到封面
            text = text.replace("## 摘要", "# 摘要").replace("## Abstract", "# Abstract")
            text = text.replace("**关键词：**", "**关键词：**").replace("# Abstract", "# Abstract")
        parts.append(text.strip())
    md = "\n\n".join(parts) + "\n"
    return re.sub(r"!\[[^\]]*\]\(", "![](", md)   # 图题另起一行，不用替代文字


def convert(md: str, out: Path, reference: Path, resource: Path) -> None:
    args = [f"--reference-doc={reference}", f"--resource-path={resource}", "--syntax-highlighting=none"]
    try:
        pypandoc.convert_text(md, "docx", format=PANDOC_FORMAT, outputfile=str(out), extra_args=args)
    except RuntimeError:
        args[-1] = "--no-highlight"
        pypandoc.convert_text(md, "docx", format=PANDOC_FORMAT, outputfile=str(out), extra_args=args)


def cover_and_front_matter(doc) -> None:
    center = WD_ALIGN_PARAGRAPH.CENTER
    first = doc.paragraphs[0]                      # "摘要" 标题
    final_sect = doc.sections[-1]._sectPr
    # —— 封面 ——
    for _ in range(3):
        new_par_before(first, " ", size=16)
    new_par_before(first, "本科毕业设计（论文）", east=HEI, size=36, align=center, line=1.5)
    for _ in range(2):
        new_par_before(first, " ", size=16)
    new_par_before(first, TITLE, east=HEI, size=22, align=center, line=1.5)
    new_par_before(first, TITLE_EN, size=14, align=center, line=1.5, before=12)
    for _ in range(4):
        new_par_before(first, " ", size=16)
    for label in ("学    院", "专    业", "学生姓名", "学    号", "指导教师"):
        par = new_par_before(first, "", align=center, line=2.0)
        add_run(par, f"{label}：", east=SONG, size=16)
        add_run(par, " " * 28, east=SONG, size=16, underline=True)
    for _ in range(3):
        new_par_before(first, " ", size=16)
    cover_end = new_par_before(first, "年    月", size=16, align=center)
    cover_end.add_run().add_break(WD_BREAK.PAGE)
    # —— 原创性声明 ——
    new_par_before(first, "原创性声明", east=HEI, size=16, align=center, before=24, after=18, line=1.5)
    for text in (
        "本人郑重声明：所呈交的毕业设计（论文），是本人在指导教师的指导下独立进行研究工作所取得的成果。"
        "除文中已经注明引用的内容外，本论文不包含任何其他个人或集体已经发表或撰写过的作品成果。"
        "对本文的研究做出重要贡献的个人和集体，均已在文中以明确方式标明。本人完全意识到本声明的法律后果由本人承担。",
    ):
        new_par_before(first, text, size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent=Pt(24), line=1.75)
    new_par_before(first, " ")
    new_par_before(first, "作者签名：                    日期：      年    月    日", size=12, align=WD_ALIGN_PARAGRAPH.RIGHT, line=2.0)
    new_par_before(first, " ")
    new_par_before(first, "关于论文使用授权的说明", east=HEI, size=16, align=center, before=24, after=18, line=1.5)
    new_par_before(first, "本人完全了解学校有关保留、使用毕业设计（论文）的规定，同意学校保留并向有关部门送交论文的复印件和电子版，"
                   "允许论文被查阅和借阅；学校可以公布论文的全部或部分内容，可以采用影印、缩印或其他复制手段保存论文。",
                   size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent=Pt(24), line=1.75)
    new_par_before(first, " ")
    decl_end = new_par_before(first, "作者签名：            指导教师签名：            日期：      年    月    日", size=12,
                              align=WD_ALIGN_PARAGRAPH.RIGHT, line=2.0)
    section_break_after(decl_end, final_sect)

    # —— 目录：放在英文摘要之后、第 1 章之前 ——
    chapter1 = next(p for p in doc.paragraphs if p.style.name == "Heading 1" and p.text.startswith("第 1 章"))
    new_par_before(chapter1, "目    录", east=HEI, size=16, align=center, before=24, after=18, line=1.5, page_break=True)
    headings = [(int(p.style.name[-1]), p.text.strip()) for p in doc.paragraphs
                if p.style.name in ("Heading 1", "Heading 2", "Heading 3") and p.text.strip()]
    toc_pars = []
    for level, text in headings:
        par = new_par_before(chapter1, "", line=1.5, left_indent=Pt(24 * (level - 1)))
        toc_pars.append((par, level, text))
    first_par, last_par = toc_pars[0][0], toc_pars[-1][0]

    def fld_char(par, kind):
        run = par.add_run()
        ch = OxmlElement("w:fldChar")
        ch.set(qn("w:fldCharType"), kind)
        run._element.append(ch)

    fld_char(first_par, "begin")
    run = first_par.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = 'TOC \\o "1-3" \\h \\z \\u'
    run._element.append(it)
    fld_char(first_par, "separate")
    for par, level, text in toc_pars:
        add_run(par, text, east=HEI if level == 1 else SONG, size=12)
    fld_char(last_par, "end")
    front_end = new_par_before(chapter1, "")
    section_break_after(front_end, final_sect)


def build_thesis(out: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ref = Path(tmp) / "reference.docx"
        make_reference(ref, thesis=True)
        raw = Path(tmp) / "raw.docx"
        convert(thesis_markdown(), raw, ref, HERE)
        doc = Document(str(raw))
    for s in doc.sections:
        setup_page(s)
    format_body(doc, thesis=True)
    cover_and_front_matter(doc)
    sections = doc.sections
    assert len(sections) == 3, len(sections)
    for s in sections:
        setup_page(s)
    # 第一节：封面与声明，无页眉页码；第二节：摘要与目录，罗马数字；第三节：正文
    header_text(sections[0], None); footer_page_number(sections[0], False); set_page_number(sections[0], None, None)
    header_text(sections[1], None); footer_page_number(sections[1], True); set_page_number(sections[1], "upperRoman", 1)
    header_text(sections[2], TITLE); footer_page_number(sections[2], True); set_page_number(sections[2], "decimal", 1)
    # 打开文档时提示更新域（目录）
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        upd = OxmlElement("w:updateFields")
        upd.set(qn("w:val"), "true")
        later = ["hdrShapeDefaults", "footnotePr", "endnotePr", "compat", "docVars", "rsids", "mathPr", "attachedSchema",
                 "themeFontLang", "clrSchemeMapping", "doNotIncludeSubdocsInStats", "doNotAutoCompressPictures",
                 "forceUpgrade", "captions", "readModeInkLockDown", "smartTagType", "schemaLibrary", "shapeDefaults",
                 "doNotEmbedSmartTags", "decimalSymbol", "listSeparator"]
        anchor = next((el for el in settings if el.tag in {qn(f"w:{n}") for n in later}), None)
        if anchor is not None:
            anchor.addprevious(upd)
        else:
            settings.append(upd)
    normalize_sections(doc)
    # pandoc 输出的公式里，正体文本同时带有 m:nor 和 m:sty，不符合 OOXML 的规定，去掉后者
    for rpr in doc.element.body.iter(qn("m:rPr")):
        if rpr.find(qn("m:nor")) is not None:
            for sty in rpr.findall(qn("m:sty")):
                rpr.remove(sty)
    doc.core_properties.title = TITLE
    doc.save(str(out))
    print("已生成", out)


# ---------------------------------------------------------------------------
# 开题报告
# ---------------------------------------------------------------------------
def build_proposal(out: Path) -> None:
    docs = ROOT / "docs"
    md = (docs / "开题报告.md").read_text(encoding="utf-8")
    md = re.sub(r"^> 说明：.*\n", "", md, flags=re.M)             # 给填表人的提示不进入成品
    md = re.sub(r"!\[[^\]]*\]\(", "![](", md)
    with tempfile.TemporaryDirectory() as tmp:
        ref = Path(tmp) / "reference.docx"
        make_reference(ref, thesis=False)
        raw = Path(tmp) / "raw.docx"
        convert(md, raw, ref, docs)
        doc = Document(str(raw))
    for s in doc.sections:
        setup_page(s)
    # 参考文献列表在最后一个二级标题之后
    format_body(doc, thesis=False)
    seen = False
    for par in doc.paragraphs:
        if par.style.name == "Heading 2" and "参考文献" in par.text:
            seen = True
        elif seen and re.match(r"^\[\d+\]", par.text.strip()):
            para_format(par, align=WD_ALIGN_PARAGRAPH.LEFT, first_indent=Pt(-21), left_indent=Pt(21), before=0, after=3, line=1.25)
            for run in par.runs:
                set_fonts(run, SONG, size=10.5)
    footer_page_number(doc.sections[0], True)
    normalize_sections(doc)
    doc.core_properties.title = "开题报告：" + TITLE
    doc.save(str(out))
    print("已生成", out)


# ---------------------------------------------------------------------------
# 用 Word 更新目录并导出 PDF（macOS）
# ---------------------------------------------------------------------------
def word_update_and_pdf(docx: Path, update_toc: bool) -> bool:
    pdf = docx.with_suffix(".pdf")
    script = f'''
tell application "Microsoft Word"
    set wasRunning to running
    open POSIX file "{docx}"
    set d to active document
    {"repeat with t in (get tables of contents of d)" if update_toc else ""}
    {"    update t" if update_toc else ""}
    {"end repeat" if update_toc else ""}
    save d
    save as d file name "{pdf}" file format format PDF
    close d saving no
    if not wasRunning then quit
end tell'''
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=240)
    except subprocess.TimeoutExpired:
        print("调用 Word 超时（可能在等待授权对话框），跳过 PDF 导出")
        return False
    if r.returncode != 0:
        print("调用 Word 失败：", r.stderr.strip()[:300])
        return False
    print("已更新目录并导出", pdf)
    return True


if __name__ == "__main__":
    thesis_out = HERE / "毕业论文.docx"
    proposal_out = ROOT / "docs" / "开题报告.docx"
    build_thesis(thesis_out)
    build_proposal(proposal_out)
    if "--pdf" in sys.argv:
        word_update_and_pdf(thesis_out, update_toc=True)
        word_update_and_pdf(proposal_out, update_toc=False)
