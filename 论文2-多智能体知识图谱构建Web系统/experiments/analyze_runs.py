"""汇总同一组句子级实验的多次独立运行，估计"同样的输入、重新调用模型"带来的波动（不调用模型）。

每次运行使用各自独立的缓存（run_sentence.py --rep N），样本、提示词和参数完全相同。
用法: python experiments/analyze_runs.py   （结果写入 results/run_variance.json）
"""
from __future__ import annotations

import json
import statistics

from common import RESULTS_DIR

CONFIGS = ["single", "single_selfcheck", "ma_extract", "ma_audit_rule", "ma_audit_nofb", "ma_full"]
PAIRS = [("single", "single_selfcheck"), ("single", "ma_extract"), ("single_selfcheck", "ma_audit_rule"),
         ("ma_extract", "ma_audit_rule"), ("ma_audit_rule", "ma_audit_nofb"), ("ma_audit_nofb", "ma_full"),
         ("single_selfcheck", "ma_full"), ("single", "ma_full")]


def main() -> None:
    out: dict = {}
    for ds in ("conll04", "duie"):
        dirs = [RESULTS_DIR / f"{ds}-main"] + sorted(RESULTS_DIR.glob(f"{ds}-main-rep*"))
        runs = [json.loads((d / "metrics.json").read_text(encoding="utf-8")) for d in dirs if (d / "metrics.json").exists()]
        if len(runs) < 2:
            continue
        res: dict = {"runs": [d.name for d in dirs], "n": runs[0]["n"], "configs": {}, "pairs": {}}
        for c in CONFIGS:
            entry = {}
            for metric in ("p", "r", "f1"):
                vals = [100 * r["metrics"][c]["relation"][metric] for r in runs]
                entry[metric] = {"values": [round(v, 2) for v in vals], "mean": round(statistics.mean(vals), 2),
                                 "std": round(statistics.stdev(vals), 2)}
            vals = [100 * r["metrics"][c]["entity"]["f1"] for r in runs]
            entry["entity_f1"] = {"values": [round(v, 2) for v in vals], "mean": round(statistics.mean(vals), 2),
                                  "std": round(statistics.stdev(vals), 2)}
            res["configs"][c] = entry
        for a, b in PAIRS:
            deltas, ps = [], []
            for r in runs:
                t = r["significance"][f"{b}_vs_{a}"]["relation"]
                deltas.append(round(100 * t["delta_f1"], 2))
                ps.append(round(t["p_value"], 3))
            res["pairs"][f"{b}_vs_{a}"] = {"deltas": deltas, "p_values": ps, "mean": round(statistics.mean(deltas), 2),
                                           "all_positive": all(d > 0 for d in deltas), "all_negative": all(d < 0 for d in deltas)}
        out[ds] = res
    (RESULTS_DIR / "run_variance.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
