"""对已有的实验输出做进一步分析（不调用模型）：

1. 关系抽取错误的类型分布（单智能体基线与完整系统）；
2. 按句内标注三元组数分组的关系 F1；
3. 审核智能体剔除、改类型的实体与标注的符合情况（CoNLL04）；
4. 文档级数据上审核拒绝与反馈补充的三元组与标注的符合情况（Re-DocRED 100 篇子集）。

用法: python experiments/analyze_errors.py   （结果写入 results/error_analysis.json）
"""
from __future__ import annotations

import json

import run_document as rd
from common import RESULTS_DIR, SEED
from datasets import load_conll04, load_duie, load_redocred, sample_ids
from metrics import entity_set, norm_key, prf, triple_set

read = lambda p: [json.loads(line) for line in open(p, encoding="utf-8")]  # noqa: E731
FINAL = ("accepted", "unreviewed")


def overlap(a: str, b: str) -> bool:
    return bool(a) and bool(b) and a != b and (a in b or b in a)


def classify_fp(t: tuple, gold: set) -> str:
    h, r, x = t
    if any(g[0] == h and g[2] == x for g in gold):
        return "关系类型选错"
    if (x, r, h) in gold:
        return "方向颠倒"
    if any(g[1] == r and (g[0] == h or overlap(g[0], h)) and (g[2] == x or overlap(g[2], x)) for g in gold):
        return "实体边界不一致"
    if any((g[0] == x and g[2] == h) or (g[1] != r and (g[0] == h or overlap(g[0], h)) and (g[2] == x or overlap(g[2], x)))
           for g in gold):
        return "关系类型选错"
    return "标注中无对应关系"


def classify_fn(g: tuple, pred: set) -> str:
    h, r, x = g
    if any(p[0] == h and p[2] == x for p in pred):
        return "关系类型选错"
    if (x, r, h) in pred:
        return "方向颠倒"
    if any(p[1] == r and (p[0] == h or overlap(p[0], h)) and (p[2] == x or overlap(p[2], x)) for p in pred):
        return "实体边界不一致"
    return "完全遗漏"


def final_set(row: dict) -> set:
    return triple_set([(t["head"], t["relation"], t["tail"]) for t in row["triples"] if t["status"] in FINAL])


def error_types(data, rows) -> dict:
    fp: dict[str, int] = {}
    fn: dict[str, int] = {}
    for s, r in zip(data, rows):
        gold, pred = triple_set(s.triples), final_set(r)
        for t in pred - gold:
            k = classify_fp(t, gold)
            fp[k] = fp.get(k, 0) + 1
        for g in gold - pred:
            k = classify_fn(g, pred)
            fn[k] = fn.get(k, 0) + 1
    return {"fp": dict(sorted(fp.items(), key=lambda kv: -kv[1])), "fp_total": sum(fp.values()),
            "fn": dict(sorted(fn.items(), key=lambda kv: -kv[1])), "fn_total": sum(fn.values())}


def by_gold_count(data, rows) -> dict:
    buckets: dict[str, list[int]] = {}
    for s, r in zip(data, rows):
        gold, pred = triple_set(s.triples), final_set(r)
        key = "1" if len(gold) <= 1 else ("2" if len(gold) == 2 else ("3-4" if len(gold) <= 4 else "5+"))
        b = buckets.setdefault(key, [0, 0, 0, 0])
        b[0] += len(pred & gold)
        b[1] += len(pred)
        b[2] += len(gold)
        b[3] += 1
    return {k: {**{m: round(v, 4) for m, v in prf(*b[:3]).items() if m in ("p", "r", "f1")}, "sentences": b[3], "gold": b[2]}
            for k, b in sorted(buckets.items())}


def entity_audit(data, before, after) -> dict:
    out = {"dropped_total": 0, "dropped_not_in_gold": 0, "dropped_in_gold": 0,
           "retyped_total": 0, "retyped_to_gold": 0, "retyped_from_gold": 0}
    for s, b, a in zip(data, before, after):
        gold = entity_set(s.entities)
        gold_names = {n for n, _ in gold}
        eb, ea = entity_set(b["entities"]), entity_set(a["entities"])
        names_after = {n: t for n, t in ea}
        for n, t in eb:
            if n not in names_after:
                out["dropped_total"] += 1
                out["dropped_in_gold" if (n, t) in gold else "dropped_not_in_gold"] += 1
            elif names_after[n] != t and (n, names_after[n]) not in eb:
                out["retyped_total"] += 1
                out["retyped_to_gold"] += int((n, names_after[n]) in gold)
                out["retyped_from_gold"] += int((n, t) in gold)
        _ = gold_names
    return out


def document_audit(data, rows) -> dict:
    out = {"rejected_not_in_gold": 0, "rejected_in_gold": 0, "feedback_in_gold": 0, "feedback_not_in_gold": 0,
           "revised_in_gold": 0, "revised_not_in_gold": 0}
    for s, r in zip(data, rows):
        gold_of: dict[str, set[int]] = {}
        for i, c in enumerate(s.clusters):
            for n in c["names"]:
                gold_of.setdefault(norm_key(n), set()).add(i)
        node_gold = {n["id"]: set().union(*[gold_of.get(norm_key(x), set()) for x in [n["name"], *n["aliases"]]]) for n in r["nodes"]}
        facts = {(h, rd.PID2NAME[p], t) for h, p, t in s.cluster_triples}
        for t in r["triples"]:
            hit = any((h, t["relation"], x) in facts for h in node_gold.get(t["head"], ()) for x in node_gold.get(t["tail"], ()))
            if t["status"] == "rejected":
                out["rejected_in_gold" if hit else "rejected_not_in_gold"] += 1
            elif t["source"] == "feedback":
                out["feedback_in_gold" if hit else "feedback_not_in_gold"] += 1
            elif t["source"] == "revise":
                out["revised_in_gold" if hit else "revised_not_in_gold"] += 1
    return out


def main() -> None:
    conll = load_conll04("test")
    duie = sample_ids(load_duie("dev"), 1000, SEED, "duie_dev_main")
    res: dict = {}
    for name, data in (("conll04", conll), ("duie", duie)):
        d = RESULTS_DIR / f"{name}-main"
        rows = {c: read(d / f"{c}.jsonl") for c in ("single", "single_selfcheck", "ma_extract", "ma_full")}
        res[name] = {
            "error_types": {c: error_types(data, rows[c]) for c in ("single", "ma_full")},
            "by_gold_triples": {c: by_gold_count(data, rows[c]) for c in ("single", "single_selfcheck", "ma_full")},
        }
    d = RESULTS_DIR / "conll04-main"
    res["conll04"]["entity_audit"] = entity_audit(conll, read(d / "ma_extract.jsonl"), read(d / "ma_full.jsonl"))

    train = load_redocred("train")
    examples = rd.pick_examples(train)
    pool = [s for s in load_redocred("dev") if s not in examples]
    docs = sample_ids(pool, 200, SEED, "redocred_dev_main")[:100]
    res["redocred_sub100"] = {"audit": document_audit(docs, read(RESULTS_DIR / "redocred-main-sub100" / "ma_full.jsonl"))}
    (RESULTS_DIR / "error_analysis.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
