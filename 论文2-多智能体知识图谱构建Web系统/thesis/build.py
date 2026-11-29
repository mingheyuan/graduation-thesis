"""由 thesis/src/ 下的章节源文件生成论文成品。

源文件中用 [@文献键] 引用文献（键见 literature/verified_refs.json）。本脚本：
1. 按首次引用的顺序给文献编号，把 [@key] 替换为 [n]，相邻的引用合并为 [1,2] 或 [3-5]；
2. 按 GB/T 7714 的著录格式生成 参考文献.md；
3. 在 thesis/ 下输出每章一个 Markdown 文件，以及合并的 论文全稿.md；
4. 检查图片链接是否存在，统计各章字数。

用法: python thesis/build.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
REFS = {r["key"]: r for r in json.loads((HERE.parent / "literature" / "verified_refs.json").read_text(encoding="utf-8"))}
CITE = re.compile(r"(?:\[@[A-Za-z0-9_]+\])+")
PARTICLES = {"de", "van", "von", "der", "den", "la", "le", "di", "da", "dos", "del"}


def en_name(name: str) -> str:
    """Aidan Hogan -> HOGAN A；Gerard de Melo -> DE MELO G"""
    parts = name.replace(".", " ").split()
    if len(parts) == 1:
        return parts[0]
    k = len(parts) - 1
    while k > 1 and parts[k - 1].lower() in PARTICLES:
        k -= 1
    family = " ".join(parts[k:]).upper()
    initials = " ".join(p[0].upper() for p in parts[:k] if p)
    return f"{family} {initials}"


def authors(ref: dict) -> str:
    names = ref["authors"]
    if ref["lang"] == "zh":
        return "，".join(names[:3]) + ("，等" if len(names) > 3 else "")
    return ", ".join(en_name(n) for n in names[:3]) + (", et al" if len(names) > 3 else "")


def gbt(ref: dict) -> str:
    a, title, year = authors(ref), ref["title"].rstrip("."), ref["year"]
    doi = f" DOI: {ref['doi']}." if ref.get("doi") else ""
    if ref["type"] == "journal":
        vol = str(ref.get("volume") or "")
        if ref.get("issue"):
            vol += f"({ref['issue']})"
        pages = f": {ref['pages']}" if ref.get("pages") else ""
        return f"{a}. {title}[J]. {ref['venue']}, {year}{', ' + vol if vol else ''}{pages}.{doi}"
    if ref["type"] == "conference":
        pub = f" {ref['publisher']}," if ref.get("publisher") else ""
        pages = f": {ref['pages']}" if ref.get("pages") else ""
        return f"{a}. {title}[C]//{ref['venue']}.{pub} {year}{pages}.{doi}"
    if ref["type"] == "book":
        return f"{a}. {title}[M]. 北京: {ref['publisher']}, {year}."
    return f"{a}. {title}[EB/OL]. arXiv: {ref['arxiv_id']}, {year}. https://arxiv.org/abs/{ref['arxiv_id']}."


def compress(nums: list[int]) -> str:
    nums = sorted(set(nums))
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if i == j else (f"{nums[i]}-{nums[j]}" if j - i >= 2 else f"{nums[i]},{nums[j]}"))
        i = j + 1
    return "[" + ",".join(out) + "]"


def count_chars(text: str) -> int:
    """粗略字数：汉字数 + 英文单词数 + 数字串数（不计 Markdown 标记、代码块和表格分隔线）。"""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    return len(re.findall(r"[一-鿿]", text)) + len(re.findall(r"[A-Za-z]+|\d+(?:\.\d+)?", text))


def main() -> None:
    order: dict[str, int] = {}
    outputs: list[tuple[str, str]] = []
    problems: list[str] = []

    def number(match: re.Match) -> str:
        nums = []
        for key in re.findall(r"\[@([A-Za-z0-9_]+)\]", match.group(0)):
            if key not in REFS:
                problems.append(f"未知文献键: {key}")
                continue
            order.setdefault(key, len(order) + 1)
            nums.append(order[key])
        return compress(nums) if nums else ""

    for path in sorted(SRC.glob("*.md")):
        text = CITE.sub(number, path.read_text(encoding="utf-8"))
        for img in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text):
            if not (HERE / img).exists():
                problems.append(f"{path.name}: 图片不存在 {img}")
        outputs.append((path.name, text))

    ref_lines = ["# 参考文献", ""]
    for key, n in sorted(order.items(), key=lambda kv: kv[1]):
        ref_lines += [f"[{n}] {gbt(REFS[key])}", ""]
    refs_md = "\n".join(ref_lines)

    # 清理旧的生成文件后重新输出
    for old in HERE.glob("*.md"):
        if old.name != "README.md":
            old.unlink()
    names = []
    for name, text in outputs:
        if name.startswith("09-"):  # 参考文献排在致谢之前
            (HERE / "09-参考文献.md").write_text(refs_md, encoding="utf-8")
            names.append("09-参考文献.md")
            name = "10-致谢.md"
        (HERE / name).write_text(text, encoding="utf-8")
        names.append(name)
    merged = "\n\n".join((HERE / n).read_text(encoding="utf-8").rstrip() for n in names) + "\n"
    (HERE / "论文全稿.md").write_text(merged, encoding="utf-8")

    n_zh = sum(1 for k in order if REFS[k]["lang"] == "zh")
    print(f"参考文献 {len(order)} 篇（中文 {n_zh}，外文 {len(order) - n_zh}）")
    total = 0
    for name in names:
        c = count_chars((HERE / name).read_text(encoding="utf-8"))
        if not name.startswith(("09-", "10-")):
            total += c
        print(f"  {name:28s} {c:6d} 字")
    print(f"正文合计（摘要至第 8 章）约 {total} 字")
    for p in problems:
        print("问题:", p)
    if problems:
        raise SystemExit(1)




def build_proposal() -> None:
    """生成开题报告：docs/src/开题报告.md -> docs/开题报告.md（引用独立编号，文末附参考文献）。"""
    docs = HERE.parent / "docs"
    order: dict[str, int] = {}

    def number(match: re.Match) -> str:
        nums = []
        for key in re.findall(r"\[@([A-Za-z0-9_]+)\]", match.group(0)):
            order.setdefault(key, len(order) + 1)
            nums.append(order[key])
        return compress(nums)

    text = CITE.sub(number, (docs / "src" / "开题报告.md").read_text(encoding="utf-8")).rstrip() + "\n\n"
    text += "\n\n".join(f"[{n}] {gbt(REFS[key])}" for key, n in sorted(order.items(), key=lambda kv: kv[1])) + "\n"
    (docs / "开题报告.md").write_text(text, encoding="utf-8")
    print(f"开题报告：参考文献 {len(order)} 篇，约 {count_chars(text)} 字")


def export_docx() -> None:
    """可选：用 pandoc 把全稿导出为 Word 文档（需要 `pip install pypandoc-binary`）。

    导出的文档只是内容底稿，便于往学校的 Word 模板里搬运；版式需按学校要求重新排。
    """
    import pypandoc

    # 图片下方已有单独的图题行，导出时去掉图片的替代文字，避免 Word 中出现两个图题
    text = re.sub(r"!\[[^\]]*\]\(", "![](", (HERE / "论文全稿.md").read_text(encoding="utf-8"))
    pypandoc.convert_text(
        text, "docx", outputfile=str(HERE / "论文全稿.docx"),
        format="markdown+tex_math_dollars+pipe_tables-implicit_figures",
        extra_args=[f"--resource-path={HERE}", "--toc", "--toc-depth=3"],
    )
    print("已导出", HERE / "论文全稿.docx")


if __name__ == "__main__":
    import sys

    main()
    build_proposal()
    if "--docx" in sys.argv:
        export_docx()
