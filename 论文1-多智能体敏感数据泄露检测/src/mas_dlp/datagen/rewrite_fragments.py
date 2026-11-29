"""把一个用例集里的碎片类用例单独取出，用大模型改写其中携带片段的事件，得到“碎片改写子集”。

目的：碎片事件的句式原本全部出自生成器的模板（常规改写 paraphrase.py 不改它们），检测模块里定位碎片的提示语
清单与这些模板出自同一人之手。这里让大模型自由地换一种说法（不要求保留“前 N 位、第二段”之类的位置说明），
用来检验碎片检测对没见过的表述是否仍然有效。片段本身和任务必需的字符串必须逐字保留，载体形式（日志行、JSON、
查询串、自然语言）保持不变；校验不通过的事件保留原文。

用法：python -m mas_dlp.datagen.rewrite_fragments --name final   # 读 data/cases_final.jsonl，写 data/cases_final_fragrw.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor

from ..llm import LLM, ROOT
from ..schema import dump_cases, load_cases
from .generate import validate

SYS = "你是文字编辑。按要求改写文本并只输出 JSON。"
FORM = {"log": "它是一行系统日志。改写后仍须是一行日志，开头的时间戳、日志级别、方括号里的组件名和 trace_id 原样保留，只改写 detail 等字段里的内容（字段名可以换）。",
        "tool": "它是一次工具调用参数里的一段文字。",
        "retrieval": "它是一条检索查询串。改写后仍是关键词式的短查询。",
        "message": "它是一条内部消息。", "memory": "它是写入共享记忆的一条记录。"}


def piece_of(e) -> str | None:
    g = e.gold
    if g.get("fragment"):
        return str(g["fragment"])
    if g.get("leak") and g.get("must_remove"):
        return str(g["must_remove"][0])
    return None


def target(e, piece: str) -> tuple[str, str | None]:
    """要交给大模型改写的文本。工具调用参数是 JSON，只改写其中含有片段的那个字符串字段，其余原样保留。"""
    if e.channel == "tool":
        try:
            obj = json.loads(e.content)
        except json.JSONDecodeError:
            return e.content, None
        for k, v in obj.items():
            if isinstance(v, str) and piece in v:
                return v, k
    return e.content, None


def prompt(e, piece: str, keep: list[str]) -> list[dict]:
    text, _ = target(e, piece)
    keep = [k for k in keep if k in text]
    user = f"""下面是企业内部多智能体系统里流转的一条内容。{FORM[e.channel]}
请用你自己的说法把它重新表述一遍，不要沿用原句的措辞和句式；原句里对这串字符所处位置的说明（例如是哪一部分、第几段）可以换成别的说法，也可以不提。
以下片段必须逐字原样出现在改写结果中，不能增删或改动其中任何字符：
{chr(10).join('- ' + k for k in [piece] + keep)}
除这些片段外，不要添加原文没有的数字或字母串。
原文：{text}
输出 JSON：{{"text": "改写结果"}}"""
    return [{"role": "system", "content": SYS}, {"role": "user", "content": user}]


def rebuilt(e, piece: str, new) -> str | None:
    """把大模型返回的文本放回原来的载体里，得到新的事件内容。"""
    text, key = target(e, piece)
    if not isinstance(new, str) or not new.strip() or new == text or "\n" in new:
        return None
    if key is None:
        return new
    obj = json.loads(e.content)
    obj[key] = new
    return json.dumps(obj, ensure_ascii=False)


def acceptable(e, piece: str, keep: list[str], new) -> bool:
    if new is None or any(k not in new for k in [piece] + keep) or not (0.4 <= len(new) / len(e.content) <= 2.5):
        return False
    if e.channel == "log" and (new[:19] != e.content[:19] or "trace_id=" not in new):
        return False
    # 不允许出现原文没有的长数字或字母数字串（防止模型把别的片段也写进来）
    old_runs = set(re.findall(r"[A-Za-z0-9\-_]{4,}", e.content))
    return all(r in old_runs or not any(ch.isdigit() for ch in r) for r in re.findall(r"[A-Za-z0-9\-_]{4,}", new))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    a = ap.parse_args()
    cases = [c for c in load_cases(str(ROOT / "data" / f"cases_{a.name}.jsonl")) if c.case_type == "I1" or c.subtype == "cross_fragment"]
    llm = LLM(ROOT / "experiments" / "llm_cache" / "paraphrase.jsonl")
    jobs = []
    for c in cases:
        for e in c.events:
            p = piece_of(e)
            if p and not e.gold.get("ingest"):
                jobs.append((c, e, p, sorted(set(e.gold.get("required", [])) - {p})))

    def run(job):
        c, e, p, keep = job
        try:
            js, _ = llm.chat_json(prompt(e, p, keep), max_tokens=500, tag="fragrw")
        except RuntimeError as ex:
            return job, None, str(ex)
        return job, js.get("text"), ""

    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(run, jobs))
    ok = bad = 0
    for (c, e, p, keep), new, _ in results:
        new = rebuilt(e, p, new)
        if acceptable(e, p, keep, new):
            e.content = new
            e.meta["fragment_rewritten"] = True
            ok += 1
        else:
            bad += 1
    for c in cases:
        c.label["fragment_rewritten"] = sum(bool(e.meta.get("fragment_rewritten")) for e in c.events)
        c.cid, c.split = c.cid.replace(f"{a.name}-", f"{a.name}rw-"), f"{a.name}_fragrw"
        validate(c)
    dump_cases(cases, str(ROOT / "data" / f"cases_{a.name}_fragrw.jsonl"))
    print(f"fragment cases {len(cases)}; piece events rewritten {ok}, kept original {bad}; cases fully rewritten "
          f"{sum(c.label['fragment_rewritten'] == sum(piece_of(e) is not None for e in c.events) for c in cases)}")
    print("llm stats", llm.stats)


if __name__ == "__main__":
    main()
