"""句子级抽取实验：比较单智能体基线与多智能体流水线的若干配置。

用法:
    python experiments/run_sentence.py conll04 --split test
    python experiments/run_sentence.py conll04 --split dev --limit 60 --tag devtune

每个系统配置的逐样本原始输出写入 experiments/results/{数据集}-{tag}/{配置}.jsonl，
汇总指标写入同目录的 metrics.json。大模型响应缓存在 experiments/cache/。
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor

from common import RESULTS_DIR, SEED, make_llm, schema_with_examples
from datasets import load_conll04, load_duie, sample_ids
from metrics import bootstrap_ci, counts, entity_set, macro_by_label, micro, paired_bootstrap, triple_set

from app.pipeline.blackboard import BuildOptions
from app.pipeline.orchestrator import Coordinator

# 被比较的系统配置。句子级数据上每个样本只有一个文本块，融合智能体只做名称归并，
# 对提及级评测没有影响，因此这里不单列"有无融合"的对比（融合的评估见 run_document.py）。
CONFIGS = {
    "single": BuildOptions(mode="single", fusion=False, audit=False, workers=1),
    "single_selfcheck": BuildOptions(mode="single", self_check=True, fusion=False, audit=False, workers=1),
    "ma_extract": BuildOptions(mode="multi", fusion=False, audit=False, workers=1),
    "ma_audit_rule": BuildOptions(mode="multi", fusion=False, audit=True, audit_llm=False, feedback=False, workers=1),
    "ma_audit_nofb": BuildOptions(mode="multi", fusion=False, audit=True, feedback=False, workers=1),
    "ma_full": BuildOptions(mode="multi", fusion=False, audit=True, feedback=True, workers=1),
}


def load(dataset: str, split: str, limit: int | None, tag: str):
    if dataset == "conll04":
        train, data = load_conll04("train"), load_conll04(split)
    elif dataset == "duie":
        train, data = load_duie("train"), load_duie(split)
    else:
        raise SystemExit(f"未知数据集 {dataset}")
    if limit and limit < len(data):
        # 示例句只从训练集的前 2000 条中选（见 common.schema_with_examples 的调用处），
        # 在训练集上调试提示词时，评测样本避开这部分
        pool = data[2000:] if split == "train" else data
        data = sample_ids(pool, limit, SEED, f"{dataset}_{split}_{tag}")
    return train, data


def run_config(name: str, options: BuildOptions, coordinator: Coordinator, schema, data, out_dir, workers: int):
    def one(sample):
        result = coordinator.build(sample.text, schema, options, chunks=[sample.text])
        triples = [
            {
                "head": t.head_mention, "relation": t.relation, "tail": t.tail_mention,
                "status": t.status, "source": t.source, "confidence": t.confidence,
                "flags": t.rule_flags, "reason": t.reason,
            }
            for t in result.triples
        ]
        return {
            "id": sample.id,
            "entities": [[e.name, e.type] for e in result.mention_entities()],
            "triples": triples,
            "stats": result.stats,
        }

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, data))
    with (out_dir / f"{name}.jsonl").open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return rows


def final_triples(row: dict, include_pending: bool = False) -> list[tuple[str, str, str]]:
    ok = {"accepted", "unreviewed"} | ({"pending"} if include_pending else set())
    return [(t["head"], t["relation"], t["tail"]) for t in row["triples"] if t["status"] in ok]


def evaluate(rows: list[dict], data, typed_entities: bool, relation_entities_only: bool) -> dict:
    gold_t = [triple_set(s.triples) for s in data]
    pred_t = [triple_set(final_triples(r)) for r in rows]
    pred_t_pending = [triple_set(final_triples(r, include_pending=True)) for r in rows]
    gold_e = [entity_set(s.entities, typed_entities) for s in data]
    if relation_entities_only:
        # 数据集只标注了参与关系的实体：预测端也只取最终三元组用到的实体
        pred_e = [{x for h, _, t in p for x in (h, t)} for p in pred_t]
        gold_e = [{x for h, _, t in g for x in (h, t)} for g in gold_t]
    else:
        pred_e = [entity_set(r["entities"], typed_entities) for r in rows]
    ce, ct = counts(pred_e, gold_e), counts(pred_t, gold_t)
    out = {
        "entity": {**micro(ce), "ci95": bootstrap_ci(ce)},
        "relation": {**micro(ct), "ci95": bootstrap_ci(ct)},
        "relation_macro": macro_by_label(pred_t, gold_t, lambda x: x[1]),
        "relation_incl_pending": micro(counts(pred_t_pending, gold_t)),
        "_ce": ce,
        "_ct": ct,
    }
    if not relation_entities_only and typed_entities:
        out["entity_macro"] = macro_by_label(pred_e, gold_e, lambda x: x[1])
    status = {}
    for r in rows:
        for t in r["triples"]:
            status[t["status"]] = status.get(t["status"], 0) + 1
            if t["source"] != "extract":
                status["source_" + t["source"]] = status.get("source_" + t["source"], 0) + 1
    out["triple_status"] = status
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=["conll04", "duie"])
    ap.add_argument("--split", default="test")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--tag", default="main")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rep", type=int, default=0, help="重复运行的编号：样本不变，使用独立的缓存和结果目录（-repN）")
    args = ap.parse_args()
    suffix = f"-rep{args.rep}" if args.rep else ""

    train, data = load(args.dataset, args.split, args.limit, args.tag)
    schema = schema_with_examples(args.dataset, train[:2000])
    llm = make_llm(f"{args.dataset}-{args.tag}{suffix}")
    coordinator = Coordinator(llm)
    out_dir = RESULTS_DIR / f"{args.dataset}-{args.tag}{suffix}"
    out_dir.mkdir(parents=True, exist_ok=True)
    typed = args.dataset == "conll04"
    rel_only = args.dataset == "duie"

    metrics, raw = {}, {}
    for name in args.configs.split(","):
        before = llm.usage.as_dict()
        t0 = time.time()
        rows = run_config(name, CONFIGS[name], coordinator, schema, data, out_dir, args.workers)
        m = evaluate(rows, data, typed, rel_only)
        after = llm.usage.as_dict()
        m["llm_usage"] = {k: after[k] - before[k] for k in after}
        m["wall_seconds"] = round(time.time() - t0, 1)
        raw[name] = (m.pop("_ce"), m.pop("_ct"))
        metrics[name] = m
        print(f"{name:14s} 实体 P={m['entity']['p']:.4f} R={m['entity']['r']:.4f} F1={m['entity']['f1']:.4f} | "
              f"关系 P={m['relation']['p']:.4f} R={m['relation']['r']:.4f} F1={m['relation']['f1']:.4f} | "
              f"{m['triple_status']} | calls={m['llm_usage']['calls']}", flush=True)

    # 配对自助检验：各配置相对单智能体基线、完整流水线相对仅抽取
    tests = {}
    for a, b in [("single", "ma_extract"), ("single", "ma_full"), ("ma_extract", "ma_full"),
                 ("single", "single_selfcheck"), ("single_selfcheck", "ma_extract"), ("single_selfcheck", "ma_audit_nofb"),
                 ("single_selfcheck", "ma_full"), ("single_selfcheck", "ma_audit_rule"),
                 ("ma_extract", "ma_audit_rule"), ("ma_extract", "ma_audit_nofb"), ("ma_audit_nofb", "ma_full"),
                 ("ma_audit_rule", "ma_audit_nofb"), ("ma_audit_rule", "ma_full")]:
        if a in raw and b in raw:
            tests[f"{b}_vs_{a}"] = {
                "entity": paired_bootstrap(raw[a][0], raw[b][0]),
                "relation": paired_bootstrap(raw[a][1], raw[b][1]),
            }
    summary = {
        "dataset": args.dataset, "split": args.split, "n": len(data), "seed": SEED,
        "model": llm.model, "n_fewshot": len(schema.examples),
        "metrics": metrics, "significance": tests,
    }
    (out_dir / "metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("结果写入", out_dir)


if __name__ == "__main__":
    main()
