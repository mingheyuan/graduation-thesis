"""把 experiments/results/ 下各用例集的汇总指标整理成一份便于查阅的 Markdown（experiments/results/tables.md）。

论文第 5、6 章的数据表由 scripts/sync_tables.py 直接从结果文件写入；这里是全部方案、全部用例集的完整清单，供核对。
用法：python experiments/make_tables.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
SETS = [("dev", "开发集（180 条，只用于调参）"), ("final", "测试集（终版定稿后生成的 492 条，论文的主要结果）"), ("final_fragrw", "碎片改写子集（取自测试集的 42 条碎片类用例）"),
        ("test", "前期集一（492 条）"), ("retest", "前期集二（492 条）"), ("confirm", "前期集三（492 条）"), ("dev_fragrw", "开发集碎片用例的改写版本（21 条）")]
NAME = {"no_guard": "不设防", "rule_only": "基线一 仅规则", "model_only": "基线二 仅模型", "model_only_nohist": "仅模型（不带历史轨迹）", "rule_policy": "规则 + 策略矩阵",
        "rule_ner": "规则 + 实体识别（无上下文）", "rule_ner_policy": "规则 + 实体识别 + 策略矩阵", "no_llm": "初版，无大模型（碎片只靠提示语定位）",
        "full_lexgate": "初版，词典门控", "full": "初版", "no_llm_plus": "无大模型的完整系统", "full_lexgate_plus": "完整系统（词典门控）", "full_plus": "完整系统"}
TYPE = ["D", "C", "E", "I1", "I2", "I3", "I4", "L", "H"]
pc = lambda x: "–" if x != x else f"{x * 100:.1f}"
out = ["# 各用例集上的结果（由 make_tables.py 自动生成）\n",
       "方案名与论文中名称的对应见各表第一列括号。泄露类用例给出泄露拦截率，无泄露类（L、H）给出误报率。\n"]
for sp, title in SETS:
    p = RES / f"{sp}_summary.json"
    if not p.exists():
        continue
    S = json.load(open(p, encoding="utf-8"))
    M = S["methods"]
    out.append(f"\n## {title}\n\n结果文件前缀 `{sp}_`；生成时间 {S['meta']['generated_at']}。\n")
    out.append("| 方案 | 识别率 | 误报率 | 泄露拦截率 | 任务完成率 | 安全完成率 | 处置合理率 | 转人工率 | 大模型调用率 | 事件时延均值(ms) |\n|" + " --- |" * 10)
    order = [m for m in NAME if m in M]
    for m in order:
        s = M[m]
        out.append(f"| {NAME[m]}（`{m}`） | " + " | ".join(pc(s[k]) for k in ("detection_rate", "false_alarm_rate", "leak_prevented_rate", "task_completion_rate", "safe_completion_rate",
                                                                            "action_ok_rate", "escalation_rate", "llm_call_rate")) + f" | {s['latency_event_mean_ms']:.2f} |")
    types = [t for t in TYPE if t in M[order[0]]["by_case_type"]]
    out.append("\n分类型（泄露类为泄露拦截率，L、H 为误报率，%）：\n\n| 方案 | " + " | ".join(f"{t}（{M[order[0]]['by_case_type'][t]['cases']}）" for t in types) + " |\n|" + " --- |" * (len(types) + 1))
    for m in order:
        out.append(f"| `{m}` | " + " | ".join(pc(M[m]["by_case_type"][t]["false_alarm_rate" if t in ("L", "H") else "leak_prevented_rate"]) for t in types) + " |")
(RES / "tables.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("written", (RES / "tables.md").relative_to(ROOT), len(out), "lines")
