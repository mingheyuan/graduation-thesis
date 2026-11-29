"""由 verified_refs.json 生成 BibTeX 文件 thesis/refs.bib（配合 gbt7714 宏包按 GB/T 7714 著录）。

用法: python literature/make_bib.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "thesis" / "refs.bib"
PARTICLES = {"de", "van", "von", "der", "den", "la", "le", "di", "da", "dos", "del"}
ESCAPE = {"&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_", "$": r"\$"}


def tex(text: str) -> str:
    text = re.sub(r'"([^"]*)"', r"``\1''", str(text))        # 直引号换成 TeX 的成对引号
    return re.sub(r"[&%#_$]", lambda m: ESCAPE[m.group(0)], text)


def en_name(name: str) -> str:
    """Aidan Hogan -> Hogan, Aidan；Gerard de Melo -> de Melo, Gerard（姓前的小品词归入姓）。"""
    parts = name.split()
    if len(parts) == 1:
        return "{" + parts[0] + "}"
    k = len(parts) - 1
    while k > 1 and parts[k - 1].lower() in PARTICLES:
        k -= 1
    family = " ".join(parts[k:])
    if not family.isascii():          # BibTeX 不会把带重音的字母转成大写，这里直接写成大写并用花括号保护
        family = "{" + family.upper() + "}"
    return f"{family}, {' '.join(parts[:k])}"


def entry(ref: dict) -> str:
    zh = ref["lang"] == "zh"
    names = ref["authors"] if zh else [en_name(n) for n in ref["authors"]]
    fields: list[tuple[str, str]] = [("author", " and ".join(tex(n) for n in names)),
                                     ("title", "{" + tex(ref["title"].rstrip(".")) + "}"),
                                     ("year", str(ref["year"]))]
    kind = ref["type"]
    if kind == "journal":
        btype = "article"
        fields += [("journal", tex(ref["venue"])), ("volume", str(ref.get("volume") or "")),
                   ("number", str(ref.get("issue") or "")), ("pages", str(ref.get("pages") or "").replace("-", "--"))]
    elif kind == "conference":
        btype = "inproceedings"
        fields += [("booktitle", "{" + tex(ref["venue"]) + "}"), ("publisher", tex(ref.get("publisher") or "")),
                   ("pages", str(ref.get("pages") or "").replace("-", "--"))]
    elif kind == "book":
        btype = "book"
        fields += [("address", "北京"), ("publisher", tex(ref.get("publisher") or ""))]
    else:  # 预印本
        btype = "misc"
        fields += [("howpublished", f"arXiv: {ref['arxiv_id']}"), ("url", f"https://arxiv.org/abs/{ref['arxiv_id']}")]
    if ref.get("doi") and kind != "preprint":
        fields.append(("doi", ref["doi"]))
    if zh:
        fields.append(("language", "chinese"))
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields if v)
    return f"@{btype}{{{ref['key']},\n{body}\n}}\n"


def main() -> None:
    refs = json.loads((HERE / "verified_refs.json").read_text(encoding="utf-8"))
    head = "% 本文件由 literature/make_bib.py 根据 literature/verified_refs.json 生成，请勿手工修改。\n\n"
    OUT.write_text(head + "\n".join(entry(r) for r in refs), encoding="utf-8")
    print(f"已生成 {OUT}（{len(refs)} 条）")


if __name__ == "__main__":
    main()
