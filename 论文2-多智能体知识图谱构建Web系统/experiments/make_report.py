"""由 experiments/results/*/metrics.json 生成论文用的汇总表（results/summary.md）和图（figures/*.png）。

用法: python experiments/make_report.py
图表配色取自一组经色觉障碍可分辨性校验的分类色（蓝、橙），双系列图同时用斜线纹理区分，
保证黑白打印时仍可辨认。
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
FIG = ROOT / "figures"

BLUE, ORANGE, INK, MUTED, GRID = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e6e5e1"
plt.rcParams.update({
    "font.sans-serif": ["PingFang SC", "Hiragino Sans GB", "Songti SC", "Arial Unicode MS", "Microsoft YaHei", "SimHei"],
    "axes.unicode_minus": False, "font.size": 10.5, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK, "axes.titlesize": 11.5, "axes.titleweight": "bold",
    "figure.dpi": 100, "savefig.dpi": 220, "savefig.bbox": "tight", "hatch.linewidth": 0.6,
})

SENT_CONFIGS = [
    ("single", "单智能体基线"),
    ("single_selfcheck", "单智能体自检"),
    ("ma_extract", "实体+关系智能体"),
    ("ma_audit_rule", "+审核（仅规则）"),
    ("ma_audit_nofb", "+审核（规则+大模型）"),
    ("ma_full", "完整流水线（含反馈）"),
]
SHORT = {"single": "单智能体", "single_selfcheck": "单智能体自检", "ma_extract": "实体+关系", "ma_audit_rule": "+规则校验", "ma_audit_nofb": "+大模型核验", "ma_full": "完整流水线"}
DOC_CONFIGS = [
    ("single", "单智能体基线"),
    ("single_selfcheck", "单智能体自检"),
    ("ma_extract", "实体+关系智能体（无融合）"),
    ("ma_fusion_rule", "+融合（纯规则）"),
    ("ma_fusion", "+融合智能体"),
    ("ma_audit_nofb", "+审核（无融合、无反馈）"),
    ("ma_audit", "+审核（无融合）"),
    ("ma_full_nofb", "融合+审核（无反馈）"),
    ("ma_full", "完整流水线（融合+审核+反馈）"),
]


def load(name: str) -> dict:
    return json.loads((RES / name / "metrics.json").read_text(encoding="utf-8"))


def pct(x: float) -> str:
    return f"{100 * x:.2f}"


def style(ax, grid_axis: str = "y") -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


# ---------------------------------------------------------------------------
# 表
# ---------------------------------------------------------------------------
def sentence_table(m: dict, entity_label: str) -> list[str]:
    lines = [f"| 系统 | {entity_label} P | R | F1 | 关系 P | R | F1（95% 置信区间） | 关系宏平均 F1 |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for key, label in SENT_CONFIGS:
        x = m["metrics"][key]
        e, r = x["entity"], x["relation"]
        lo, hi = r["ci95"]["f1"]
        lines.append(f"| {label} | {pct(e['p'])} | {pct(e['r'])} | {pct(e['f1'])} | {pct(r['p'])} | {pct(r['r'])} | "
                     f"{pct(r['f1'])}（{pct(lo)}–{pct(hi)}） | {pct(x['relation_macro']['f1'])} |")
    return lines


def significance_table(m: dict, pairs: list[tuple[str, str]], key: str = "relation") -> list[str]:
    names = dict(SENT_CONFIGS)
    lines = ["| 比较（B 相对 A） | F1 差值（百分点） | 95% 置信区间 | 单侧 p 值 |", "| --- | --- | --- | --- |"]
    for a, b in pairs:
        t = m["significance"].get(f"{b}_vs_{a}")
        if not t:
            continue
        t = t[key]
        lines.append(f"| {names[b]} 相对 {names[a]} | {100 * t['delta_f1']:+.2f} | "
                     f"[{100 * t['ci95'][0]:+.2f}, {100 * t['ci95'][1]:+.2f}] | {t['p_value']:.3f} |")
    return lines


def audit_table(m: dict) -> list[str]:
    lines = ["| 系统 | 候选三元组 | 通过 | 拒绝 | 待复核 | 审核修正 | 反馈补充 |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for key, label in SENT_CONFIGS[3:]:
        s = m["metrics"][key]["triple_status"]
        total = sum(s.get(k, 0) for k in ("accepted", "rejected", "pending"))
        lines.append(f"| {label} | {total} | {s.get('accepted', 0)} | {s.get('rejected', 0)} | {s.get('pending', 0)} | "
                     f"{s.get('source_revise', 0)} | {s.get('source_feedback', 0)} |")
    return lines


def cost_table(m: dict, configs) -> list[str]:
    n = m["n"]
    lines = ["| 系统 | 平均调用次数 | 平均输入 token | 其中服务端缓存命中 | 平均输出 token | 估算费用（元/千条） | 输出达到长度上限的调用数 |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for key, label in configs:
        if key not in m["metrics"]:
            continue
        u = m["metrics"][key]["llm_usage"]
        miss = u["prompt_tokens"] - u["server_cached_tokens"]
        cost = (miss * 1 + u["server_cached_tokens"] * 0.02 + u["completion_tokens"] * 4) / 1e6 / n * 1000
        lines.append(f"| {label} | {u['calls'] / n:.2f} | {u['prompt_tokens'] / n:.0f} | {u['server_cached_tokens'] / n:.0f} | "
                     f"{u['completion_tokens'] / n:.0f} | {cost:.2f} | {u.get('runaway_calls', '—')} |")
    return lines


def document_table(m: dict) -> list[str]:
    lines = ["| 系统 | 提及 F1 | 归并 P | 归并 R | 归并 F1 | 被拆分实体占比 | 误合并节点占比 | 重复事实数 | 事实 P | 事实 R | 事实 F1 |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for key, label in DOC_CONFIGS:
        if key not in m["metrics"]:
            continue
        x = m["metrics"][key]
        e, p, r = x["entity_mention"], x["entity_pairwise"], x["relation_fact"]
        merged = key in ("ma_fusion_rule", "ma_fusion", "ma_full", "ma_full_nofb")
        pw = [pct(p["p"]), pct(p["r"]), pct(p["f1"])] if merged else ["—", "—", "—"]
        lines.append(f"| {label} | {pct(e['f1'])} | {' | '.join(pw)} | {pct(x['split_entity_rate'])}% | "
                     f"{pct(x['overmerged_node_rate'])}% | {x['duplicate_facts']} | {pct(r['p'])} | {pct(r['r'])} | {pct(r['f1'])} |")
    return lines


def per_label_table(m: dict, section: str, a: str, b: str) -> list[str]:
    names = dict(SENT_CONFIGS)
    pa, pb = m["metrics"][a][section]["per_label"], m["metrics"][b][section]["per_label"]
    lines = [f"| 类型 | 标注数 | {names[a]} P / R / F1 | {names[b]} P / R / F1 |", "| --- | --- | --- | --- |"]
    for k in sorted(pa, key=lambda k: -pa[k]["gold"]):
        fa, fb = pa[k], pb.get(k, {"p": 0, "r": 0, "f1": 0})
        lines.append(f"| {k} | {fa['gold']} | {pct(fa['p'])} / {pct(fa['r'])} / {pct(fa['f1'])} | {pct(fb['p'])} / {pct(fb['r'])} / {pct(fb['f1'])} |")
    return lines


# ---------------------------------------------------------------------------
# 图
# ---------------------------------------------------------------------------
def fig_sentence_f1(conll: dict, duie: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 3.9), sharey=False)
    for ax, (m, title) in zip(axes, [(conll, "CoNLL04 测试集（288 句）"), (duie, "DuIE 2.0 开发集抽样（1000 句）")]):
        keys = [k for k, _ in SENT_CONFIGS]
        f1 = [100 * m["metrics"][k]["relation"]["f1"] for k in keys]
        lo = [100 * m["metrics"][k]["relation"]["ci95"]["f1"][0] for k in keys]
        hi = [100 * m["metrics"][k]["relation"]["ci95"]["f1"][1] for k in keys]
        xs = range(len(keys))
        ax.bar(xs, f1, width=0.5, color=BLUE, zorder=2)
        ax.errorbar(xs, f1, yerr=[[f - l for f, l in zip(f1, lo)], [h - f for f, h in zip(f1, hi)]],
                    fmt="none", ecolor=INK, elinewidth=1, capsize=3, zorder=3)
        for x, f, h in zip(xs, f1, hi):
            ax.text(x, h + 0.5, f"{f:.1f}", ha="center", va="bottom", fontsize=10, color=INK)
        ax.set_xticks(list(xs), [SHORT[k].replace("单智能体自检", "单智能体\n自检") for k in keys], fontsize=9.5)
        ax.set_ylim(min(lo) - 6, max(hi) + 4)
        ax.set_title(title, loc="left")
        ax.set_ylabel("关系抽取 F1（%）")
        style(ax)
    fig.tight_layout(w_pad=3)
    fig.savefig(FIG / "fig_sentence_f1.png")
    plt.close(fig)


def fig_pr_tradeoff(conll: dict, duie: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.3))
    offsets = {"single": (6, -12), "single_selfcheck": (-8, -4), "ma_extract": (6, 6), "ma_audit_rule": (6, -12),
               "ma_audit_nofb": (-8, 8), "ma_full": (6, -13)}
    for ax, (m, title) in zip(axes, [(conll, "CoNLL04 测试集"), (duie, "DuIE 2.0 开发集抽样")]):
        pts = {k: (100 * m["metrics"][k]["relation"]["r"], 100 * m["metrics"][k]["relation"]["p"]) for k, _ in SENT_CONFIGS}
        rs, ps = [v[0] for v in pts.values()], [v[1] for v in pts.values()]
        x0, x1, y0, y1 = min(rs) - 3, max(rs) + 4, min(ps) - 3, max(ps) + 3
        # 等 F1 线（浅灰）帮助比较
        for f in range(40, 90, 2):
            xs = [x0 + i * (x1 - x0) / 80 for i in range(81)]
            ys = [f * x / (2 * x - f) if 2 * x - f > 0 else None for x in xs]
            ax.plot(xs, ys, color=GRID, linewidth=0.8, zorder=1)
            xm = x1 - 0.2
            ym = f * xm / (2 * xm - f)
            if y0 < ym < y1:
                ax.text(xm, ym, f"F1={f}", fontsize=7.5, color=MUTED, ha="right", va="bottom")
        ks = list(pts)
        chain = [k for k in ks if k != "single_selfcheck"]
        ax.plot([pts[k][0] for k in chain], [pts[k][1] for k in chain], color=BLUE, linewidth=1.2, alpha=0.5, zorder=2)
        ax.plot([pts["single"][0], pts["single_selfcheck"][0]], [pts["single"][1], pts["single_selfcheck"][1]],
                color=ORANGE, linewidth=1.2, alpha=0.6, zorder=2)
        for k in ks:
            color, marker = (ORANGE, "s") if k == "single_selfcheck" else (BLUE, "o")
            ax.scatter(*pts[k], s=64, color=color, marker=marker, edgecolor="white", linewidth=2, zorder=3)
            ha = "right" if offsets[k][0] < 0 else "left"
            ax.annotate(SHORT[k], pts[k], xytext=offsets[k], textcoords="offset points", fontsize=9.5, color=INK, ha=ha)
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_xlabel("召回率（%）")
        ax.set_ylabel("精确率（%）")
        ax.set_title(title, loc="left")
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(length=0)
    fig.tight_layout(w_pad=3)
    fig.savefig(FIG / "fig_pr_tradeoff.png")
    plt.close(fig)


def fig_per_relation(conll: dict) -> None:
    a, b = conll["metrics"]["single"]["relation_macro"]["per_label"], conll["metrics"]["ma_full"]["relation_macro"]["per_label"]
    labels = sorted(a, key=lambda k: -a[k]["gold"])
    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    w = 0.34
    xs = range(len(labels))
    ax.bar([x - w / 2 - 0.015 for x in xs], [100 * a[k]["f1"] for k in labels], width=w, color=BLUE, label="单智能体基线", zorder=2)
    ax.bar([x + w / 2 + 0.015 for x in xs], [100 * b[k]["f1"] for k in labels], width=w, color=ORANGE, hatch="///",
           edgecolor="white", linewidth=0, label="完整流水线", zorder=2)
    for x, k in zip(xs, labels):
        ax.text(x - w / 2 - 0.015, 100 * a[k]["f1"] + 0.8, f"{100 * a[k]['f1']:.1f}", ha="center", fontsize=9)
        ax.text(x + w / 2 + 0.015, 100 * b[k]["f1"] + 0.8, f"{100 * b[k]['f1']:.1f}", ha="center", fontsize=9)
    ax.set_xticks(list(xs), [f"{k}\n（{a[k]['gold']} 例）" for k in labels], fontsize=9.5)
    ax.set_ylabel("关系抽取 F1（%）")
    ax.set_ylim(40, 82)
    ax.legend(frameon=False, loc="upper right", ncol=2)
    ax.set_title("CoNLL04 各关系类型的 F1", loc="left")
    style(ax)
    fig.savefig(FIG / "fig_per_relation.png")
    plt.close(fig)


def fig_fusion(doc: dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9), gridspec_kw={"width_ratios": [1.25, 1.15, 0.9]})
    rule, agent, none = doc["metrics"]["ma_fusion_rule"], doc["metrics"]["ma_fusion"], doc["metrics"]["ma_extract"]
    w = 0.34
    # (a) 成对归并 P/R/F1
    ax = axes[0]
    for i, (key, name) in enumerate([("p", "精确率"), ("r", "召回率"), ("f1", "F1")]):
        va, vb = 100 * rule["entity_pairwise"][key], 100 * agent["entity_pairwise"][key]
        ax.bar(i - w / 2 - 0.015, va, width=w, color=BLUE, zorder=2, label="纯规则融合" if i == 0 else None)
        ax.bar(i + w / 2 + 0.015, vb, width=w, color=ORANGE, hatch="///", edgecolor="white", linewidth=0, zorder=2,
               label="融合智能体" if i == 0 else None)
        ax.text(i - w / 2 - 0.015, va + 1.2, f"{va:.1f}", ha="center", fontsize=9)
        ax.text(i + w / 2 + 0.015, vb + 1.2, f"{vb:.1f}", ha="center", fontsize=9)
    ax.set_xticks([0, 1, 2], ["精确率", "召回率", "F1"])
    ax.set_ylim(0, 88)
    ax.set_ylabel("成对归并指标（%）")
    ax.set_title("(a) 实体归并质量", loc="left")
    ax.legend(frameon=False, loc="upper right", fontsize=9)
    style(ax)
    # (b) 被拆分实体占比 / 误合并节点占比
    ax = axes[1]
    for i, (x, name) in enumerate([(none, "无融合"), (rule, "纯规则"), (agent, "融合智能体")]):
        va, vb = 100 * x["split_entity_rate"], 100 * x["overmerged_node_rate"]
        ax.bar(i - w / 2 - 0.015, va, width=w, color=BLUE, zorder=2, label="被拆分实体占比" if i == 0 else None)
        ax.bar(i + w / 2 + 0.015, vb, width=w, color=ORANGE, hatch="///", edgecolor="white", linewidth=0, zorder=2,
               label="误合并节点占比" if i == 0 else None)
        ax.text(i - w / 2 - 0.015, va + 0.15, f"{va:.1f}", ha="center", fontsize=9)
        ax.text(i + w / 2 + 0.015, vb + 0.15, f"{vb:.1f}", ha="center", fontsize=9)
    ax.set_xticks([0, 1, 2], ["无融合", "纯规则", "融合智能体"])
    ax.set_ylim(0, 10.5)
    ax.set_ylabel("占比（%）")
    ax.set_title("(b) 两类归并错误", loc="left")
    ax.legend(frameon=False, loc="upper right", fontsize=9)
    style(ax)
    # (c) 重复事实数
    ax = axes[2]
    vals = [none["duplicate_facts"], rule["duplicate_facts"], agent["duplicate_facts"]]
    ax.bar([0, 1, 2], vals, width=0.42, color=BLUE, zorder=2)
    for i, v in enumerate(vals):
        ax.text(i, v + 5, str(v), ha="center", fontsize=9.5)
    ax.set_xticks([0, 1, 2], ["无融合", "纯规则", "融合智能体"])
    ax.set_ylabel("重复输出的事实数")
    ax.set_ylim(0, max(vals) * 1.15)
    ax.set_title("(c) 冗余事实", loc="left")
    style(ax)
    fig.tight_layout(w_pad=2.5)
    fig.savefig(FIG / "fig_fusion.png")
    plt.close(fig)


def fig_document(sub: dict) -> None:
    """文档级各配置的关系事实 F1（横向柱状图，误差线为 95% 置信区间）。"""
    keys = [k for k, _ in DOC_CONFIGS if k in sub["metrics"]]
    labels = dict(DOC_CONFIGS)
    f1 = [100 * sub["metrics"][k]["relation_fact"]["f1"] for k in keys]
    lo = [100 * sub["metrics"][k]["relation_fact"]["ci95"]["f1"][0] for k in keys]
    hi = [100 * sub["metrics"][k]["relation_fact"]["ci95"]["f1"][1] for k in keys]
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    ys = list(range(len(keys)))[::-1]
    ax.barh(ys, f1, height=0.5, color=BLUE, zorder=2)
    ax.errorbar(f1, ys, xerr=[[f - l for f, l in zip(f1, lo)], [h - f for f, h in zip(f1, hi)]],
                fmt="none", ecolor=INK, elinewidth=1, capsize=3, zorder=3)
    for y, f, h, k in zip(ys, f1, hi, keys):
        p, r = sub["metrics"][k]["relation_fact"]["p"], sub["metrics"][k]["relation_fact"]["r"]
        ax.text(h + 0.4, y, f"{f:.1f}   （P {100 * p:.1f} / R {100 * r:.1f}）", va="center", fontsize=9.5, color=INK)
    ax.set_yticks(ys, [labels[k] for k in keys], fontsize=10)
    ax.set_xlim(30, max(hi) + 11)
    ax.set_xlabel("关系事实 F1（%）")
    ax.set_title(f"Re-DocRED 开发集抽样（{sub['n']} 篇）", loc="left")
    style(ax, "x")
    fig.savefig(FIG / "fig_document.png")
    plt.close(fig)


def fig_cost(conll: dict, duie: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.7))
    keys = [k for k, _ in SENT_CONFIGS if k not in ("ma_audit_rule", "single_selfcheck")]
    for ax, (m, title) in zip(axes, [(conll, "CoNLL04"), (duie, "DuIE 2.0")]):
        n = m["n"]
        calls = [m["metrics"][k]["llm_usage"]["calls"] / n for k in keys]
        ax.bar(range(len(keys)), calls, width=0.45, color=BLUE, zorder=2)
        for i, k in enumerate(keys):
            out = m["metrics"][k]["llm_usage"]["completion_tokens"] / n
            ax.text(i, calls[i] + 0.06, f"{calls[i]:.2f} 次\n输出 {out:.0f} token", ha="center", fontsize=9, linespacing=1.4)
        ax.set_xticks(range(len(keys)), [SHORT[k] for k in keys], fontsize=9.5)
        ax.set_ylim(0, 4.2)
        ax.set_ylabel("每句平均模型调用次数")
        ax.set_title(title, loc="left")
        style(ax)
    fig.tight_layout(w_pad=3)
    fig.savefig(FIG / "fig_cost.png")
    plt.close(fig)


def fig_run_variance() -> None:
    """重复运行：每个配置各次运行的关系 F1（圆点）及其均值（短横线）。"""
    path = RES / "run_variance.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 3.9), sharey=False)
    for ax, (ds, title) in zip(axes, [("conll04", "CoNLL04 测试集（288 句，3 次运行）"), ("duie", "DuIE 2.0 开发集抽样（1000 句，2 次运行）")]):
        res = data[ds]
        keys = [k for k, _ in SENT_CONFIGS]
        every = [v for k in keys for v in res["configs"][k]["f1"]["values"]]
        for x, k in enumerate(keys):
            f1 = res["configs"][k]["f1"]
            n = len(f1["values"])
            for i, v in enumerate(f1["values"]):
                ax.scatter(x + (i - (n - 1) / 2) * 0.16, v, s=58, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3,
                           label="单次运行" if x == 0 and i == 0 else None)
            ax.plot([x - 0.3, x + 0.3], [f1["mean"]] * 2, color=INK, linewidth=1.6, zorder=2, label="均值" if x == 0 else None)
            ax.text(x, max(f1["values"]) + 0.45, f"{f1['mean']:.1f}", ha="center", va="bottom", fontsize=10, color=INK)
        ax.set_xticks(range(len(keys)), [SHORT[k].replace("单智能体自检", "单智能体\n自检") for k in keys], fontsize=9.5)
        ax.set_ylim(min(every) - 1.2, max(every) + 1.6)
        ax.set_title(title, loc="left")
        ax.set_ylabel("关系抽取 F1（%）")
        ax.legend(frameon=False, loc="lower right", ncol=2)
        style(ax)
    fig.tight_layout(w_pad=3)
    fig.savefig(FIG / "fig_run_variance.png")
    plt.close(fig)


def variance_section() -> list[str]:
    """重复运行的汇总（由 analyze_runs.py 生成的 run_variance.json）。"""
    path = RES / "run_variance.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    names = dict(SENT_CONFIGS)
    out = ["", "## 6 重复运行（由 `analyze_runs.py` 生成）", "",
           "同一组样本、提示词和参数，各次运行使用独立的缓存；第 1 次即上面各节的正式结果。"]
    for ds, title in (("conll04", "CoNLL04"), ("duie", "DuIE 2.0")):
        if ds not in data:
            continue
        res = data[ds]
        n = len(res["runs"])
        runs = " | ".join(f"第 {i + 1} 次" for i in range(n))
        out += ["", f"{title} 各次运行的关系 F1（%）：", "", f"| 系统 | {runs} | 均值 | 标准差 |", "| --- |" + " --- |" * (n + 2)]
        for c, e in res["configs"].items():
            f1 = e["f1"]
            out.append(f"| {names[c]} | " + " | ".join(f"{v:.2f}" for v in f1["values"]) + f" | {f1['mean']:.2f} | {f1['std']:.2f} |")
        out += ["", f"{title} 各项比较的 F1 差值（百分点；括号内为配对检验的单侧 p 值）：", "",
                f"| 比较（B 相对 A） | {runs} | 均值 |", "| --- |" + " --- |" * (n + 1)]
        for key, e in res["pairs"].items():
            b, a = key.split("_vs_")
            cells = " | ".join(f"{d:+.2f}（{p:.3f}）" for d, p in zip(e["deltas"], e["p_values"]))
            out.append(f"| {names[b]} 相对 {names[a]} | {cells} | {e['mean']:+.2f} |")
    return out


def main() -> None:
    FIG.mkdir(exist_ok=True)
    conll, duie, doc = load("conll04-main"), load("duie-main"), load("redocred-main")
    sub = doc          # 文档级的全部配置现在都在 200 篇上运行
    err = json.loads((RES / "error_analysis.json").read_text(encoding="utf-8"))
    sent_pairs = [("single", "single_selfcheck"), ("single", "ma_extract"), ("single_selfcheck", "ma_extract"),
                  ("ma_extract", "ma_audit_rule"), ("ma_extract", "ma_audit_nofb"),
                  ("ma_audit_rule", "ma_audit_nofb"), ("ma_audit_nofb", "ma_full"), ("ma_extract", "ma_full"),
                  ("ma_audit_rule", "ma_full"), ("single_selfcheck", "ma_audit_rule"), ("single_selfcheck", "ma_full"),
                  ("single", "ma_full")]
    out = ["# 实验结果汇总", "", "本文件由 `experiments/make_report.py` 根据各 `metrics.json` 自动生成，论文中的数字均取自这里。指标单位为百分比。", ""]
    out += ["## 1 CoNLL04 测试集（288 句）", "", '实体按"名称 + 类型"匹配；关系按"头实体、关系、尾实体"匹配。', ""]
    out += sentence_table(conll, "实体") + ["", "配对自助检验（关系 F1，5000 次重采样）：", ""] + significance_table(conll, sent_pairs)
    out += ["", "实体 F1 的配对检验：", ""] + significance_table(conll, [("single", "ma_extract"), ("ma_extract", "ma_full"), ("single", "ma_full")], "entity")
    out += ["", "审核结论统计：", ""] + audit_table(conll)
    out += ["", "各实体类型（单智能体基线与完整流水线）：", ""] + per_label_table(conll, "entity_macro", "single", "ma_full")
    out += ["", "各关系类型（单智能体基线与完整流水线）：", ""] + per_label_table(conll, "relation_macro", "single", "ma_full")
    out += ["", "调用开销：", ""] + cost_table(conll, SENT_CONFIGS)
    out += ["", "## 2 DuIE 2.0 开发集抽样（1000 句）", "", "DuIE 只标注了参与关系的实体，这里的实体指标只统计最终三元组中出现的实体（不区分类型）。", ""]
    out += sentence_table(duie, "关系实体") + ["", "配对自助检验（关系 F1）：", ""] + significance_table(duie, sent_pairs)
    out += ["", "审核结论统计：", ""] + audit_table(duie) + ["", "调用开销：", ""] + cost_table(duie, SENT_CONFIGS)
    out += ["", "## 3 Re-DocRED 开发集抽样（200 篇）：知识融合", ""] + document_table(doc)
    out += ["", "配对自助检验（成对归并 F1 / 关系事实 F1）：", ""]
    out += ["| 比较（B 相对 A） | 归并 F1 差值 | p 值 | 事实 F1 差值 | p 值 |", "| --- | --- | --- | --- | --- |"]
    names = dict(DOC_CONFIGS)
    for a, b in [("ma_extract", "ma_fusion"), ("ma_fusion_rule", "ma_fusion")]:
        t = doc["significance"][f"{b}_vs_{a}"]
        out.append(f"| {names[b]} 相对 {names[a]} | {100 * t['pair']['delta_f1']:+.2f} | {t['pair']['p_value']:.3f} | "
                   f"{100 * t['rel']['delta_f1']:+.2f} | {t['rel']['p_value']:.3f} |")
    st = doc["metrics"]["ma_fusion"]["pipeline_stats"]
    out += ["", f"融合过程统计（200 篇）：实体名 {st['fusion_mentions']} 个，归并为 {st['fusion_nodes']} 个节点；规则直接合并 {st['fusion_rule_merges']} 次；"
            f"交大语言模型判定的候选对 {st['fusion_llm_pairs']} 对，其中判为同一实体 {st['fusion_llm_merges']} 对；三元组 {st['fusion_triples_in']} → {st['fusion_triples_out']}。"]
    out += ["", "调用开销：", ""] + cost_table(doc, DOC_CONFIGS)
    out += ["", "## 4 Re-DocRED 开发集抽样（200 篇）：完整流水线", "",
            "带审核的配置第一批（2026-11-29 上午，DeepSeek 官方接口）在 200 篇上运行到一半时因额度中断，余下的调用和单智能体自检对照在同日下午经中转接口调用同一版本的模型补齐。", "",
            "配对自助检验（关系事实 F1）：", ""]
    out += ["| 比较（B 相对 A） | 事实 F1 差值 | 95% 置信区间 | p 值 |", "| --- | --- | --- | --- |"]
    for a, b in [("single", "ma_full"), ("ma_extract", "ma_full"), ("ma_extract", "ma_fusion"), ("ma_fusion", "ma_full"),
                 ("ma_extract", "ma_audit"),
                 ("ma_extract", "ma_audit_nofb"), ("ma_fusion", "ma_full_nofb"), ("ma_full_nofb", "ma_full"),
                 ("single", "single_selfcheck"), ("single_selfcheck", "ma_extract"), ("single_selfcheck", "ma_full")]:
        t = sub["significance"][f"{b}_vs_{a}"]["rel"]
        out.append(f"| {names[b]} 相对 {names[a]} | {100 * t['delta_f1']:+.2f} | [{100 * t['ci95'][0]:+.2f}, {100 * t['ci95'][1]:+.2f}] | {t['p_value']:.3f} |")
    s2 = sub["metrics"]["ma_full"]["pipeline_stats"]
    out += ["", f"完整流水线的审核统计（200 篇）：通过 {s2['audit_accepted']} 条，拒绝 {s2['audit_rejected']} 条（其中规则拒绝 {s2.get('audit_rule_rejected', 0)} 条），"
            f"修正 {s2['audit_revised']} 条；审核智能体提出疑似遗漏 {s2['audit_feedback_suggested']} 条，经关系抽取智能体确认后补入 {s2['audit_feedback_added']} 条；"
            f"剔除实体 {s2['audit_entity_dropped']} 个。"]
    da = err["redocred"]["audit"]
    out += ["", f"审核决定与标注的符合情况（200 篇，完整流水线）：被拒绝的三元组中不在标注里的 {da['rejected_not_in_gold']} 条、在标注里的 {da['rejected_in_gold']} 条；"
            f"反馈补充的三元组中在标注里的 {da['feedback_in_gold']} 条、不在标注里的 {da['feedback_not_in_gold']} 条；"
            f"审核修正后通过的三元组中在标注里的 {da['revised_in_gold']} 条、不在标注里的 {da['revised_not_in_gold']} 条。"]
    out += ["", "## 5 错误分析（由 `analyze_errors.py` 生成）", ""]
    names = dict(SENT_CONFIGS)
    for ds, title in (("conll04", "CoNLL04"), ("duie", "DuIE 2.0")):
        et = err[ds]["error_types"]
        out += [f"{title} 关系抽取错误的类型分布（条数）：", "",
                "| 错误类型 | 单智能体基线：多报 | 完整流水线：多报 | 单智能体基线：漏报 | 完整流水线：漏报 |", "| --- | --- | --- | --- | --- |"]
        kinds = ["标注中无对应关系", "完全遗漏", "实体边界不一致", "关系类型选错", "方向颠倒"]
        for k in kinds:
            cell = lambda c, side: str(et[c][side].get(k, "—")) if k in et[c][side] or (k != "标注中无对应关系" and side == "fp") or (k != "完全遗漏" and side == "fn") else "—"  # noqa: E731
            out.append(f"| {k} | {cell('single', 'fp')} | {cell('ma_full', 'fp')} | {cell('single', 'fn')} | {cell('ma_full', 'fn')} |")
        out.append(f"| 合计 | {et['single']['fp_total']} | {et['ma_full']['fp_total']} | {et['single']['fn_total']} | {et['ma_full']['fn_total']} |")
        bg = err[ds]["by_gold_triples"]
        out += ["", f"{title} 按句内标注三元组数分组的关系 P / R / F1（%）：", "",
                "| 句内三元组数 | 句数 | 单智能体基线 | 单智能体自检 | 完整流水线 |", "| --- | --- | --- | --- | --- |"]
        for k in bg["single"]:
            f = lambda c: f"{pct(bg[c][k]['p'])} / {pct(bg[c][k]['r'])} / {pct(bg[c][k]['f1'])}"  # noqa: E731
            out.append(f"| {k} | {bg['single'][k]['sentences']} | {f('single')} | {f('single_selfcheck')} | {f('ma_full')} |")
        out.append("")
    ea = err["conll04"]["entity_audit"]
    out += [f"CoNLL04 上审核智能体对实体的处理：剔除 {ea['dropped_total']} 个，其中不在标注里的 {ea['dropped_not_in_gold']} 个、在标注里的 {ea['dropped_in_gold']} 个；"
            f"改类型 {ea['retyped_total']} 个，其中改成与标注一致的 {ea['retyped_to_gold']} 个、把原本正确的改错的 {ea['retyped_from_gold']} 个。"]
    out += variance_section()
    (RES / "summary.md").write_text("\n".join(out) + "\n", encoding="utf-8")

    fig_sentence_f1(conll, duie)
    fig_pr_tradeoff(conll, duie)
    fig_per_relation(conll)
    fig_fusion(doc)
    fig_cost(conll, duie)
    fig_document(sub)
    fig_run_variance()
    print("已生成 results/summary.md 和 figures/ 下 7 张图")


if __name__ == "__main__":
    main()
