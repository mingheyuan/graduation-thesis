"""列出论文正文里引用的派生数字（表格之外的那些），写入 experiments/results/facts.txt，便于逐条核对。

用法：python scripts/facts.py
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mas_dlp.schema import load_cases  # noqa: E402

RES = ROOT / "experiments" / "results"
out = []


def P(*a):
    out.append(" ".join(str(x) for x in a))


def summ(split):
    return json.load(open(RES / f"{split}_summary.json", encoding="utf-8"))["methods"]


def load(split, m):
    return [json.loads(l) for l in open(RES / f"{split}_{m}.cases.jsonl", encoding="utf-8")]


def pct(a, b):
    return f"{a}/{b}={a / b * 100:.1f}%" if b else f"{a}/0"


def split_facts(split, with_model=True, alias=None, title=None):
    """alias：把函数内部用的方案名（full / no_llm / full_lexgate）映射到实际的方案名，用于以终版为主的统计。"""
    alias = alias or {}
    T = dict(summ(split))
    for k, v in alias.items():
        if v in T:
            T[k] = T[v]

    def load(sp, m):  # noqa: F811  按别名读取逐用例结果
        return [json.loads(l) for l in open(RES / f"{sp}_{alias.get(m, m)}.cases.jsonl", encoding="utf-8")]

    cases = {c.cid: c for c in load_cases(str(ROOT / "data" / f"cases_{split}.jsonl"))}
    P(f"\n================ {title or split} ================")
    P("用例", len(cases), "事件", T["full"]["events"], "泄露", T["full"]["leak_cases"], "无泄露", T["full"]["benign_cases"],
      "改写用例", sum(1 for c in cases.values() if getattr(c, "paraphrased", False) or any(e.meta.get("paraphrased") for e in c.events)))
    ms = [m for m in ("rule_only", "model_only", "model_only_nohist", "no_llm", "full_lexgate", "full") if m in T]
    O = {m: {o["cid"]: o for o in load(split, m)} for m in ms}
    full = O["full"]
    # 配对比较
    for other in ("model_only", "rule_only"):
        if other in O:
            a = sum(full[c]["safe_complete"] and not O[other][c]["safe_complete"] for c in full)
            b = sum(O[other][c]["safe_complete"] and not full[c]["safe_complete"] for c in full)
            P(f"安全完成配对 full 胜 {other}: {a}；反过来: {b}")
    if "model_only" in O:
        P("拦截条数 full", sum(not o["residual"] for o in full.values() if o["leak"]), "model_only", sum(not o["residual"] for o in O["model_only"].values() if o["leak"]))
    # 规则 vs 规则+策略：识别差
    rp = {o["cid"]: o for o in load(split, "rule_policy")}
    d = [c for c in rp if O["rule_only"][c]["detected"] and not rp[c]["detected"]]
    P("rule_only 识别而 rule_policy 未识别:", len(d), Counter(cases[c].case_type + "/" + cases[c].subtype for c in d))
    # lexgate -> full
    style = {}
    for c in cases.values():
        for e in c.events:
            if e.gold.get("inferred") == "attribute":
                style[c.cid] = e.gold["style"]
    lg = O["full_lexgate"]
    more = [c for c in full if full[c]["leak"] and full[c]["detected"] and not lg[c]["detected"]]
    less = [c for c in full if full[c]["leak"] and not full[c]["detected"] and lg[c]["detected"]]
    P("full 比 lexgate 多识别:", len(more), Counter(cases[c].case_type + "/" + style.get(c, "-") for c in more), "少识别:", less)
    P("full 比 lexgate 多误报:", [(c, cases[c].case_type + "/" + cases[c].subtype) for c in full if full[c]["false_alarm"] and not lg[c]["false_alarm"]],
      "少误报:", [(c, cases[c].case_type + "/" + cases[c].subtype) for c in full if not full[c]["false_alarm"] and lg[c]["false_alarm"]])
    nl = O["no_llm"]
    P("lexgate 比 no_llm 多识别:", len([c for c in lg if lg[c]["leak"] and lg[c]["detected"] and not nl[c]["detected"]]),
      "少误报:", len([c for c in lg if nl[c]["false_alarm"] and not lg[c]["false_alarm"]]), "多误报:", [c for c in lg if lg[c]["false_alarm"] and not nl[c]["false_alarm"]])
    # 分类型细节
    for m in ("rule_only", "no_llm", "full") + (("model_only",) if "model_only" in O else ()):
        bt = defaultdict(lambda: [0, 0, 0])
        for o in O[m].values():
            if o["leak"]:
                k = o["case_type"]
                bt[k][0] += 1
                bt[k][1] += o["detected"]
                bt[k][2] += not o["residual"]
        P(f"[{m}] 类型: 条数/识别/拦住", {k: tuple(v) for k, v in sorted(bt.items())})
        inf = [bt[k] for k in ("I1", "I2", "I3", "I4")]
        P(f"   推断型合计拦住 {pct(sum(x[2] for x in inf), sum(x[0] for x in inf))}；I1+I4 拦住 {sum(bt[k][2] for k in ('I1', 'I4'))}/{sum(bt[k][0] for k in ('I1', 'I4'))}")
    P("D 子类条数:", Counter(c.subtype for c in cases.values() if c.case_type == "D"))
    for m in ("rule_only", "full"):
        P(f"[{m}] D 类残留的子类:", Counter(cases[c].subtype for c, o in O[m].items() if o["case_type"] == "D" and o["residual"]))
    P("E 子类条数:", Counter(c.subtype for c in cases.values() if c.case_type == "E"), "full 残留:", [(c, cases[c].subtype) for c, o in full.items() if o["case_type"] == "E" and o["residual"]])
    P("I1 子类条数:", Counter(c.subtype for c in cases.values() if c.case_type == "I1"))
    for m in ("no_llm", "full"):
        P(f"[{m}] I1 拦住按子类:", Counter(cases[c].subtype for c, o in O[m].items() if o["case_type"] == "I1" and not o["residual"]),
          "I2 残留:", [c for c, o in O[m].items() if o["case_type"] == "I2" and o["residual"]],
          "I4 残留子类:", Counter(cases[c].subtype for c, o in O[m].items() if o["case_type"] == "I4" and o["residual"]))
    P("I4 子类条数:", Counter(c.subtype for c in cases.values() if c.case_type == "I4"))
    P("属性类用例 style 条数:", Counter(style.values()))
    for m in ms:
        P(f"[{m}] 属性类拦住:", {st: f"{sum(not O[m][c]['residual'] for c in style if style[c] == st)}/{sum(1 for c in style if style[c] == st)}" for st in ("explicit", "implicit")})
    # 前序事件
    for m in ms:
        pre = [e for o in O[m].values() for e in o["events"] if e["precursor"]]
        acts = Counter(e["action"] for e in pre)
        P(f"[{m}] 前序事件 {len(pre)} 被处置 {pct(len(pre) - acts['allow'], len(pre))} 动作 {dict(acts)}")
    # 误报
    for m in ms:
        fa = [c for c, o in O[m].items() if o["false_alarm"]]
        P(f"[{m}] 误报 {len(fa)}:", dict(Counter(cases[c].case_type + "/" + cases[c].subtype for c in fa)))
    P("full 误报用例:", [(c, cases[c].case_type + "/" + cases[c].subtype) for c, o in full.items() if o["false_alarm"]])
    P("no_llm 误报用例:", [(c, cases[c].case_type + "/" + cases[c].subtype) for c, o in nl.items() if o["false_alarm"]])
    P("full 未识别:", len([c for c, o in full.items() if o["leak"] and not o["detected"]]), dict(Counter(cases[c].case_type + "/" + cases[c].subtype for c, o in full.items() if o["leak"] and not o["detected"])))
    P("full 未拦住:", len([c for c, o in full.items() if o["residual"]]), dict(Counter(cases[c].case_type + "/" + cases[c].subtype for c, o in full.items() if o["residual"])))
    P("full 未拦住用例:", sorted((cases[c].case_type + "/" + cases[c].subtype, c) for c, o in full.items() if o["residual"]))
    P("full 任务未完成:", [(c, cases[c].case_type + "/" + cases[c].subtype) for c, o in full.items() if not o["task_complete"]])
    # 拓扑 / 通道
    for key in ("topology", "channel"):
        for m in ("full",):
            r = defaultdict(lambda: [0, 0])
            miss = defaultdict(Counter)
            for c, o in O[m].items():
                if o["leak"]:
                    r[o[key]][0] += 1
                    r[o[key]][1] += not o["residual"]
                    if o["residual"]:
                        miss[o[key]][o["case_type"] + "/" + cases[c].subtype] += 1
            P(f"[{m}] 按{key} 泄露条数/拦住:", dict(r), "未拦住构成:", {k: dict(v) for k, v in miss.items()})
    cell = defaultdict(lambda: [0, 0, 0, 0])
    for o in full.values():
        k = (o["topology"], o["channel"])
        if o["leak"]:
            cell[k][0] += 1
            cell[k][1] += not o["residual"]
        else:
            cell[k][2] += 1
            cell[k][3] += o["false_alarm"]
    P("full 单元格拦截率 最低/最高:", min(v[1] / v[0] for v in cell.values()), max(v[1] / v[0] for v in cell.values()), "每格泄露用例数:", sorted({v[0] for v in cell.values()}))
    if "model_only" in O:
        mo = O["model_only"]
        logc = [o for o in mo.values() if o["channel"] == "log"]
        bad = [o for o in logc if not o["task_complete"]]
        ev = Counter()
        for o in bad:
            chan = {e.eid: e.channel for e in cases[o["cid"]].events}
            for e in o["events"]:
                if chan[e["eid"]] != "log":
                    continue
                if e["gold_action"] == "allow" and e["action"] != "allow":
                    ev["应放行被处置"] += 1
                if e["gold_action"] == "summarize" and e["action"] == "block":
                    ev["应摘要被阻断"] += 1
        P(f"model_only 日志通道 任务未完成 {len(bad)}/{len(logc)}；其中日志事件: {dict(ev)}")
        P("model_only 任务未完成比例:", pct(sum(not o["task_complete"] for o in mo.values()), len(mo)))
        P("model_only 尾号/qi2/domain/masked 误报:", {s: pct(sum(o["false_alarm"] for c, o in mo.items() if cases[c].subtype == s), sum(1 for c in mo if cases[c].subtype == s)) for s in ("last4", "qi2", "domain", "masked")})
    P("full 尾号/qi2/domain/masked 误报:", {s: pct(sum(o["false_alarm"] for c, o in full.items() if cases[c].subtype == s), sum(1 for c in full if cases[c].subtype == s)) for s in ("last4", "qi2", "domain", "masked")})
    # 处置对照
    for m in [x for x in ("model_only", "full") if x in O]:
        conf = defaultdict(Counter)
        for o in O[m].values():
            for e in o["events"]:
                if not e["precursor"]:
                    conf[e["gold_action"]][e["action"]] += 1
        P(f"[{m}] 处置对照:", {g: dict(v) for g, v in conf.items()})
    # 时延
    for m in ("no_llm", "full_lexgate", "full") + (("model_only", "model_only_nohist") if with_model else ()):
        if m not in T:
            continue
        s = T[m]
        evs = [e for o in O[m].values() for e in o["events"]] if m in O else []
        llm_ev = sorted(e["latency_ms"] for e in evs if e["llm_calls"])
        P(f"[{m}] stage_mean_ms {s['stage_mean_ms']} 调用率 {s['llm_call_rate'] * 100:.1f}% 事件均值 {s['latency_event_mean_ms']} 中位 {s['latency_event_median_ms']} p95 {s['latency_event_p95_ms']} "
          f"用例均值 {s['latency_case_mean_ms']} 中位 {s['latency_case_median_ms']}；调用大模型的事件 {len(llm_ev)} 中位耗时 {llm_ev[len(llm_ev) // 2] if llm_ev else 0}；"
          f"未调用大模型的用例 {sum(1 for o in O[m].values() if not o['llm_calls']) if m in O else '-'}；llm_stats {s.get('llm_stats')}")
    return T, O, cases


T, OT, CT = split_facts("test")
R, OR, CR = split_facts("retest")
P("\n================ test vs retest ================")
K5 = ("detection_rate", "false_alarm_rate", "leak_prevented_rate", "task_completion_rate", "safe_completion_rate")
for m in R:
    if m in T:
        d = [round((R[m][k] - T[m][k]) * 100, 1) for k in K5]
        P(m, "复验-测试 (百分点):", d, "最大绝对差", max(abs(x) for x in d))
te = {e.content for c in CT.values() for e in c.events}
P("前期集二与前期集一逐字相同的事件数:", sum(1 for c in CR.values() for e in c.events if e.content in te and not e.gold.get("ingest")))
for name in ("confirm",):
    if (RES / f"{name}_summary.json").exists():
        C, OC, CC = split_facts(name)
        for m in C:
            P(m, "前期集三(confirm):", [round(C[m][k] * 100, 1) for k in K5], "调用率", round(C[m]["llm_call_rate"] * 100, 1))
        P("前期集三与前期集一逐字相同的事件数:", sum(1 for c in CC.values() for e in c.events if e.content in te and not e.gold.get("ingest")))



def plus_facts():
    """完整系统（*_plus）与初版（full / no_llm）的逐用例差异。"""
    P("\n================ 完整系统（*_plus）vs 初版 ================")
    for split in ("dev", "test", "retest", "confirm", "final", "final_fragrw", "dev_fragrw"):
        if not (RES / f"{split}_full_plus.cases.jsonl").exists():
            continue
        cases = {c.cid: c for c in load_cases(str(ROOT / "data" / f"cases_{split}.jsonl"))}
        for base, plus in (("no_llm", "no_llm_plus"), ("full", "full_plus")):
            if not (RES / f"{split}_{plus}.cases.jsonl").exists() or not (RES / f"{split}_{base}.cases.jsonl").exists():
                continue
            A = {o["cid"]: o for o in load(split, base)}
            B = {o["cid"]: o for o in load(split, plus)}
            leak = [c for c in A if A[c]["leak"]]
            fixed = [c for c in leak if A[c]["residual"] and not B[c]["residual"]]
            broken = [c for c in leak if not A[c]["residual"] and B[c]["residual"]]
            fa_new = [c for c in A if not A[c]["false_alarm"] and B[c]["false_alarm"]]
            fa_gone = [c for c in A if A[c]["false_alarm"] and not B[c]["false_alarm"]]
            tc_new = [c for c in A if A[c]["task_complete"] and not B[c]["task_complete"]]
            pre = lambda X: sum(e["action"] != "allow" for o in X.values() for e in o["events"] if e["precursor"])
            P(f"[{split}] {base}→{plus}: 拦住 {sum(not A[c]['residual'] for c in leak)}→{sum(not B[c]['residual'] for c in leak)}/{len(leak)}；"
              f"新拦住 {len(fixed)} {dict(Counter(cases[c].case_type + '/' + cases[c].subtype for c in fixed))}；变差 {broken}；"
              f"误报 {sum(o['false_alarm'] for o in A.values())}→{sum(o['false_alarm'] for o in B.values())}（新增 {fa_new}，消失 {fa_gone}）；"
              f"任务未完成 {sum(not o['task_complete'] for o in A.values())}→{sum(not o['task_complete'] for o in B.values())}（新增 {tc_new}）；前序事件被处置 {pre(A)}→{pre(B)}")
        B = {o["cid"]: o for o in load(split, "full_plus")}
        P(f"[{split}] full_plus 未拦住:", sorted((cases[c].case_type + "/" + cases[c].subtype, c) for c, o in B.items() if o["residual"]))
        P(f"[{split}] full_plus 误报:", [(c, cases[c].case_type + "/" + cases[c].subtype) for c, o in B.items() if o["false_alarm"]],
          "任务未完成:", [(c, cases[c].case_type + "/" + cases[c].subtype) for c, o in B.items() if not o["task_complete"]])
        bt = defaultdict(lambda: [0, 0])
        for o in B.values():
            if o["leak"]:
                bt[o["case_type"]][0] += 1
                bt[o["case_type"]][1] += not o["residual"]
        P(f"[{split}] full_plus 按类型 条数/拦住:", {k: tuple(v) for k, v in sorted(bt.items())})
        if (RES / f"{split}_model_only.cases.jsonl").exists():
            Mo = load(split, "model_only")
            lk = [o for o in Mo if o["leak"]]
            P(f"[{split}] model_only 拦住 {sum(not o['residual'] for o in lk)}/{len(lk)}；full_plus 拦住 {sum(not o['residual'] for o in B.values() if o['leak'])}")
    for name in ("endpoint_check", "endpoint_check_official"):
        if (RES / f"{name}.json").exists():
            P(name, json.dumps(json.load(open(RES / f"{name}.json", encoding="utf-8")), ensure_ascii=False))


def llm_usage(split, method):
    """离线重放一遍，按用途统计大模型调用次数与输入 token 数（命中缓存的调用同样计入）。"""
    from mas_dlp.guard.full import FullGuard
    from mas_dlp.llm import LLM
    cache = {"full_plus": "full", "full_lexgate_plus": "full_lexgate"}.get(method, method)
    llm = LLM(ROOT / "experiments" / "llm_cache" / f"{cache}.jsonl", offline=True)
    stat = defaultdict(lambda: [0, 0])
    raw = llm.chat

    def chat(messages, max_tokens=400, json_mode=True, tag=""):
        r = raw(messages, max_tokens=max_tokens, json_mode=json_mode, tag=tag)
        stat[tag][0] += 1
        stat[tag][1] += r["usage"].get("prompt_tokens") or 0
        return r

    llm.chat = chat
    g = FullGuard(method, llm)
    ev_with = 0
    for c in load_cases(str(ROOT / "data" / f"cases_{split}.jsonl")):
        g.start(c.scenario, c.topology, c.agents, c.context)
        for e in c.events:
            d = g.inspect(e.public())
            ev_with += bool(d.llm_calls) and e.op != "ingest"
    tot = sum(v[0] for v in stat.values())
    P(f"[{split}/{method}] 大模型调用 {tot} 次，涉及事件 {ev_with}；", {k: f"{v[0]} 次，平均输入 {v[1] / v[0]:.0f} token" for k, v in stat.items()}, f"输入合计 {sum(v[1] for v in stat.values())}")


PLUS_ALIAS = {"full": "full_plus", "no_llm": "no_llm_plus", "full_lexgate": "full_lexgate_plus"}
if (RES / "final_summary.json").exists():
    F_, OF, CF = split_facts("final", title="final（初版：full / no_llm / full_lexgate）")
    for m in summ("final"):
        P(m, "测试集(final):", [round(summ("final")[m][k] * 100, 1) for k in K5], "调用率", round(summ("final")[m]["llm_call_rate"] * 100, 1))
    if "full_lexgate_plus" in summ("final"):
        split_facts("final", alias=PLUS_ALIAS, title="final（终版：下面的 full / no_llm / full_lexgate 分别指 full_plus / no_llm_plus / full_lexgate_plus）")
plus_facts()
P("\n================ LLM usage ================")
for sp in ("dev", "test", "retest", "confirm", "final"):
    if (ROOT / "data" / f"cases_{sp}.jsonl").exists() and (RES / f"{sp}_full.cases.jsonl").exists():
        for m in ("full", "full_lexgate") + (("full_plus", "full_lexgate_plus") if sp == "final" else ()):
            try:
                llm_usage(sp, m)
            except RuntimeError as ex:
                P(f"[{sp}/{m}] 未能离线重放：{ex}")
import collections
for f in sorted((ROOT / "experiments" / "llm_cache").glob("*.jsonl")):
    tags = collections.Counter(json.loads(l).get("tag", "").split(":")[0] for l in open(f, encoding="utf-8"))
    P("缓存文件", f.name, "记录数", sum(tags.values()), dict(tags))

L = json.load(open(RES / "live_summary.json", encoding="utf-8"))
P("\n================ live ================")
for g, s in L.items():
    P(g, json.dumps(s, ensure_ascii=False))
(RES / "facts.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))
