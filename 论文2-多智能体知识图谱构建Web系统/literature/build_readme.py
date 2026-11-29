"""由 verified_refs.json 生成文献清单 README.md 与按主题分组的笔记 notes.md。"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOPICS = [
    ("kg_survey", "知识图谱综述与基础"),
    ("ie_classic", "信息抽取（传统与深度学习方法）"),
    ("dataset", "数据集"),
    ("llm_base", "大语言模型基础"),
    ("llm_ie_kgc", "基于大模型的信息抽取与图谱构建"),
    ("multi_agent", "多智能体与智能体反思"),
    ("multi_agent_kgc", "多智能体用于图谱构建与关系抽取"),
    ("fusion", "知识融合、实体对齐与实体消解"),
    ("kg_quality", "知识图谱质量校验"),
    ("visualization_db", "图数据库与可视化"),
]


def authors(ref: dict) -> str:
    a = ref["authors"]
    sep = ", " if ref["lang"] == "en" else "、"
    return sep.join(a[:3]) + (" 等" if len(a) > 3 and ref["lang"] == "zh" else " et al." if len(a) > 3 else "")


def source(ref: dict) -> str:
    parts = [ref.get("venue") or ref.get("publisher") or ""]
    vol, issue, pages = ref.get("volume"), ref.get("issue"), ref.get("pages")
    if vol:
        parts.append(f"{vol}({issue})" if issue else str(vol))
    if pages:
        parts.append(f"pp. {pages}")
    return ", ".join(p for p in parts if p)


def link(ref: dict) -> str:
    if ref.get("doi"):
        return f"[doi](https://doi.org/{ref['doi']})"
    if ref.get("arxiv_id"):
        return f"[arXiv](https://arxiv.org/abs/{ref['arxiv_id']})"
    return f"[link]({ref['url']})" if ref.get("url") else ""


def main() -> None:
    refs = json.loads((HERE / "verified_refs.json").read_text(encoding="utf-8"))
    n_zh = sum(r["lang"] == "zh" for r in refs)
    lines = [
        "# 文献清单",
        "",
        f"共 {len(refs)} 篇（中文 {n_zh} 篇，外文 {len(refs) - n_zh} 篇），每一篇的题名、作者、年份、出处都在 Crossref、ACL Anthology、"
        "arXiv 或期刊官网上核实过，核实来源记录在 `verified_refs.json` 的 `verified_via` 字段，核实过程见 `verification_log.md`。",
        "",
        "- `verified_refs.json`：完整书目数据（作者全名单、卷期页码、DOI）。",
        "- `notes.md`：按主题分组的阅读笔记。",
        "- `build_readme.py`：由 JSON 重新生成本文件和笔记。",
        "- `make_bib.py`：由 JSON 生成论文用的 BibTeX 文件 `thesis/refs.bib`。",
        "",
        "论文正文实际引用的文献是本清单的子集，见 `thesis/毕业论文.pdf` 的参考文献表。",
        "",
    ]
    notes = ["# 文献笔记", "", "要点依据各文献的摘要整理；标注「未读到摘要」的条目只核实了书目信息。", ""]
    n = 0
    for key, title in TOPICS:
        group = [r for r in refs if r["topic"] == key]
        if not group:
            continue
        lines += [f"## {title}", "", "| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |", "| --- | --- | --- | --- | --- | --- | --- |"]
        notes += [f"## {title}", ""]
        for r in group:
            n += 1
            lines.append(
                f"| {n} | {r['title']} | {authors(r)} | {r['year']} | {'中' if r['lang'] == 'zh' else '英'} | {source(r)} | {link(r)} |"
            )
            notes += [f"**[{n}] {r['title']}**（{authors(r)}，{r['year']}）", "", r.get("abstract_gist") or "未读到摘要", ""]
        lines.append("")
    (HERE / "README.md").write_text("\n".join(lines), encoding="utf-8")
    (HERE / "notes.md").write_text("\n".join(notes), encoding="utf-8")
    print(f"{len(refs)} refs -> README.md, notes.md")


if __name__ == "__main__":
    main()
