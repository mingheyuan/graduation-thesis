"""对已有的实验输出做进一步分析（不调用模型）：

1. 关系抽取错误的类型分布（单智能体基线与完整流水线）；
2. 按句内标注三元组数分组的关系 F1；
3. 审核智能体剔除、改类型的实体与标注的符合情况（CoNLL04）；
4. 文档级数据上审核拒绝与反馈补充的三元组与标注的符合情况（Re-DocRED 200 篇）；
5. 稳健性检查：单智能体基线有几篇文档的输出因重复生成被截断、最终为空，去掉这些文档后重新比较。

用法: python experiments/analyze_errors.py   （结果写入 results/error_analysis.json）
"""
from __future__ import annotations

import json

import run_document as rd
from common import RESULTS_DIR, SEED
from datasets import load_conll04, load_duie, load_redocred, sample_ids
from metrics import entity_set, micro, norm_key, paired_bootstrap, prf, triple_set

read = lambda p: [json.loads(line) for line in open(p, encoding="utf-8")]  # noqa: E731
FINAL = ("accepted", "unreviewed")


def overlap(a: str, b: str) -> bool:
    return bool(a) and bool(b) and a != b and (a in b or b in a)


def classify(t: tuple, others: set, unmatched: str) -> str:
    """把一条错误三元组与另一侧（多报对标注、漏报对预测）的三元组对照归类，两侧使用同一套规则。"""
    h, r, x = t
    if any(o[0] == h and o[2] == x for o in others):              # 头尾相同、关系名不同
        return "关系类型选错"
    if (x, r, h) in others:                                       # 关系名相同、头尾互换
        return "方向颠倒"
    if any(o[1] == r and (o[0] == h or overlap(o[0], h)) and (o[2] == x or overlap(o[2], x)) for o in others):
        return "实体边界不一致"                                    # 关系名相同、实体相同或互相包含
    if any((o[0] == x and o[2] == h) or (o[1] != r and (o[0] == h or overlap(o[0], h)) and (o[2] == x or overlap(o[2], x)))
           for o in others):                                      # 关系名不同，且头尾互换或实体互相包含
        return "关系类型选错"
    return unmatched


def classify_fp(t: tuple, gold: set) -> str:
    return classify(t, gold, "标注中无对应关系")


def classify_fn(g: tuple, pred: set) -> str:
    return classify(g, pred, "完全遗漏")


def final_set(row: dict) -> set:
    return triple_set([(t["head"], t["relation"], t["tail"]) for t in row["triples"] if t["status"] in FINAL])


def error_types(data, rows) -> dict:
    fp: dict[str, int] = {}
    fn: dict[str, int] = {}
    missing_rejected = 0
    for s, r in zip(data, rows):
        gold, pred = triple_set(s.triples), final_set(r)
        for t in pred - gold:
            k = classify_fp(t, gold)
            fp[k] = fp.get(k, 0) + 1
        rejected = triple_set([(t["head"], t["relation"], t["tail"]) for t in r["triples"] if t["status"] == "rejected"])
        for g in gold - pred:
            k = classify_fn(g, pred)
            fn[k] = fn.get(k, 0) + 1
            if k == "完全遗漏" and g in rejected:      # 抽取出来了，但被审核智能体拒绝
                missing_rejected += 1
    return {"fp": dict(sorted(fp.items(), key=lambda kv: -kv[1])), "fp_total": sum(fp.values()),
            "fn": dict(sorted(fn.items(), key=lambda kv: -kv[1])), "fn_total": sum(fn.values()),
            "fn_missing_rejected_by_audit": missing_rejected}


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


def document_robustness(data, results_dir) -> dict:
    """单智能体基线输出为空的文档（输出陷入重复、被截断）对文档级比较的影响。"""
    configs = ["single", "single_selfcheck", "ma_extract", "ma_fusion", "ma_full"]
    rows = {c: read(results_dir / f"{c}.jsonl") for c in configs}
    empty = [i for i, r in enumerate(rows["single"]) if not r["triples"]]
    keep = [i for i in range(len(data)) if i not in empty]
    rel = {c: [rd.evaluate_doc(rows[c][i], data[i])["rel"] for i in keep] for c in configs}
    out = {"baseline_empty_docs": [data[i].id for i in empty], "n_kept": len(keep),
           "relation_fact": {c: {k: round(v, 4) for k, v in micro(rel[c]).items() if k in ("p", "r", "f1")} for c in configs}}
    for a, b in (("single", "ma_full"), ("single", "single_selfcheck"), ("single_selfcheck", "ma_full")):
        t = paired_bootstrap(rel[a], rel[b])
        out[f"{b}_vs_{a}"] = {"delta_f1": round(t["delta_f1"], 4), "ci95": [round(x, 4) for x in t["ci95"]], "p_value": t["p_value"]}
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
    docs = sample_ids(pool, 200, SEED, "redocred_dev_main")
    res["redocred"] = {"audit": document_audit(docs, read(RESULTS_DIR / "redocred-main" / "ma_full.jsonl")),
                       "robustness": document_robustness(docs, RESULTS_DIR / "redocred-main")}
    (RESULTS_DIR / "error_analysis.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
