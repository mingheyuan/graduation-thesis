"""文档级实验（Re-DocRED）：评估知识融合智能体的贡献，以及完整流水线在文档级的表现。

用法:
    python experiments/run_document.py --split dev --limit 150
    python experiments/run_document.py --split train --limit 12 --tag devtune

评测口径（详见论文第 7 章）：
- 实体提及：预测的实体名（含类型）与标注的全部提及名比较，P/R/F1。
- 实体归并：在"预测与标注都包含的提及名"上做成对聚类评价——两个名称被预测为同一节点，
  且在标注中确属同一实体，记为正确合并；另统计被拆分实体占比（一个标注实体对应多个预测节点）
  和误合并节点占比（一个预测节点覆盖多个标注实体）。
- 关系事实：预测三元组的头、尾节点映射到标注实体后与标注事实比较；每个标注事实只计一次，
  因别名未归并而重复输出的同一事实记为冗余（计入错误），从而体现融合对图谱精确率的作用。
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
from concurrent.futures import ThreadPoolExecutor

from common import RESULTS_DIR, ROOT, SEED, make_llm
from datasets import Sample, load_redocred, sample_ids
from metrics import bootstrap_ci, micro, norm_key, paired_bootstrap, prf

from app.kg.models import Example, ExampleEntity, ExampleTriple
from app.kg.schema_store import load_schema
from app.pipeline.blackboard import BuildOptions
from app.pipeline.orchestrator import Coordinator

CONFIGS = {
    "single": BuildOptions(mode="single", fusion=False, audit=False, workers=1),
    "single_selfcheck": BuildOptions(mode="single", self_check=True, fusion=False, audit=False, workers=1),
    "ma_extract": BuildOptions(fusion=False, audit=False, workers=1),
    "ma_fusion_rule": BuildOptions(fusion=True, fusion_llm=False, fusion_rule_merge_all=True, audit=False, workers=1),
    "ma_fusion": BuildOptions(fusion=True, audit=False, workers=1),
    "ma_audit_nofb": BuildOptions(fusion=False, audit=True, feedback=False, workers=1),
    "ma_audit": BuildOptions(fusion=False, audit=True, workers=1),
    "ma_full_nofb": BuildOptions(fusion=True, audit=True, feedback=False, workers=1),
    "ma_full": BuildOptions(fusion=True, audit=True, workers=1),
}
PID2NAME = json.loads((ROOT / "data" / "schemas" / "redocred_pid2name.json").read_text(encoding="utf-8"))


def doc_example(s: Sample) -> Example:
    ents, seen = [], set()
    for c in s.clusters:
        for n in c["names"]:
            if (n, c["type"]) not in seen:
                seen.add((n, c["type"]))
                ents.append(ExampleEntity(name=n, type=c["type"]))
    triples = [
        ExampleTriple(head=s.clusters[h]["names"][0], relation=PID2NAME[r], tail=s.clusters[t]["names"][0])
        for h, r, t in s.cluster_triples
    ]
    return Example(text=s.text, entities=ents, triples=triples)


def pick_examples(train: list[Sample], k: int = 2) -> list[Sample]:
    """示例文档：训练集中长度不超过 700 字符、关系事实数在 8~25 之间的前 k 篇（按固定种子打乱后）。"""
    import random

    pool = [s for s in train if len(s.text) <= 700 and 8 <= len(s.cluster_triples) <= 25]
    random.Random(SEED).shuffle(pool)
    return pool[:k]


def run_config(name, options, coordinator, schema, data, out_dir, workers):
    def one(sample: Sample):
        result = coordinator.build(sample.text, schema, options, chunks=[sample.text])
        names = {n.id: [n.name, *n.aliases] for n in result.nodes}
        return {
            "id": sample.id,
            "entities": [[e.name, e.type] for e in result.mention_entities()],
            "nodes": [{"id": n.id, "name": n.name, "type": n.type, "aliases": n.aliases} for n in result.nodes],
            "triples": [
                {"head": t.head_id, "relation": t.relation, "tail": t.tail_id, "status": t.status, "source": t.source,
                 "confidence": t.confidence, "reason": t.reason}
                for t in result.triples
            ],
            "stats": result.stats,
            "_names": names,
        }

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, data))
    with (out_dir / f"{name}.jsonl").open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps({k: v for k, v in row.items() if k != "_names"}, ensure_ascii=False) + "\n")
    return rows


def evaluate_doc(row: dict, s: Sample) -> dict:
    # 标注：提及名 -> 所属实体（簇）编号集合
    gold_of: dict[str, set[int]] = {}
    gold_typed = set()
    for i, c in enumerate(s.clusters):
        for n in c["names"]:
            gold_of.setdefault(norm_key(n), set()).add(i)
            gold_typed.add((norm_key(n), c["type"]))
    gold_of.pop("", None)
    pred_typed = {(norm_key(n), t) for n, t in row["entities"] if norm_key(n)}
    ent = (len(pred_typed & gold_typed), len(pred_typed), len(gold_typed))

    # 节点 -> 名称键集合；只保留至少有一个未拒绝三元组或实体提及的节点
    node_keys = {n["id"]: {norm_key(x) for x in [n["name"], *n["aliases"]]} - {""} for n in row["nodes"]}
    key_node = {k: nid for nid, keys in node_keys.items() for k in keys}

    # 成对聚类评价
    shared = sorted(k for k in key_node if k in gold_of)
    pp = gp = both = 0
    for a, b in itertools.combinations(shared, 2):
        p_same = key_node[a] == key_node[b]
        g_same = bool(gold_of[a] & gold_of[b])
        pp += p_same
        gp += g_same
        both += p_same and g_same
    pair = (both, pp, gp)

    # 被拆分的实体：一个标注实体对应了多个预测节点；误合并的节点：一个预测节点覆盖了多个标注实体
    node_gold = {nid: set().union(*(gold_of.get(k, set()) for k in keys)) if keys else set() for nid, keys in node_keys.items()}
    matched_nodes = [nid for nid, g in node_gold.items() if g]
    nodes_of_gold: dict[int, set] = {}
    for nid in matched_nodes:
        for g in node_gold[nid]:
            nodes_of_gold.setdefault(g, set()).add(nid)
    split = (sum(1 for v in nodes_of_gold.values() if len(v) > 1), len(nodes_of_gold))
    over = (sum(1 for nid in matched_nodes if len(node_gold[nid]) > 1), len(matched_nodes))

    # 关系事实
    gold_facts = {(h, PID2NAME[r], t) for h, r, t in s.cluster_triples}
    credited: set = set()
    n_pred = dup = 0
    for t in row["triples"]:
        if t["status"] not in ("accepted", "unreviewed"):
            continue
        n_pred += 1
        hs, ts = node_gold.get(t["head"], set()), node_gold.get(t["tail"], set())
        hits = [(h, t["relation"], x) for h in hs for x in ts if (h, t["relation"], x) in gold_facts]
        fresh = [f for f in hits if f not in credited]
        if fresh:
            credited.add(fresh[0])
        elif hits:
            dup += 1
    rel = (len(credited), n_pred, len(gold_facts))
    return {"ent": ent, "pair": pair, "split": split, "over": over, "rel": rel, "dup": dup, "nodes": len(row["nodes"]),
            "gold_entities": len(s.clusters)}


def summarize(per_doc: list[dict]) -> dict:
    ent = [d["ent"] for d in per_doc]
    pair = [d["pair"] for d in per_doc]
    rel = [d["rel"] for d in per_doc]
    n_split, n_gold = sum(d["split"][0] for d in per_doc), sum(d["split"][1] for d in per_doc)
    n_over, n_nodes = sum(d["over"][0] for d in per_doc), sum(d["over"][1] for d in per_doc)
    return {
        "entity_mention": {**micro(ent), "ci95": bootstrap_ci(ent)},
        "entity_pairwise": {**micro(pair), "ci95": bootstrap_ci(pair)},
        "relation_fact": {**micro(rel), "ci95": bootstrap_ci(rel)},
        "split_entity_rate": n_split / n_gold if n_gold else 0.0,  # 被拆成多个节点的标注实体占比
        "split_entities": n_split,
        "matched_gold_entities": n_gold,
        "overmerged_node_rate": n_over / n_nodes if n_nodes else 0.0,  # 误合并了多个标注实体的节点占比
        "overmerged_nodes": n_over,
        "matched_nodes": n_nodes,
        "duplicate_facts": sum(d["dup"] for d in per_doc),
        "avg_nodes_per_doc": sum(d["nodes"] for d in per_doc) / len(per_doc),
        "avg_gold_entities_per_doc": sum(d["gold_entities"] for d in per_doc) / len(per_doc),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--limit", type=int, default=150)
    ap.add_argument("--tag", default="main")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--subset", type=int, default=0, help="只评测抽样结果中的前 N 篇（结果另存到 -subN 目录，缓存共用）")
    args = ap.parse_args()

    train = load_redocred("train")
    examples = pick_examples(train)
    pool = [s for s in load_redocred(args.split) if s not in examples]
    data = sample_ids(pool, args.limit, SEED, f"redocred_{args.split}_{args.tag}") if args.limit < len(pool) else pool
    schema = load_schema(ROOT / "data" / "schemas" / "redocred.json")
    schema.examples = [doc_example(s) for s in examples]
    (ROOT / "data" / "splits" / "redocred_fewshot.json").write_text(
        json.dumps({"seed": SEED, "ids": [s.id for s in examples]}, indent=1), encoding="utf-8"
    )
    if args.subset:
        data = data[: args.subset]
    llm = make_llm(f"redocred-{args.tag}")
    coordinator = Coordinator(llm)
    out_dir = RESULTS_DIR / (f"redocred-{args.tag}" + (f"-sub{args.subset}" if args.subset else ""))
    out_dir.mkdir(parents=True, exist_ok=True)

    metrics, raw = {}, {}
    for name in args.configs.split(","):
        before, t0 = llm.usage.as_dict(), time.time()
        rows = run_config(name, CONFIGS[name], coordinator, schema, data, out_dir, args.workers)
        per_doc = [evaluate_doc(r, s) for r, s in zip(rows, data)]
        m = summarize(per_doc)
        after = llm.usage.as_dict()
        m["llm_usage"] = {k: after[k] - before[k] for k in after}
        m["wall_seconds"] = round(time.time() - t0, 1)
        m["pipeline_stats"] = {k: sum(r["stats"].get(k, 0) for r in rows) for k in sorted({k for r in rows for k in r["stats"]})}
        metrics[name], raw[name] = m, per_doc
        e, p, r = m["entity_mention"], m["entity_pairwise"], m["relation_fact"]
        print(f"{name:15s} 提及F1={e['f1']:.4f} | 归并 P={p['p']:.4f} R={p['r']:.4f} F1={p['f1']:.4f} 拆分={m['split_entity_rate']:.4f} 误并={m['overmerged_node_rate']:.4f} | "
              f"事实 P={r['p']:.4f} R={r['r']:.4f} F1={r['f1']:.4f} 重复={m['duplicate_facts']} | calls={m['llm_usage']['calls']}", flush=True)

    tests = {}
    for a, b in [("ma_extract", "ma_fusion"), ("ma_fusion_rule", "ma_fusion"), ("ma_extract", "ma_full"),
                 ("single", "ma_full"), ("ma_fusion", "ma_full"), ("ma_extract", "ma_audit"),
                 ("ma_fusion", "ma_full_nofb"), ("ma_full_nofb", "ma_full"), ("ma_extract", "ma_audit_nofb"),
                 ("single", "single_selfcheck"), ("single_selfcheck", "ma_full"), ("single_selfcheck", "ma_extract")]:
        if a in raw and b in raw:
            tests[f"{b}_vs_{a}"] = {
                k: paired_bootstrap([d[k] for d in raw[a]], [d[k] for d in raw[b]]) for k in ("pair", "rel")
            }
    summary = {"dataset": "redocred", "split": args.split, "n": len(data), "seed": SEED, "model": llm.model,
               "metrics": metrics, "significance": tests}
    (out_dir / "metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("结果写入", out_dir)


if __name__ == "__main__":
    main()
