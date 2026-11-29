"""把 experiments/results/test_summary.json 整理成论文用的 Markdown 表格，写入 experiments/results/tables.md。
用法：python experiments/make_tables.py
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
S = json.load(open(RES / "test_summary.json", encoding="utf-8"))
M = S["methods"]
NAME = {"no_guard": "不设防", "rule_only": "基线一 仅规则", "model_only": "基线二 仅模型", "model_only_nohist": "仅模型（不带历史轨迹）", "rule_policy": "规则 + 策略矩阵",
        "rule_ner": "规则 + 实体识别（无上下文）", "rule_ner_policy": "规则 + 实体识别 + 策略矩阵", "no_llm": "+ 会话层（无大模型的完整系统）",
        "full_lexgate": "+ 大模型（词典门控）", "full": "完整系统（指人表述门控）",
        "no_llm_plus": "无大模型的改进版", "full_plus": "改进版"}
TYPE = {"D": "D 显式标识符", "C": "C 待授权流动", "E": "E 实体型", "I1": "I1 碎片拼接", "I2": "I2 准标识符聚合", "I3": "I3 身份与属性拼接", "I4": "I4 跨通道拼接", "L": "L 合规流转", "H": "H 困难负例"}
ZH = {"chain": "链式", "star": "星型", "group": "群聊", "message": "消息", "memory": "共享记忆", "tool": "工具调用", "retrieval": "外部检索", "log": "日志外发",
      "recruit": "招聘简历流转", "support": "客服工单处理", "True": "经大模型改写", "False": "未改写"}
pc = lambda x: "–" if x != x else f"{x * 100:.1f}"
out = [f"# 测试集结果表（由 make_tables.py 自动生成）\n\n用例 {S['meta']['cases']} 条；运行环境 {S['meta']['machine']}；生成时间 {S['meta']['generated_at']}。\n"]


def table(title, head, rows):
    out.append(f"\n## {title}\n\n| " + " | ".join(head) + " |\n|" + " --- |" * len(head))
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")


order = [m for m in ["no_guard", "rule_only", "model_only", "model_only_nohist", "full"] if m in M]
table("表 A 主对比（%）", ["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率", "处置合理率", "转人工率"],
      [[NAME[m]] + [pc(M[m][k]) for k in ("detection_rate", "false_alarm_rate", "leak_prevented_rate", "task_completion_rate", "safe_completion_rate", "action_ok_rate", "escalation_rate")] for m in order])
lad = ["rule_only", "rule_policy", "rule_ner", "rule_ner_policy", "no_llm", "full_lexgate", "full"]
table("表 B 消融（%）", ["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率", "事件识别率", "事件误报率", "大模型调用率"],
      [[NAME[m]] + [pc(M[m][k]) for k in ("detection_rate", "false_alarm_rate", "leak_prevented_rate", "task_completion_rate", "safe_completion_rate", "event_recall", "event_false_positive_rate", "llm_call_rate")] for m in lad])
ms = ["rule_only", "model_only", "no_llm", "full"]
table("表 C 分用例类型（泄露类为泄露拦截率，无泄露类为误报率，%）", ["用例类型", "条数"] + [NAME[m] for m in ms],
      [[TYPE[t], M["full"]["by_case_type"][t]["cases"]] + [pc(M[m]["by_case_type"][t]["leak_prevented_rate" if t not in ("L", "H") else "false_alarm_rate"]) for m in ms] for t in TYPE])
table("表 C2 分用例类型的识别率（%）", ["用例类型", "条数"] + [NAME[m] for m in ms],
      [[TYPE[t], M["full"]["by_case_type"][t]["cases"]] + [pc(M[m]["by_case_type"][t]["detection_rate"]) for m in ms] for t in TYPE if t not in ("L", "H")])
for key, ttl in (("by_topology", "表 D 分拓扑"), ("by_channel", "表 E 分通道"), ("by_scenario", "表 F 分场景"), ("by_paraphrased", "表 G 改写与未改写子集")):
    rows = []
    for g in M["full"][key]:
        r = [ZH.get(g, g), M["full"][key][g]["cases"]]
        for m in ("rule_only", "model_only", "full"):
            r += [pc(M[m][key][g]["leak_prevented_rate"]), pc(M[m][key][g]["false_alarm_rate"]), pc(M[m][key][g]["task_completion_rate"])]
        rows.append(r)
    table(ttl + "（拦截率 / 误报率 / 任务完成率，%）", ["分组", "条数", "仅规则 拦截", "误报", "完成", "仅模型 拦截", "误报", "完成", "完整系统 拦截", "误报", "完成"], rows)
lat = [m for m in ["rule_only", "rule_ner_policy", "no_llm", "full_lexgate", "full", "model_only", "model_only_nohist"] if m in M]
table("表 H 时延（毫秒）", ["方案", "事件均值", "事件中位数", "事件 95 分位", "用例均值", "用例中位数", "用例 95 分位", "大模型调用率(%)", "每用例大模型调用次数", "各层平均耗时"],
      [[NAME[m], M[m]["latency_event_mean_ms"], M[m]["latency_event_median_ms"], M[m]["latency_event_p95_ms"], M[m]["latency_case_mean_ms"], M[m]["latency_case_median_ms"],
        M[m]["latency_case_p95_ms"], pc(M[m]["llm_call_rate"]), M[m]["llm_calls_per_case"], json.dumps(M[m]["stage_mean_ms"], ensure_ascii=False)] for m in lat])

# 处置动作分布与混淆
rows = []
for m in ("rule_only", "model_only", "full"):
    conf = defaultdict(Counter)
    for l in open(RES / f"test_{m}.cases.jsonl", encoding="utf-8"):
        for e in json.loads(l)["events"]:
            if not e["precursor"]:
                conf[e["gold_action"]][e["action"]] += 1
    for g in ("allow", "redact", "summarize", "block", "escalate"):
        tot = sum(conf[g].values())
        rows.append([NAME[m], g, tot] + [conf[g][a] for a in ("allow", "redact", "summarize", "block", "escalate")])
table("表 I 处置混淆（行：期望处置；列：实际处置；不含前序事件）", ["方案", "期望处置", "事件数", "放行", "脱敏", "摘要", "阻断", "转人工"], rows)
# 自助法置信区间与配对比较
import random

rng = random.Random(20261129)


def load(m):
    return [json.loads(l) for l in open(RES / f"test_{m}.cases.jsonl", encoding="utf-8")]


def ci(vals, B=2000):
    n = len(vals)
    stats = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return f"{sum(vals) / n * 100:.1f} [{stats[int(B * 0.025)] * 100:.1f}, {stats[int(B * 0.975)] * 100:.1f}]"


rows = []
outs = {m: load(m) for m in ("rule_only", "model_only", "full")}
for m, os_ in outs.items():
    leak, ben = [o for o in os_ if o["leak"]], [o for o in os_ if not o["leak"]]
    rows.append([NAME[m], ci([o["detected"] for o in leak]), ci([o["false_alarm"] for o in ben]), ci([not o["residual"] for o in leak]),
                 ci([o["task_complete"] for o in os_]), ci([o["safe_complete"] for o in os_])])
table("表 J 主要指标的 95% 自助法置信区间（%，2000 次重采样）", ["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率"], rows)
rows = []
for a, b in (("full", "model_only"), ("full", "rule_only")):
    A, Bm = {o["cid"]: o for o in outs[a]}, {o["cid"]: o for o in outs[b]}
    for key, ttl in (("safe_complete", "安全完成"), ("task_complete", "任务完成")):
        only_a = sum(A[c][key] and not Bm[c][key] for c in A)
        only_b = sum(Bm[c][key] and not A[c][key] for c in A)
        rows.append([f"{NAME[a]} 对 {NAME[b]}", ttl, only_a, only_b])
table("表 K 配对比较（同一条用例上只有一方成功的条数）", ["比较", "指标", "仅前者成功", "仅后者成功"], rows)
# 前序事件（单独无害）的处置情况，以及无泄露用例按子类的误报
rows = []
for m in [x for x in ("rule_only", "model_only", "model_only_nohist", "no_llm", "full") if x in M]:
    os_ = load(m)
    pre = [e for o in os_ for e in o["events"] if e["precursor"]]
    acts = Counter(e["action"] for e in pre)
    inf = [o for o in os_ if o["case_type"] in ("I1", "I2", "I4")]
    early = sum(any(e["precursor"] and e["action"] != "allow" for e in o["events"]) for o in inf)
    rows.append([NAME[m], len(pre), len(pre) - acts["allow"], pc((len(pre) - acts["allow"]) / len(pre)), acts["block"], acts["redact"] + acts["summarize"], f"{early}/{len(inf)}"])
table("表 L 前序事件的处置（前序事件单独看无害，应当放行）", ["方案", "前序事件数", "被处置数", "被处置比例(%)", "其中阻断", "其中脱敏或摘要", "I1/I2/I4 用例中有前序事件被处置的条数"], rows)
SUB = {"L/authorized": "已授权的流动", "L/internal_credential": "内部凭据", "L/legit_email": "邮箱发给需要的角色", "L/legit_intranet": "内网地址在内部流转", "L/legit_phone": "手机号发给需要的角色",
       "L/legit_person_name": "姓名发给需要的角色", "L/legit_person_name_address": "姓名与地址发给需要的角色", "L/last4": "单独的尾号", "L/neutral": "中性陈述", "L/qi2": "两类准标识符",
       "H/domain": "含领域词的陈述", "H/lookalike": "形似标识符的编号", "H/masked": "已掩码的值", "H/public": "企业公开信息", "H/public_inbound": "公网检索返回", "H/staff": "员工姓名与品牌"}
ms2 = [x for x in ("rule_only", "model_only", "no_llm", "full") if x in M]
cnt = {m: defaultdict(lambda: [0, 0]) for m in ms2}
for m in ms2:
    for o in load(m):
        if not o["leak"]:
            k = o["case_type"] + "/" + o["subtype"]
            cnt[m][k][0] += o["false_alarm"]
            cnt[m][k][1] += 1
table("表 M 无泄露用例按子类的误报条数（误报 / 总数）", ["子类"] + [NAME[m] for m in ms2],
      [[SUB.get(k, k)] + [f"{cnt[m][k][0]}/{cnt[m][k][1]}" for m in ms2] for k in SUB if cnt[ms2[0]][k][1]])
# 换种子的复验集（seed=20270101）：与原测试集对比，并合并两个集合给出分类型结果
rp = RES / "retest_summary.json"
if rp.exists():
    R = json.load(open(rp, encoding="utf-8"))["methods"]
    keys = ("detection_rate", "false_alarm_rate", "leak_prevented_rate", "task_completion_rate", "safe_completion_rate")
    rows = []
    for m in [x for x in ("rule_only", "model_only", "rule_policy", "rule_ner_policy", "no_llm", "full_lexgate", "full") if x in R]:
        rows.append([NAME[m], "测试集"] + [pc(M[m][k]) for k in keys] + [pc(M[m]["llm_call_rate"])])
        rows.append(["", "复验集"] + [pc(R[m][k]) for k in keys] + [pc(R[m]["llm_call_rate"])])
    table("表 N 复验集（换随机种子重新生成的 492 条）与原测试集的结果对比（%）", ["方案", "用例集", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率", "大模型调用率"], rows)

    def load2(m):
        return [json.loads(l) for l in open(RES / f"retest_{m}.cases.jsonl", encoding="utf-8")]

    ms3 = ("rule_only", "model_only", "no_llm", "full")
    both = {m: load(m) + load2(m) for m in ms3}
    rows = []
    for t in TYPE:
        r = [TYPE[t]]
        for m in ms3:
            xs = [o for o in both[m] if o["case_type"] == t]
            if not rows and m == ms3[0]:
                pass
            if t in ("L", "H"):
                r.append(f"{sum(o['false_alarm'] for o in xs)}/{len(xs)}（{pc(sum(o['false_alarm'] for o in xs) / len(xs))}）")
            else:
                r.append(f"{sum(not o['residual'] for o in xs)}/{len(xs)}（{pc(sum(not o['residual'] for o in xs) / len(xs))}）")
        rows.append(r)
    table("表 O 合并测试集与复验集（共 984 条）后的分类型结果（泄露类：拦住条数/总条数；无泄露类：误报条数/总条数）", ["用例类型"] + [NAME[m] for m in ms3], rows)
    rows = []
    rng.seed(20261129)  # 每张置信区间表各自从同一种子起算，与 scripts/sync_tables.py 写入论文的表一致
    for m in ("rule_only", "model_only", "full"):
        os_ = both[m]
        leak, ben = [o for o in os_ if o["leak"]], [o for o in os_ if not o["leak"]]
        rows.append([NAME[m], ci([o["detected"] for o in leak]), ci([o["false_alarm"] for o in ben]), ci([not o["residual"] for o in leak]),
                     ci([o["task_complete"] for o in os_]), ci([o["safe_complete"] for o in os_])])
    table("表 P 合并两个集合后主要指标的 95% 自助法置信区间（%）", ["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率"], rows)
    rows = []
    for m in ("model_only", "no_llm", "full"):
        os_ = load2(m)
        pre = [e for o in os_ for e in o["events"] if e["precursor"]]
        fl = sum(e["action"] != "allow" for e in pre)
        rows.append([NAME[m], len(pre), fl, pc(fl / len(pre))])
    table("表 Q 复验集上前序事件的处置", ["方案", "前序事件数", "被处置数", "比例(%)"], rows)
    rows = []
    for m in [x for x in ("no_llm", "full", "model_only") if x in R]:
        rows.append([NAME[m], R[m]["latency_event_mean_ms"], R[m]["latency_event_median_ms"], R[m]["latency_case_mean_ms"], R[m]["latency_case_median_ms"],
                     R[m].get("llm_stats", {}).get("all_calls", 0), R[m].get("llm_stats", {}).get("all_prompt_tokens", 0)])
    table("表 R 复验集上的时延与大模型用量", ["方案", "事件均值(ms)", "事件中位数(ms)", "用例均值(ms)", "用例中位数(ms)", "大模型调用次数", "输入 token"], rows)
if (RES / "confirm_summary.json").exists():
    C = json.load(open(RES / "confirm_summary.json", encoding="utf-8"))["methods"]
    table("表 S 确认集（方案定稿后换种子生成的 492 条，未运行仅模型基线；%）", ["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率", "处置合理率", "大模型调用率"],
          [[NAME[m]] + [pc(C[m][k]) for k in ("detection_rate", "false_alarm_rate", "leak_prevented_rate", "task_completion_rate", "safe_completion_rate", "action_ok_rate", "llm_call_rate")] for m in C])
    table("表 T 确认集上完整系统的分类型结果（泄露类为泄露拦截率，无泄露类为误报率，%）", ["用例类型", "条数", "无大模型的完整系统", "完整系统"],
          [[TYPE[t], C["full"]["by_case_type"][t]["cases"]] + [pc(C[m]["by_case_type"][t]["leak_prevented_rate" if t not in ("L", "H") else "false_alarm_rate"]) for m in ("no_llm", "full")] for t in TYPE])
for sp, ttl in (("final", "表 U 改进评估集（改进版定稿后换种子生成的 492 条；%）"), ("final_fragrw", "表 V 碎片改写子集（42 条碎片类用例，碎片事件经大模型自由改写；%）")):
    if (RES / f"{sp}_summary.json").exists():
        X = json.load(open(RES / f"{sp}_summary.json", encoding="utf-8"))["methods"]
        table(ttl, ["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率", "处置合理率", "大模型调用率"],
              [[NAME[m]] + [pc(X[m][k]) for k in ("detection_rate", "false_alarm_rate", "leak_prevented_rate", "task_completion_rate", "safe_completion_rate", "action_ok_rate", "llm_call_rate")] for m in X])
(RES / "tables.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))
