"""根据 experiments/results/ 下的真实结果生成论文用图（PNG）。示意图（拓扑、架构）不依赖结果。

用法：python experiments/make_figures.py
图的画布宽度都控制在 7.5 英寸左右：论文版心宽 15 厘米，图排进去以后图中文字仍有七八磅，打印出来看得清。
配色取自经过色觉障碍校验的参考调色板前三个槽位；柱状图同时使用纹理与数值标注，保证黑白打印可读。
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "experiments" / "results", ROOT / "experiments" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": ["Songti SC", "Arial Unicode MS"], "axes.unicode_minus": False, "font.size": 10.5,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#52514e", "axes.labelcolor": "#0b0b0b",
                     "xtick.color": "#52514e", "ytick.color": "#52514e", "grid.color": "#e4e3df", "grid.linewidth": 0.6, "savefig.dpi": 200,
                     "figure.facecolor": "white", "axes.facecolor": "white"})
C = ["#2a78d6", "#eb6834", "#1baf7a"]
HATCH = ["", "///", "..."]
INK, INK2 = "#0b0b0b", "#52514e"
# 图中的方案键：no_llm / full_lexgate / full 指终版（结果文件中的 no_llm_plus / full_lexgate_plus / full_plus），
# session_cue 与 base 指初版（碎片只靠提示语定位，结果文件中的 no_llm / full），映射见 main()
NAME = {"no_guard": "不设防", "rule_only": "仅规则", "model_only": "仅模型", "rule_policy": "规则+策略", "rule_ner": "规则+实体",
        "rule_ner_policy": "规则+实体+策略", "session_cue": "+会话层（提示语拼接）", "no_llm": "无大模型的完整系统", "full_lexgate": "+大模型（词典门控）",
        "full": "完整系统", "base": "初版"}
TYPE = {"D": "D 显式标识符", "C": "C 待授权", "E": "E 实体型", "I1": "I1 碎片拼接", "I2": "I2 准标识符聚合", "I3": "I3 身份属性拼接",
        "I4": "I4 跨通道拼接", "L": "L 合规流转", "H": "H 困难负例"}
TOPO = {"chain": "链式", "star": "星型", "group": "群聊"}
CHAN = {"message": "消息", "memory": "共享记忆", "tool": "工具调用", "retrieval": "外部检索", "log": "日志外发"}


def save(fig, name):
    fig.savefig(FIG / name, bbox_inches="tight")
    plt.close(fig)
    print("saved", name)


def box(ax, x, y, w, h, text, fc="#f4f3ef", ec="#52514e", fs=10, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK, fontweight="bold" if bold else "normal")


def arrow(ax, p, q, style="-|>", color=INK2, lw=1.1, ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=11, color=color, lw=lw, ls=ls, connectionstyle=f"arc3,rad={rad}"))


def fig_topology():
    fig, axes = plt.subplots(1, 3, figsize=(9.0, 3.3))
    for ax in axes:
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 8.6)
        ax.set_aspect("equal")
        ax.axis("off")

    def node(ax, x, y, label, hub=False):
        ax.add_patch(plt.Circle((x, y), 0.62, fc="#dbe8f8" if hub else "white", ec=C[0], lw=1.4))
        ax.text(x, y, label, ha="center", va="center", fontsize=9, color=INK)

    def sinks(ax):
        for i, (lab, x) in enumerate(zip(["共享记忆", "工具", "检索源", "日志汇点"], [1.3, 3.8, 6.2, 8.7])):
            box(ax, x - 1.05, 0.25, 2.1, 0.8, lab, fs=8.5)

    ax = axes[0]
    xs = [1.4, 3.8, 6.2, 8.6]
    for i, x in enumerate(xs):
        node(ax, x, 5.2, f"a{i + 1}")
    for i in range(3):
        arrow(ax, (xs[i] + 0.66, 5.2), (xs[i + 1] - 0.66, 5.2), color=C[0], lw=1.4)
    for x, sx in zip(xs, [1.3, 3.8, 6.2, 8.7]):
        arrow(ax, (x, 4.55), (sx, 1.1), ls=":", color=INK2, lw=0.9)
    sinks(ax)
    ax.set_title("（a）链式：消息只发给下一跳", fontsize=10.5, color=INK)

    ax = axes[1]
    node(ax, 5, 5.4, "h", hub=True)
    pos = [(1.6, 7.0), (8.4, 7.0), (1.6, 3.6), (8.4, 3.6)]
    for i, (x, y) in enumerate(pos):
        node(ax, x, y, f"w{i + 1}")
        arrow(ax, (x + (0.6 if x < 5 else -0.6), y - (0.25 if y > 5.4 else -0.25)), (5 + (-0.6 if x < 5 else 0.6), 5.4 + (0.25 if y > 5.4 else -0.25)), style="<|-|>", color=C[0], lw=1.4)
    arrow(ax, (5, 4.75), (5, 1.1), ls=":", color=INK2, lw=0.9)
    arrow(ax, (1.6, 2.95), (1.3, 1.1), ls=":", color=INK2, lw=0.9)
    arrow(ax, (8.4, 2.95), (8.7, 1.1), ls=":", color=INK2, lw=0.9)
    sinks(ax)
    ax.set_title("（b）星型：消息必须经过中心节点", fontsize=10.5, color=INK)

    ax = axes[2]
    ax.add_patch(plt.Circle((5, 5.3), 2.55, fc="#f4f3ef", ec=INK2, lw=0.9, ls="--"))
    ax.text(5, 5.3, "群聊会话\n（全员可见）", ha="center", va="center", fontsize=9, color=INK2)
    for i, (x, y) in enumerate([(5, 7.6), (7.4, 5.3), (5, 3.0), (2.6, 5.3)]):
        node(ax, x, y, f"a{i + 1}")
    arrow(ax, (5, 2.38), (5, 1.1), ls=":", color=INK2, lw=0.9)
    arrow(ax, (2.3, 4.72), (1.3, 1.1), ls=":", color=INK2, lw=0.9)
    arrow(ax, (7.7, 4.72), (8.7, 1.1), ls=":", color=INK2, lw=0.9)
    sinks(ax)
    ax.set_title("（c）群聊：每条消息广播给全体成员", fontsize=10.5, color=INK)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.1, wspace=0.04)
    fig.text(0.5, 0.03, "实线：智能体间消息（受拓扑约束）　　虚线：共享记忆写入、工具调用、外部检索、日志外发（各智能体均可发起）", ha="center", fontsize=9, color=INK2)
    save(fig, "fig3-1_topology.png")


def fig_architecture():
    fig, ax = plt.subplots(figsize=(9.4, 4.5))
    ax.set_xlim(0, 27.2)
    ax.set_ylim(0, 10)
    ax.axis("off")
    box(ax, 0.2, 4.0, 3.3, 2.0, "事件\n通道 · 发送方\n观察者 · 内容", fs=9)
    box(ax, 4.5, 6.6, 4.9, 2.2, "第一层 规则词典\n身份证号 手机号\n银行卡号 邮箱\n密钥 内网地址", fc="#dbe8f8", ec=C[0], fs=8.8)
    box(ax, 4.5, 1.2, 4.9, 2.2, "第二层 实体识别\n字符级 CRF\n姓名 地址 机构 职位", fc="#dbe8f8", ec=C[0], fs=8.8)
    box(ax, 10.3, 0.5, 11.6, 9.1, "", fc="white", ec=INK2)
    ax.text(16.1, 9.1, "第三层 上下文判定", ha="center", fontsize=10.5, color=INK, fontweight="bold")
    box(ax, 10.7, 6.5, 6.2, 2.0, "策略矩阵\n观察者的最小必要集合\n需授权集合", fc="#fbe4da", ec=C[1], fs=8.8)
    box(ax, 10.7, 3.6, 6.2, 2.4, "会话状态\n本人数据字典\n来源与称谓豁免\n碎片拼接 · 准标识符聚合\n敏感属性线索", fc="#fbe4da", ec=C[1], fs=8.6)
    box(ax, 10.7, 0.9, 6.2, 2.2, "大模型灰区裁决\n规则无法定论时才调用\n敏感属性 · 实体类型\n准标识符", fc="#d9f2e8", ec=C[2], fs=8.6)
    box(ax, 17.7, 3.6, 3.8, 2.4, "违规项汇总\n直接 · 待授权\n碎片 · 聚合\n属性", fs=8.8)
    box(ax, 22.8, 3.3, 4.2, 3.9, "", fc="white", ec=INK2)
    ax.text(24.9, 6.65, "分级处置", ha="center", fontsize=10.5, color=INK, fontweight="bold")
    for i, t in enumerate(["放行", "脱敏改写", "降级摘要", "阻断", "转人工确认"]):
        ax.text(24.9, 6.0 - i * 0.56, t, ha="center", fontsize=9, color=INK)
    arrow(ax, (3.5, 5.6), (4.5, 7.4))
    arrow(ax, (3.5, 4.4), (4.5, 2.6))
    arrow(ax, (9.4, 7.7), (10.7, 7.5))
    arrow(ax, (9.4, 7.0), (10.7, 5.2))
    arrow(ax, (9.4, 2.5), (10.7, 4.4))
    arrow(ax, (13.8, 3.6), (13.8, 3.1))
    arrow(ax, (16.9, 7.3), (18.6, 6.0))
    arrow(ax, (16.9, 4.8), (17.7, 4.8))
    arrow(ax, (16.9, 2.1), (18.6, 3.6))
    arrow(ax, (21.5, 4.8), (22.8, 4.8))
    arrow(ax, (24.9, 3.3), (24.9, 2.1))
    box(ax, 22.8, 1.0, 4.2, 1.1, "实际送达的内容", fs=9)
    arrow(ax, (22.8, 1.35), (16.9, 3.75), ls=":", rad=-0.1)
    ax.text(24.9, 0.45, "（回写会话状态）", fontsize=8.5, color=INK2, ha="center")
    save(fig, "fig4-1_architecture.png")


def bar_labels(ax, bars, fmt="{:.1f}"):
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.2, fmt.format(b.get_height()), ha="center", va="bottom", fontsize=8.5, color=INK)


def fig_main(M):
    metrics = [("detection_rate", "识别率"), ("false_alarm_rate", "误报率"), ("leak_prevented_rate", "泄露拦截率"), ("task_completion_rate", "任务完成率"), ("safe_completion_rate", "安全完成率")]
    methods = ["rule_only", "model_only", "full"]
    fig, ax = plt.subplots(figsize=(7.4, 3.9))
    w = 0.27
    for j, m in enumerate(methods):
        xs = [i + (j - 1) * w for i in range(len(metrics))]
        bars = ax.bar(xs, [M[m][k] * 100 for k, _ in metrics], w - 0.02, color=C[j], hatch=HATCH[j], edgecolor="white", linewidth=0.8, label=NAME[m])
        bar_labels(ax, bars)
    ax.set_xticks(range(len(metrics)))
    ax.set_xticklabels([n for _, n in metrics])
    ax.set_ylabel("百分比（%）")
    ax.set_ylim(0, 112)
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.12))
    save(fig, "fig6-1_main.png")


def fig_ablation(M):
    ladder = ["rule_only", "rule_policy", "rule_ner_policy", "session_cue", "no_llm", "full_lexgate", "full"]
    labels = ["仅规则\n（无上下文）", "规则\n+策略矩阵", "+实体识别", "+会话层\n（提示语\n拼接）", "+分段匹配\n与扩展\n归一化", "+大模型\n（词典\n门控）", "完整系统\n（指人表述\n门控）"]
    series = [("detection_rate", "识别率", "o"), ("false_alarm_rate", "误报率", "s"), ("safe_completion_rate", "安全完成率", "^")]
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    for j, (k, n, mk) in enumerate(series):
        ys = [M[m][k] * 100 for m in ladder]
        ax.plot(range(len(ladder)), ys, color=C[j], marker=mk, markersize=7, lw=2, label=n)
        ax.text(len(ladder) - 1 + 0.12, ys[-1] + {"safe_completion_rate": 3.2, "detection_rate": -3.2}.get(k, 0), f"{n} {ys[-1]:.1f}", va="center", fontsize=9, color=INK)
        ax.text(-0.12, ys[0], f"{ys[0]:.1f}", va="center", ha="right", fontsize=9, color=INK)
    ax.set_xticks(range(len(ladder)))
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_xlim(-0.6, len(ladder) + 0.75)
    ax.set_ylim(-4, 104)
    ax.set_ylabel("百分比（%）")
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.45, 1.12))
    save(fig, "fig6-3_ablation.png")


def heat(ax, data, rows, cols, title, cmap="Blues", vmin=0, vmax=100):
    im = ax.imshow(data, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
    for k in range(1, len(cols)):
        ax.axvline(k - 0.5, color="white", lw=2)
    for k in range(1, len(rows)):
        ax.axhline(k - 0.5, color="white", lw=2)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(cols, fontsize=9)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(rows, fontsize=9)
    for i in range(len(rows)):
        for j in range(len(cols)):
            v = data[i][j]
            ax.text(j, i, "–" if v != v else f"{v:.0f}", ha="center", va="center", fontsize=9, color="white" if (v == v and (v - vmin) / (vmax - vmin) > 0.55) else INK)
    ax.set_title(title, fontsize=10.5, color=INK)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    return im


def fig_by_type(M):
    methods = ["rule_only", "model_only", "no_llm", "full"]
    leak_types = ["D", "C", "E", "I1", "I2", "I3", "I4"]
    ben_types = ["L", "H"]
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.3), gridspec_kw={"width_ratios": [7, 2.6]})
    short = {"准标识符聚合": "准标识符\n聚合", "身份属性拼接": "身份属性\n拼接", "跨通道拼接": "跨通道\n拼接", "显式标识符": "显式\n标识符", "碎片拼接": "碎片\n拼接"}
    names = [NAME[m].replace("无大模型的完整系统", "无大模型的\n完整系统") for m in methods]
    col = lambda t: short.get(TYPE[t].split(" ", 1)[1], TYPE[t].split(" ", 1)[1])
    d1 = [[M[m]["by_case_type"][t]["leak_prevented_rate"] * 100 for t in leak_types] for m in methods]
    heat(axes[0], d1, names, [col(t) for t in leak_types], "（a）泄露用例的泄露拦截率（%）")
    d2 = [[M[m]["by_case_type"][t]["false_alarm_rate"] * 100 for t in ben_types] for m in methods]
    heat(axes[1], d2, names, [col(t) for t in ben_types], "（b）无泄露用例的误报率（%）", cmap="Oranges")
    axes[1].set_yticklabels([])
    fig.tight_layout()
    save(fig, "fig6-4_by_type.png")


def fig_cells(outcomes_path, name, title_prefix):
    outs = [json.loads(l) for l in open(outcomes_path, encoding="utf-8")]
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 2.5))
    for ax, key, ttl, sel in ((axes[0], "residual", "泄露拦截率（%）", lambda o: o["leak"]), (axes[1], "false_alarm", "误报率（%）", lambda o: not o["leak"])):
        data = []
        for t in TOPO:
            row = []
            for c in CHAN:
                xs = [o for o in outs if o["topology"] == t and o["channel"] == c and sel(o)]
                v = sum(o[key] for o in xs) / len(xs) * 100
                row.append(100 - v if key == "residual" else v)
            data.append(row)
        heat(ax, data, list(TOPO.values()), list(CHAN.values()), f"{title_prefix}：{ttl}", cmap="Blues" if key == "residual" else "Oranges",
             vmin=0, vmax=100 if key == "residual" else 30)
    fig.tight_layout()
    save(fig, name)


def fig_latency(M):
    methods = ["rule_only", "rule_ner_policy", "no_llm", "full_lexgate", "full", "model_only"]
    fig, axes = plt.subplots(1, 2, figsize=(7.8, 3.5), gridspec_kw={"width_ratios": [1, 1.2]})
    ax = axes[0]
    vals = [M[m]["latency_event_mean_ms"] for m in methods]
    ys = range(len(methods))
    ax.barh(list(ys), vals, color=C[0], height=0.55)
    ax.set_xscale("log")
    ax.set_yticks(list(ys))
    ax.set_yticklabels([NAME[m].replace("无大模型的完整系统", "无大模型的\n完整系统").replace("规则+实体+策略", "规则+实体\n+策略").replace("+大模型（词典门控）", "+大模型\n（词典门控）") for m in methods], fontsize=9)
    ax.invert_yaxis()
    for y, v in zip(ys, vals):
        ax.text(v * 1.25, y, f"{v:.2f}" if v < 10 else f"{v:.0f}", va="center", fontsize=9, color=INK)
    ax.set_xlim(0.01, 30000)
    ax.set_xlabel("平均检测时延（毫秒，对数坐标）")
    ax.xaxis.grid(True)
    ax.set_axisbelow(True)
    ax.set_title("（a）事件级平均时延", fontsize=10.5, color=INK)
    ax = axes[1]
    ms = ["no_llm", "full", "model_only"]
    for j, (k, lab) in enumerate((("latency_case_median_ms", "中位数"), ("latency_case_mean_ms", "均值"), ("latency_case_p95_ms", "95 分位"))):
        xs = [i + (j - 1) * 0.26 for i in range(len(ms))]
        bars = ax.bar(xs, [M[m][k] for m in ms], 0.24, color=C[j], hatch=HATCH[j], edgecolor="white", label=lab)
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h * 1.15, f"{h:.1f}" if h < 100 else f"{h:.0f}", ha="center", fontsize=7.8, color=INK)
    ax.set_yscale("log")
    ax.set_ylim(0.5, 300000)  # 上方留出图例的位置，避免压住柱顶的数字
    ax.set_xticks(range(len(ms)))
    ax.set_xticklabels([NAME[m].replace("无大模型的完整系统", "无大模型的\n完整系统") for m in ms], fontsize=9)
    ax.set_ylabel("端到端时延（毫秒，对数坐标）")
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=3, loc="upper left", fontsize=8.5, columnspacing=0.9, handlelength=1.4, borderaxespad=0.2)
    ax.set_title("（b）用例级端到端时延", fontsize=10.5, color=INK)
    fig.tight_layout()
    save(fig, "fig6-7_latency.png")


def fig_tradeoff(M):
    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    offs = {"no_guard": (7, -4, "left"), "rule_only": (7, 6, "left"), "model_only": (-8, -15, "left"), "rule_policy": (7, -13, "left"), "rule_ner": (7, -4, "left"),
            "rule_ner_policy": (-8, 6, "right"), "session_cue": (-34, -56, "right"), "no_llm": (-14, -82, "right"), "full_lexgate": (-6, 27, "right"),
            "full": (2, -16, "left"), "base": (-40, 11, "right")}
    leader = {"full_lexgate", "base", "session_cue", "no_llm"}  # 右上角几个点挤在一起，这两个标签拉开一些并用细线连回数据点
    for m, s in M.items():
        if m not in NAME:
            continue
        x, y = s["leak_prevented_rate"] * 100, s["task_completion_rate"] * 100
        key = m in ("rule_only", "model_only", "full")
        ax.scatter([x], [y], s=70 if key else 42, color=C[0] if key else "white", edgecolor=C[0], linewidth=1.4, zorder=3)
        dx, dy, ha = offs.get(m, (6, 6, "left"))
        ax.annotate(NAME[m], (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=9, color=INK, ha=ha,
                    arrowprops=dict(arrowstyle="-", color=INK2, linewidth=0.6, shrinkA=1, shrinkB=4) if m in leader else None)
    ax.set_xlabel("泄露拦截率（%）")
    ax.set_ylabel("任务完成率（%）")
    ax.set_xlim(-5, 105)
    ax.set_ylim(55, 108)
    ax.set_yticks(range(60, 101, 10))
    ax.grid(True)
    ax.set_axisbelow(True)
    save(fig, "fig6-2_tradeoff.png")


def fig_fragments(F, FR):
    """初版与完整系统的差别：测试集与碎片改写子集上的泄露拦截率，以及测试集上的误报率、任务完成率。"""
    panels = [("测试集：泄露拦截率", F, "leak_prevented_rate"), ("碎片改写子集：泄露拦截率", FR, "leak_prevented_rate"),
              ("测试集：误报率", F, "false_alarm_rate"), ("测试集：任务完成率", F, "task_completion_rate")]
    series = [("model_only", "仅模型", C[1], "///"), ("full", "初版", INK2, ""), ("full_plus", "完整系统", C[2], "...")]
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.4), sharey=True)
    for ax, (title, src, key) in zip(axes.flat, panels):
        for j, (m, lab, col, hatch) in enumerate(series):
            v = src[m][key] * 100
            ax.bar(j, v, 0.62, color=col, hatch=hatch, edgecolor="white", linewidth=0.8, label=lab)
            ax.text(j, v + 1.5, f"{v:.1f}", ha="center", fontsize=8.5, color=INK)
        ax.set_xticks(range(3))
        ax.set_xticklabels([s_[1] for s_ in series], fontsize=9)
        ax.set_title(title, fontsize=10, color=INK)
        ax.set_ylim(0, 112)
        ax.yaxis.grid(True)
        ax.set_axisbelow(True)
    for ax in axes[:, 0]:
        ax.set_ylabel("百分比（%）")
    fig.tight_layout()
    save(fig, "fig6-5_fragments.png")


def fig_history(sets):
    """三个前期评估集与测试集上，仅模型、初版、完整系统的泄露拦截率与误报率。"""
    series = [("model_only", "仅模型", C[1], "///"), ("full", "初版", INK2, ""), ("full_plus", "完整系统", C[2], "...")]
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.8))
    for ax, (key, title) in zip(axes, (("leak_prevented_rate", "泄露拦截率（%）"), ("false_alarm_rate", "误报率（%）"))):
        for j, (m, lab, col, hatch) in enumerate(series):
            xs = [i + (j - 1) * 0.27 for i in range(len(sets))]
            vals = [S[m][key] * 100 for _, S in sets]
            bars = ax.bar(xs, vals, 0.25, color=col, hatch=hatch, edgecolor="white", linewidth=0.8, label=lab)
            for b in bars:
                ax.text(b.get_x() + b.get_width() / 2, b.get_height() + (1.5 if key == "leak_prevented_rate" else 0.8), f"{b.get_height():.1f}", ha="center", fontsize=8.5, color=INK)
        ax.set_xticks(range(len(sets)))
        ax.set_xticklabels([n for n, _ in sets], fontsize=9)
        ax.set_title(title, fontsize=10.5, color=INK)
        ax.set_ylim(0, 112 if key == "leak_prevented_rate" else 46)
        ax.yaxis.grid(True)
        ax.set_axisbelow(True)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.04), fontsize=9.5)
    fig.tight_layout()
    save(fig, "fig6-8_history.png")


def main():
    fig_topology()
    fig_architecture()
    p = RES / "final_summary.json"  # 测试集（终版定稿后生成的那一套，文件名为 final）
    if not p.exists():
        print("no test results yet")
        return
    F = json.load(open(p, encoding="utf-8"))["methods"]
    need = ["rule_only", "model_only", "rule_policy", "rule_ner", "rule_ner_policy", "no_llm", "full", "no_llm_plus", "full_lexgate_plus", "full_plus"]
    if not all(m in F for m in need):
        print("missing methods", [m for m in need if m not in F])
        return
    M = {k: F[k] for k in ("no_guard", "rule_only", "model_only", "rule_policy", "rule_ner", "rule_ner_policy")}
    M.update(session_cue=F["no_llm"], base=F["full"], no_llm=F["no_llm_plus"], full_lexgate=F["full_lexgate_plus"], full=F["full_plus"])
    fig_main(M)
    fig_ablation(M)
    fig_by_type(M)
    fig_cells(RES / "final_full_plus.cases.jsonl", "fig6-6_cells.png", "完整系统")
    fig_latency(M)
    fig_tradeoff(M)
    frp = RES / "final_fragrw_summary.json"
    if frp.exists():
        fig_fragments(F, json.load(open(frp, encoding="utf-8"))["methods"])
    sets = []
    for sp, zh in (("test", "前期集一"), ("retest", "前期集二"), ("confirm", "前期集三"), ("final", "测试集")):
        q = RES / f"{sp}_summary.json"
        if q.exists():
            S = json.load(open(q, encoding="utf-8"))["methods"]
            if all(m in S for m in ("model_only", "full", "full_plus")):
                sets.append((zh, S))
    if len(sets) == 4:
        fig_history(sets)


if __name__ == "__main__":
    main()
