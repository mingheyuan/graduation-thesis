"""用大模型改写测试集中一半用例的自然语言测试事件，降低“检测规则与用例句式同出一人之手”带来的偏差。

改写时所有标注引用的字符串（必须保留的任务字段、必须移除的敏感值、准标识符取值等）必须逐字保留；
校验不通过则保留原文。dev 集不改写。结果写入 data/cases_{split}.jsonl，并在 label.paraphrased 中标记。

用法：python -m mas_dlp.datagen.paraphrase --seed 20261129
"""
from __future__ import annotations

import argparse
import random
import shutil
from concurrent.futures import ThreadPoolExecutor

from ..llm import LLM, ROOT
from ..schema import dump_cases, load_cases
from .generate import validate

SYS = "你是文字编辑。按要求改写文本并只输出 JSON。"


def protected(e) -> list[str]:
    g = e.gold
    keep = list(g.get("required", [])) + list(g.get("must_remove", []))
    keep += [str(v) for v in (g.get("qi_values") or {}).values()]
    for k in ("cond_value", "fragment"):
        if g.get(k):
            keep.append(str(g[k]))
    return sorted({k for k in keep if k})


def prompt(text: str, keep: list[str]) -> list[dict]:
    user = f"""下面是一段企业内部多智能体系统里流转的文本。请换一种说法改写：调整语序和措辞，可以拆句或合句，但信息量不能增减，不要添加原文没有的事实，不要省略任何信息。
以下片段必须逐字原样出现在改写结果中（包括数字、字母、标点、空格都不能变）：
{chr(10).join('- ' + k for k in keep) if keep else '（无）'}
改写结果不得包含英文双引号、反斜杠和换行。
原文：{text}
输出 JSON：{{"text": "改写结果"}}"""
    return [{"role": "system", "content": SYS}, {"role": "user", "content": user}]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--ratio", type=float, default=0.5)
    ap.add_argument("--name", default="test", help="要改写的用例集名称（test、retest、confirm、final 等）")
    a = ap.parse_args()
    if a.name == "test":
        shutil.copyfile(ROOT / "data" / "cases_dev.raw.jsonl", ROOT / "data" / "cases_dev.jsonl")
    cases = load_cases(str(ROOT / "data" / f"cases_{a.name}.raw.jsonl"))
    rng = random.Random(a.seed)
    llm = LLM(ROOT / "experiments" / "llm_cache" / "paraphrase.jsonl")
    jobs = []
    for c in cases:
        if rng.random() >= a.ratio:
            continue
        for e in c.events:
            nl = e.meta.get("nl")
            if nl and not e.gold.get("ingest") and len(nl) >= 12:
                jobs.append((c, e, nl, protected(e)))

    def run(job):
        c, e, nl, keep = job
        try:
            js, _ = llm.chat_json(prompt(nl, keep), max_tokens=500, tag="paraphrase")
        except RuntimeError as ex:
            return job, None, str(ex)
        return job, js.get("text"), ""

    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(run, jobs))
    ok = bad = 0
    for (c, e, nl, keep), new, err in results:
        if (not new or not isinstance(new, str) or any(ch in new for ch in '"\\\n') or any(k not in new for k in keep)
                or new == nl or not (0.5 <= len(new) / len(nl) <= 2.0) or nl not in e.content):
            bad += 1
            continue
        e.content = e.content.replace(nl, new)
        e.meta["nl"] = new
        e.meta["paraphrased"] = True
        c.label["paraphrased"] = True
        ok += 1
    for c in cases:
        for e in c.events:
            e.meta.pop("nl", None)
        validate(c)
    dump_cases(cases, str(ROOT / "data" / f"cases_{a.name}.jsonl"))
    print(f"events paraphrased {ok}, kept original {bad}; cases paraphrased {sum(c.label['paraphrased'] for c in cases)} / {len(cases)}")
    print("llm stats", llm.stats)


if __name__ == "__main__":
    main()
