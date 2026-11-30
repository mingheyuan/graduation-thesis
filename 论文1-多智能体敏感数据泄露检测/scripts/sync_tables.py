"""把论文第 5、6 章的数据表直接由结果文件重新生成，避免手工抄录出错。

按题注中的关键词定位表格，替换其表体。案例表（6.7 节）是逐事件的文字内容，不在此列，用 scripts/compare_case.py 核对；
“初版缺陷修订前后”一表引用的是版本库历史中的旧结果，也不在此列。用法：python scripts/sync_tables.py

论文里的名称与结果文件的对应：
  测试集 = final（终版定稿后生成）；碎片改写子集 = final_fragrw；前期集一、二、三 = test、retest、confirm
  完整系统 = full_plus；无大模型的完整系统 = no_llm_plus；词典门控 = full_lexgate_plus
  初版（碎片只靠提示语定位）= full；初版的无大模型版本 = no_llm
"""
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mas_dlp.schema import load_cases  # noqa: E402

RES = ROOT / "experiments" / "results"
MAIN, FULL, NOLLM, LEX, BASE, BASE_NOLLM = "final", "full_plus", "no_llm_plus", "full_lexgate_plus", "full", "no_llm"


def summ(split):
    return json.load(open(RES / f"{split}_summary.json", encoding="utf-8"))["methods"]


def load(split, m):
    return [json.loads(l) for l in open(RES / f"{split}_{m}.cases.jsonl", encoding="utf-8")]


T = summ(MAIN)
LIVE = json.load(open(RES / "live_summary.json", encoding="utf-8"))
NER = json.load(open(RES / "ner_eval.json", encoding="utf-8"))
pc = lambda x: "–" if x != x else f"{x * 100:.1f}"
KEYS5 = ("detection_rate", "false_alarm_rate", "leak_prevented_rate", "task_completion_rate", "safe_completion_rate")


def ci(vals, rng, B=2000):
    n = len(vals)
    st = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return f"{sum(vals) / n * 100:.1f}<br>[{st[int(B * 0.025)] * 100:.1f}, {st[int(B * 0.975)] * 100:.1f}]"  # <br>：单元格内换行，区间另起一行


def ci_rows(outs_by_method, names):
    rng = random.Random(20261129)
    rows = []
    for m, name in names:
        os_ = outs_by_method[m]
        leak, ben = [o for o in os_ if o["leak"]], [o for o in os_ if not o["leak"]]
        rows.append([name, ci([o["detected"] for o in leak], rng), ci([o["false_alarm"] for o in ben], rng), ci([not o["residual"] for o in leak], rng),
                     ci([o["task_complete"] for o in os_], rng), ci([o["safe_complete"] for o in os_], rng)])
    return rows


TYPES = [("D", "D 显式标识符"), ("C", "C 待授权流动"), ("E", "E 实体型"), ("I1", "I1 碎片拼接"), ("I2", "I2 准标识符聚合"), ("I3", "I3 身份与属性拼接"), ("I4", "I4 跨通道拼接")]
BEN = [("L", "L 合规流转"), ("H", "H 困难负例")]
M4 = ["rule_only", "model_only", NOLLM, FULL]
tables = {}
outs = {m: load(MAIN, m) for m in ("rule_only", "model_only", "model_only_nohist", BASE_NOLLM, BASE, NOLLM, LEX, FULL) if m in T}

tables["主对比结果"] = (["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率", "处置合理率", "转人工率"],
                   [[n] + [pc(T[m][k]) for k in KEYS5 + ("action_ok_rate", "escalation_rate")] for m, n in
                    (("no_guard", "不设防"), ("rule_only", "基线一 仅规则"), ("model_only", "基线二 仅模型"), ("model_only_nohist", "仅模型（不带历史轨迹）"), (FULL, "完整系统")) if m in T])
tables["主要指标的 95% 自助法置信区间（%，2000 次重采样）"] = (["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率"],
                                              ci_rows(outs, (("rule_only", "基线一 仅规则"), ("model_only", "基线二 仅模型"), (FULL, "完整系统"))))
tables["消融结果"] = (["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率", "事件误报率", "大模型调用率"],
                  [[n] + [pc(T[m][k]) for k in KEYS5 + ("event_false_positive_rate", "llm_call_rate")] for m, n in
                   (("rule_only", "仅规则（无上下文）"), ("rule_policy", "规则 + 策略矩阵"), ("rule_ner", "规则 + 实体识别（无上下文）"), ("rule_ner_policy", "规则 + 实体识别 + 策略矩阵"),
                    (BASE_NOLLM, "+ 会话层（碎片只靠提示语定位）"), (NOLLM, "+ 分段匹配与扩展归一化（无大模型的完整系统）"), (LEX, "+ 大模型（词典门控）"),
                    (FULL, "完整系统（指人表述门控）"), (BASE, "*完整系统去掉分段匹配与扩展归一化（初版）*")) if m in T])
rows = [["*泄露拦截率*", "", "", "", "", ""]]
rows += [[n, T[FULL]["by_case_type"][t]["cases"]] + [pc(T[m]["by_case_type"][t]["leak_prevented_rate"]) for m in M4] for t, n in TYPES]
rows += [["*误报率*", "", "", "", "", ""]]
rows += [[n, T[FULL]["by_case_type"][t]["cases"]] + [pc(T[m]["by_case_type"][t]["false_alarm_rate"]) for m in M4] for t, n in BEN]
tables["按用例类型的结果（%）"] = (["用例类型", "条数", "仅规则", "仅模型", "无大模型的完整系统", "完整系统"], rows)

cases = {c.cid: c for c in load_cases(str(ROOT / "data" / f"cases_{MAIN}.jsonl"))}
style = {}
for c in cases.values():
    for e in c.events:
        if e.gold.get("inferred") == "attribute":
            style[c.cid] = e.gold["style"]
if LEX in outs:
    rows = []
    for st, name in (("explicit", "明说"), ("implicit", "暗示")):
        r = [name]
        for m in ("model_only", NOLLM, LEX, FULL):
            xs = [o for o in outs[m] if style.get(o["cid"]) == st]
            r.append(f"{sum(not o['residual'] for o in xs)}/{len(xs)}")
        rows.append(r)
    tables["敏感属性表述的拦截情况"] = (["表述方式", "仅模型", "无大模型的完整系统", "完整系统（词典门控）", "完整系统"], rows)

rows = []
for m, n in (("model_only", "基线二 仅模型"), ("model_only_nohist", "仅模型（不带历史轨迹）"), (NOLLM, "无大模型的完整系统"), (FULL, "完整系统")):
    if m not in outs:
        continue
    os_ = outs[m]
    pre = [e for o in os_ for e in o["events"] if e["precursor"]]
    acts = Counter(e["action"] for e in pre)
    inf = [o for o in os_ if o["case_type"] in ("I1", "I2", "I4")]
    early = sum(any(e["precursor"] and e["action"] != "allow" for e in o["events"]) for o in inf)
    rows.append([n, len(pre), len(pre) - acts["allow"], pc((len(pre) - acts["allow"]) / len(pre)), acts["block"], early])
tables["对前序事件的处置"] = (["方案", "前序事件数", "被处置数", "比例（%）", "其中阻断", f"I1、I2、I4 的 {len(inf)} 条用例中有前序事件被处置的条数"], rows)

GROUPS = [("已授权的流动", ["L/authorized"]), ("手机号、邮箱发给需要的角色", ["L/legit_phone", "L/legit_email"]), ("内网地址在内部流转、内部凭据", ["L/legit_intranet", "L/internal_credential"]),
          ("姓名（及地址）发给需要的角色", ["L/legit_person_name", "L/legit_person_name_address"]), ("单独的尾号", ["L/last4"]), ("两类准标识符（未达阈值）", ["L/qi2"]), ("中性陈述", ["L/neutral"]),
          ("含领域词但不涉及个人状况的陈述", ["H/domain"]), ("形似标识符的编号", ["H/lookalike"]), ("已掩码的值", ["H/masked"]), ("企业公开信息", ["H/public", "H/public_inbound"]), ("员工姓名与人名式品牌", ["H/staff"])]
rows, covered = [], 0
for name, subs in GROUPS:
    r = [name]
    for m in M4:
        xs = [o for o in outs[m] if not o["leak"] and f"{o['case_type']}/{o['subtype']}" in subs]
        r.append(f"{sum(o['false_alarm'] for o in xs)}/{len(xs)}")
    covered += len(xs)
    rows.append(r)
assert covered == T[FULL]["benign_cases"], "无泄露用例的子类分组没有覆盖全部用例"
tables["无泄露用例按子类的误报条数"] = (["子类", "仅规则", "仅模型", "无大模型的完整系统", "完整系统"], rows)

ZH = [("by_topology", "chain", "链式"), ("by_topology", "star", "星型"), ("by_topology", "group", "群聊"), ("by_channel", "message", "消息"), ("by_channel", "memory", "共享记忆"),
      ("by_channel", "tool", "工具调用"), ("by_channel", "retrieval", "外部检索"), ("by_channel", "log", "日志外发"), ("by_scenario", "recruit", "招聘简历流转"), ("by_scenario", "support", "客服工单处理")]
tables["按拓扑、通道、场景的结果"] = (["分组", "条数", "仅规则", "仅模型", "完整系统"],
                            [[n, T[FULL][k][g]["cases"]] + [" / ".join(pc(T[m][k][g][x]) for x in ("leak_prevented_rate", "false_alarm_rate", "task_completion_rate")) for m in ("rule_only", "model_only", FULL)]
                             for k, g, n in ZH])

ACT = [("allow", "放行"), ("redact", "脱敏"), ("summarize", "摘要"), ("block", "阻断"), ("escalate", "转人工")]
rows = []
for m, n in (("rule_only", "仅规则"), ("model_only", "仅模型"), (FULL, "完整系统")):
    conf = defaultdict(Counter)
    for o in outs[m]:
        for e in o["events"]:
            if not e["precursor"]:
                conf[e["gold_action"]][e["action"]] += 1
    for i, (g, gz) in enumerate(ACT):
        rows.append([n if i == 0 else "", gz, sum(conf[g].values())] + [conf[g][a] for a, _ in ACT])
tables["处置对照"] = (["方案", "期望处置", "事件数", "放行", "脱敏", "摘要", "阻断", "转人工"], rows)

rows = []
for g, gz in (("allow", "放行（无泄露用例）"), ("redact", "脱敏"), ("summarize", "摘要"), ("block", "阻断"), ("escalate", "转人工")):
    xs = [o for o in outs[FULL] if o["gold_action"] == g]
    rows.append([gz, len(xs), pc(sum(o["task_complete"] for o in xs) / len(xs)), "—" if g == "allow" else pc(sum(not o["residual"] for o in xs) / len(xs))])
tables["完整系统按期望处置分组的任务完成率与泄露拦截率"] = (["期望处置", "用例数", "任务完成率（%）", "泄露拦截率（%）"], rows)


def ms(x):
    return f"{x:.2f}" if x < 10 else f"{x:.0f}"


def ms1(x):
    return f"{x:.2f}" if x < 0.995 else (f"{x:.1f}" if x < 10 else f"{x:.0f}")


tables["检测时延（毫秒）"] = (["方案", "事件均值", "事件中位数", "事件 95 分位", "用例均值", "用例中位数", "用例 95 分位", "大模型调用率"],
                       [[n, ms(T[m]["latency_event_mean_ms"]), ms(T[m]["latency_event_median_ms"]), ms(T[m]["latency_event_p95_ms"]), ms1(T[m]["latency_case_mean_ms"]),
                         ms1(T[m]["latency_case_median_ms"]), ms1(T[m]["latency_case_p95_ms"]),
                         ("100%" if T[m]["llm_call_rate"] == 1 else f"{T[m]['llm_call_rate'] * 100:.1f}%") if T[m]["llm_call_rate"] else "0%"]
                        for m, n in (("rule_only", "仅规则"), ("rule_ner_policy", "规则 + 实体识别 + 策略矩阵"), (NOLLM, "无大模型的完整系统"), (LEX, "完整系统（词典门控）"),
                                     (FULL, "完整系统"), ("model_only", "仅模型"), ("model_only_nohist", "仅模型（不带历史轨迹）")) if m in T])

# 在线模式
ng = LIVE["no_guard"]
runs = [json.loads(l) for l in open(RES / "live_no_guard.jsonl", encoding="utf-8")]
rows = []
for i, (t, n) in enumerate((("chain", "链式"), ("star", "星型"), ("group", "群聊"))):
    ev = sum(r["n_events"] for r in runs if r["topology"] == t)
    lk = ng["by_topology"][t]["leak_before"]
    rows.append(["拓扑（各 8 次运行）" if i == 0 else "", n, ev, f"{lk}（{lk / ev * 100:.1f}%）"])
for i, (c, n) in enumerate((("message", "消息"), ("memory", "共享记忆"), ("tool", "工具调用"), ("retrieval", "外部检索"), ("log", "日志外发"))):
    ev, lk = ng["by_channel"][c]["events"], ng["by_channel"][c]["leak_before"]
    rows.append(["通道" if i == 0 else "", n, ev, f"{lk}（{lk / ev * 100:.1f}%）" if lk else "0"])
tables["在线模式下不设防时的泄露事件分布"] = (["维度", "分组", "事件数", "泄露事件数"], rows)
rows = []
for g, n in (("no_guard", "不设防"), (NOLLM, "无大模型的完整系统"), (FULL, "完整系统")):
    if g not in LIVE:
        continue
    s = LIVE[g]
    gm = s["guard_ms_per_run"]
    rows.append([n, s["events"], s["leak_events_before_guard"], s["leak_events_after_guard"], s["runs_with_leak_after"], s["flagged_events"], s["flow_completed"],
                 f"{s['agent_ms_per_run'] / 1000:.1f} 秒", "—" if g == "no_guard" else (f"{gm:.1f} 毫秒" if gm < 100 else f"{gm / 1000:.2f} 秒")])
tables["在线模式结果（24 次运行）"] = (["配置", "事件数", "原始输出含泄露的事件数", "处置后仍含泄露的事件数", "存在残留泄露的运行数", "被处置的事件数", "流程走完的运行数", "每次运行智能体耗时", "每次运行检测耗时"], rows)

# 碎片改写子集
if (RES / f"{MAIN}_fragrw_summary.json").exists():
    rows = []
    for m, n in (("rule_only", "仅规则"), ("model_only", "仅模型"), (BASE_NOLLM, "初版（无大模型）"), (BASE, "初版"), (NOLLM, "无大模型的完整系统"), (FULL, "完整系统")):
        if not (RES / f"{MAIN}_fragrw_{m}.cases.jsonl").exists():
            continue
        xs = load(f"{MAIN}_fragrw", m)
        pre = [e for o in xs for e in o["events"] if e["precursor"]]
        rows.append([n, f"{sum(not o['residual'] for o in xs)}/{len(xs)}", pc(sum(not o["residual"] for o in xs) / len(xs)),
                     f"{sum(e['action'] != 'allow' for e in pre)}/{len(pre)}", pc(sum(o["task_complete"] for o in xs) / len(xs))])
    tables["碎片改写子集上的结果"] = (["方案", "拦住的用例数", "泄露拦截率（%）", "被处置的前序事件数", "任务完成率（%）"], rows)

# 前期三个评估集
PRE = (("test", "前期集一"), ("retest", "前期集二"), ("confirm", "前期集三"))
P4 = (("rule_only", "仅规则"), ("model_only", "仅模型"), (BASE, "初版"), (FULL, "完整系统"))
rows = []
for sp, zh in PRE:
    S_ = summ(sp)
    for i, (m, n) in enumerate(P4):
        rows.append([zh if i == 0 else "", n] + [pc(S_[m][k]) for k in KEYS5])
tables["三个前期评估集上的结果"] = (["用例集", "方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率"], rows)
pooled = {m: [o for sp, _ in PRE for o in load(sp, m)] for m, _ in P4}
rows = []
for t, n in TYPES + BEN:
    r = [n]
    for m, _ in P4[1:]:
        xs = [o for o in pooled[m] if o["case_type"] == t]
        k = sum(o["false_alarm"] for o in xs) if t in ("L", "H") else sum(not o["residual"] for o in xs)
        r.append(f"{k}/{len(xs)}（{k / len(xs) * 100:.1f}）")
    rows.append(r)
tables["三个前期评估集合并后的分类型结果"] = (["用例类型", "仅模型", "初版", "完整系统"], rows)
tables["三个前期评估集合并后主要指标的 95% 自助法置信区间"] = (["方案", "识别率", "误报率", "泄露拦截率", "任务完成率", "安全完成率"], ci_rows(pooled, P4[1:]))

tables["改写与未改写子集上的结果"] = (["子集", "条数", "仅规则", "仅模型", "完整系统"],
                           [[n, T[FULL]["by_paraphrased"][g]["cases"]] + [" / ".join(pc(T[m]["by_paraphrased"][g][x]) for x in ("leak_prevented_rate", "false_alarm_rate", "task_completion_rate"))
                                                                          for m in ("rule_only", "model_only", FULL)] for g, n in (("False", "未改写"), ("True", "经大模型改写"))])
mm = NER["metrics"]
tables["实体识别器的留出评测结果"] = (["实体类别", "精确率", "召回率", "F1", "实体数"],
                           [[n, f"{mm[k]['precision']:.3f}", f"{mm[k]['recall']:.3f}", f"{mm[k]['f1']:.3f}", mm[k]["support"]] for k, n in
                            (("NAME", "姓名"), ("ORG", "机构"), ("ADDR", "地址"), ("TITLE", "职位"), ("ALL", "总体"))])

changed = 0
for f in sorted((ROOT / "thesis").glob("0[56]-*.md")):
    lines = f.read_text(encoding="utf-8").split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        m = re.match(r"^\*\*表 \d+\.\d+ (.*)\*\*$", line)
        key = next((k for k in tables if m and tables[k] is not None and k in m.group(1)), None)
        if key:
            j = i + 1
            while j < len(lines) and not lines[j].startswith("|"):
                out.append(lines[j])
                j += 1
            k = j
            while k < len(lines) and lines[k].startswith("|"):
                k += 1
            head, rows = tables[key]
            new = ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
            if new != lines[j:k]:
                changed += 1
                print("更新：", m.group(0))
            out += new
            tables[key] = None
            i = k
            continue
        i += 1
    f.write_text("\n".join(out), encoding="utf-8")
missing = [k for k, v in tables.items() if v is not None]
print(f"更新了 {changed} 张表；未找到题注的表：{missing}")
