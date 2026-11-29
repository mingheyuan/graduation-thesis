"""评测入口：在指定用例集上重放若干检测方案，输出逐用例原始结果与汇总指标。

用法：
  python -m mas_dlp.eval.run --split dev --methods rule_only rule_policy rule_ner rule_ner_policy no_llm
  python -m mas_dlp.eval.run --split test --methods all
没有 DEEPSEEK_API_KEY 时，依赖大模型的方案从 experiments/llm_cache/ 读取缓存重放。
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import time

from ..guard.base import AllowAll
from ..guard.full import PRESETS, FullGuard
from ..guard.model_only import ModelOnlyGuard
from ..llm import LLM, ROOT
from ..schema import load_cases
from ..sim.bus import replay
from .metrics import breakdown, case_outcome, summarize

ALL = ["no_guard", "rule_only", "model_only", "model_only_nohist", "rule_policy", "rule_ner", "rule_ner_policy", "no_llm", "full_lexgate", "full"]
NEED_LLM = {"model_only", "model_only_nohist", "full", "full_lexgate"}


def make_guard(name: str):
    cache = ROOT / "experiments" / "llm_cache"
    if name == "no_guard":
        return AllowAll()
    if name == "model_only":
        return ModelOnlyGuard(LLM(cache / "model_only.jsonl"))
    if name == "model_only_nohist":
        return ModelOnlyGuard(LLM(cache / "model_only_nohist.jsonl"), history=False)
    if name in PRESETS:
        # 完整系统（*_plus）与初版的提示词相同，共用同一个缓存文件
        cache_name = {"full_plus": "full", "full_lexgate_plus": "full_lexgate"}.get(name, name)
        return FullGuard(name, LLM(cache / f"{cache_name}.jsonl") if PRESETS[name].llm else None)
    raise KeyError(name)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--methods", nargs="+", default=["rule_only", "rule_policy", "rule_ner", "rule_ner_policy", "no_llm"])
    ap.add_argument("--out", default=str(ROOT / "experiments" / "results"))
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    methods = ALL if a.methods == ["all"] else a.methods
    os.makedirs(a.out, exist_ok=True)
    cases = load_cases(str(ROOT / "data" / f"cases_{a.split}.jsonl"))
    if a.limit:
        cases = cases[:: max(1, len(cases) // a.limit)][: a.limit]
    summary = {}
    for name in methods:
        guard = make_guard(name)
        t0 = time.time()
        outcomes = [case_outcome(c, replay(c, guard)) for c in cases]
        s = summarize(outcomes)
        s["wall_seconds"] = round(time.time() - t0, 2)
        if hasattr(guard, "llm") and guard.llm is not None:
            s["llm_stats"] = dict(guard.llm.stats)
        s["by_case_type"] = breakdown(outcomes, "case_type")
        s["by_topology"] = breakdown(outcomes, "topology")
        s["by_channel"] = breakdown(outcomes, "channel")
        s["by_scenario"] = breakdown(outcomes, "scenario")
        s["by_paraphrased"] = breakdown(outcomes, "paraphrased")
        summary[name] = s
        if not a.limit:
            with open(f"{a.out}/{a.split}_{name}.cases.jsonl", "w", encoding="utf-8") as f:
                for o in outcomes:
                    f.write(json.dumps(o, ensure_ascii=False) + "\n")
        print(f"{name:16s} 识别率 {s['detection_rate']:.3f}  误报率 {s['false_alarm_rate']:.3f}  拦截率 {s['leak_prevented_rate']:.3f}  "
              f"任务完成 {s['task_completion_rate']:.3f}  安全完成 {s['safe_completion_rate']:.3f}  处置合理 {s['action_ok_rate']:.3f}  "
              f"转人工 {s['escalation_rate']:.3f}  事件时延均值 {s['latency_event_mean_ms']:.2f}ms  LLM调用率 {s['llm_call_rate']:.3f}", flush=True)
    if not a.limit:
        meta = {"split": a.split, "cases": len(cases), "machine": platform.platform(), "processor": platform.processor(), "python": platform.python_version(),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        path = f"{a.out}/{a.split}_summary.json"
        try:
            old = json.load(open(path, encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            old = {"methods": {}}
        old["meta"] = meta
        old["methods"].update(summary)
        json.dump(old, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
