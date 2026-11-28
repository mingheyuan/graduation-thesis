"""统计审核智能体各类决定的正误：被拒绝/修正/反馈补充的三元组中，有多少在标注里。

用法: python experiments/analyze_audit.py   （结果写入 results/audit_analysis.json）
"""
from __future__ import annotations

import json

from common import RESULTS_DIR, SEED
from datasets import load_conll04, load_duie, sample_ids
from metrics import norm_key, triple_set


def analyze(data, rows) -> dict:
    out = {"rejected_not_in_gold": 0, "rejected_in_gold": 0, "revised_in_gold": 0, "revised_not_in_gold": 0,
           "feedback_in_gold": 0, "feedback_not_in_gold": 0}
    for s, r in zip(data, rows):
        gold = triple_set(s.triples)
        for t in r["triples"]:
            hit = (norm_key(t["head"]), t["relation"], norm_key(t["tail"])) in gold
            if t["status"] == "rejected":
                out["rejected_in_gold" if hit else "rejected_not_in_gold"] += 1
            elif t["status"] == "accepted" and t["source"] == "revise":
                out["revised_in_gold" if hit else "revised_not_in_gold"] += 1
            elif t["status"] == "accepted" and t["source"] == "feedback":
                out["feedback_in_gold" if hit else "feedback_not_in_gold"] += 1
    # 大模型给出的置信度分布（只看经大模型核验后通过或待复核的条目；规则拒绝时程序写入的 1.0 不算）
    conf: dict[str, int] = {}
    for r in rows:
        for t in r["triples"]:
            if t["confidence"] is not None and t["status"] != "rejected":
                key = f"{t['confidence']:.2f}"
                conf[key] = conf.get(key, 0) + 1
    out["confidence_distribution"] = dict(sorted(conf.items()))
    n = out["rejected_in_gold"] + out["rejected_not_in_gold"]
    out["rejection_precision"] = round(out["rejected_not_in_gold"] / n, 4) if n else None
    return out


def main() -> None:
    read = lambda p: [json.loads(line) for line in open(p, encoding="utf-8")]  # noqa: E731
    result = {
        "conll04": analyze(load_conll04("test"), read(RESULTS_DIR / "conll04-main" / "ma_full.jsonl")),
        "duie": analyze(sample_ids(load_duie("dev"), 1000, SEED, "duie_dev_main"), read(RESULTS_DIR / "duie-main" / "ma_full.jsonl")),
    }
    (RESULTS_DIR / "audit_analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
