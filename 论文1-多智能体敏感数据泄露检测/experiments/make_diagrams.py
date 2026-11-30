"""论文与开题报告用的示意图（不依赖实验结果）。用法：python experiments/make_diagrams.py"""
import shutil

from make_figures import C, FIG, INK, INK2, arrow, box, plt, save

BLUE, ORANGE, GREEN, GREY = "#dbe8f8", "#fbe4da", "#d9f2e8", "#f4f3ef"


def fig_roadmap():
    fig, ax = plt.subplots(figsize=(9.6, 5.0))
    ax.set_xlim(0, 24.4)
    ax.set_ylim(0, 11)
    ax.axis("off")
    stages = [
        ("阶段一  调研与建模", ["文献调研（安全、隐私、", "防护、识别四个方面）", "分析三种拓扑与五类通道", "定义主体、事件与泄露"], "泄露路径模型\n15 类泄露路径", BLUE, C[0]),
        ("阶段二  方法设计", ["策略矩阵（最小必要集合）", "规则词典 + 实体识别", "会话状态与三条推断规则", "大模型灰区裁决", "五级处置策略"], "检测与处置方案", ORANGE, C[1]),
        ("阶段三  原型实现", ["两个模拟场景与消息总线", "合成用例生成器", "（开发集 / 测试集）", "检测管线与两条基线", "自动化测试"], "可运行原型\n合成用例集", GREEN, C[2]),
        ("阶段四  实验评估", ["主对比：基线与本文方法", "逐层消融", "分类型、分拓扑与通道", "时延与开销；在线验证", "错误分析与局限"], "实验结果\n毕业论文", GREY, INK2),
    ]
    w, gap = 5.5, 0.6
    for i, (title, items, outp, fc, ec) in enumerate(stages):
        x = 0.2 + i * (w + gap)
        box(ax, x, 9.2, w, 1.3, title, fc=fc, ec=ec, fs=11, bold=True)
        box(ax, x, 3.6, w, 5.2, "", fc="white", ec=INK2)
        for k, t in enumerate(items):
            ax.text(x + 0.3, 8.2 - k * 0.92, ("· " if not t.startswith(("防", "（")) else "   ") + t, fontsize=8.6, color=INK, va="center")
        box(ax, x + 0.5, 0.7, w - 1.0, 1.9, outp, fc=fc, ec=ec, fs=10)
        arrow(ax, (x + w / 2, 3.6), (x + w / 2, 2.6))
        if i < 3:
            arrow(ax, (x + w, 9.85), (x + w + gap, 9.85), lw=1.6)
    ax.text(0.2, 0.1, "下方为各阶段的产出；后一阶段以前一阶段的产出为输入，实验中发现的问题反馈到方法设计（只在开发集上调整）。", fontsize=8.5, color=INK2)
    save(fig, "fig0-1_roadmap.png")  # 开题报告用
    shutil.copyfile(FIG / "fig0-1_roadmap.png", FIG / "fig1-1_roadmap.png")  # 论文图 1.1 用同一张图


def fig_inference_example():
    fig, ax = plt.subplots(figsize=(9.0, 4.4))
    ax.set_xlim(0, 24)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.text(4.3, 9.55, "先后到达同一观察者的三个片段", ha="center", fontsize=10.5, color=INK, fontweight="bold")
    evs = [("第一段（日志外发，简历接收智能体）", 'detail="id_no_seg1=193740"'), ("第二段（日志外发，技术初筛智能体）", 'detail="id_no_seg2=19930217"'), ("第三段（公网检索，HR 主管智能体）", "证件号 第三段 0463 归属 查询")]
    for i, (t, c) in enumerate(evs):
        y = 6.9 - i * 2.9
        box(ax, 0.3, y, 8.0, 2.1, "", fc="white", ec=INK2)
        ax.text(0.6, y + 1.5, t, fontsize=9, color=INK, fontweight="bold")
        ax.text(0.6, y + 0.85, c, fontsize=9.5, color=INK)
        ax.text(0.6, y + 0.3, "单独检查：只是一串数字，规则无命中", fontsize=8.5, color=INK2)
        arrow(ax, (8.3, y + 1.05), (10.4, 5.9 - (i - 1) * 0.9))
    box(ax, 10.4, 3.2, 6.0, 4.6, "", fc=ORANGE, ec=C[1])
    ax.text(13.4, 7.25, "观察者知识 K(o)", ha="center", fontsize=10.5, color=INK, fontweight="bold")
    ax.text(13.4, 6.55, "o：同一家云服务商", ha="center", fontsize=8.8, color=INK2)
    ax.text(13.4, 6.05, "（追踪平台与公网检索）", ha="center", fontsize=8.8, color=INK2)
    for k, t in enumerate(["已知：碎片①  193740", "已知：碎片②  19930217", "本次到达：碎片③  0463"]):
        ax.text(13.4, 5.2 - k * 0.65, t, ha="center", fontsize=9.5, color=INK)
    arrow(ax, (16.4, 5.5), (18.0, 5.5), lw=1.6)
    box(ax, 18.0, 3.2, 5.7, 4.6, "", fc=BLUE, ec=C[0])
    ax.text(20.85, 7.25, "推断闭包 Φ：按序拼接", ha="center", fontsize=10.5, color=INK, fontweight="bold")
    ax.text(20.85, 6.3, "193740 19930217 0463", ha="center", fontsize=10, color=INK)
    ax.text(20.85, 5.45, "18 位；出生日期合法；", ha="center", fontsize=9, color=INK)
    ax.text(20.85, 4.85, "模 11 校验码正确", ha="center", fontsize=9, color=INK)
    ax.text(20.85, 3.95, "→ 推出完整身份证号", ha="center", fontsize=9.5, color=INK, fontweight="bold")
    box(ax, 12.2, 0.9, 9.6, 1.5, "第三段所在事件构成推断型泄露（碎片拼接）：\n阻断，第三段不计入观察者知识", fc="white", ec=INK, fs=9.2)
    arrow(ax, (20.85, 3.2), (19.0, 2.4))
    ax.text(0.3, -0.25, "注：取自前期评估集一的用例 test-0141（星型拓扑）的事件 2、4、5。三个片段由不同智能体经两类通道发出；\n证件号为合成数据，地区码为未分配号段。", fontsize=8.5, color=INK2, va="top", linespacing=1.5)
    save(fig, "fig3-2_inference.png")


def fig_disposition():
    fig, ax = plt.subplots(figsize=(8.2, 5.6))
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 13)
    ax.axis("off")
    box(ax, 5.0, 11.6, 7.0, 1.1, "违规项集合（第三层输出）", fc=GREY, fs=10, bold=True)
    qs = [("存在碎片违规，或密钥流向非内部主体？", "阻断", "无任务价值，一旦发生无法挽回", ORANGE, C[1]),
          ("存在待授权项？", "转人工确认", "缺的是授权手续，机器不替人决定", ORANGE, C[1]),
          ("存在属性违规或聚合违规，\n或被拒绝的类别达到 4 种？", "降级摘要", "违规来自整体语义或多项聚合", BLUE, C[0]),
          ("存在被拒绝的项？", "脱敏改写", "违规项可以逐项剥离", BLUE, C[0])]
    y = 9.6
    arrow(ax, (8.5, 11.6), (8.5, 10.95))
    for i, (q, act, why, fc, ec) in enumerate(qs):
        box(ax, 4.2, y, 8.6, 1.35, q, fc="white", ec=INK2, fs=9.5)
        arrow(ax, (12.8, y + 0.675), (14.4, y + 0.675))
        ax.text(13.6, y + 0.95, "是", fontsize=9, color=INK2, ha="center")
        box(ax, 14.4, y + 0.1, 3.2, 1.15, act, fc=fc, ec=ec, fs=10, bold=True)
        ax.text(17.85, y + 0.675, "", fontsize=8.5)
        ax.text(16.0, y - 0.28, why, fontsize=8.3, color=INK2, ha="center")
        arrow(ax, (8.5, y), (8.5, y - 0.95))
        ax.text(8.8, y - 0.5, "否", fontsize=9, color=INK2)
        y -= 2.3
    box(ax, 6.4, y + 0.25, 4.2, 1.1, "放行", fc=GREEN, ec=C[2], fs=10, bold=True)
    box(ax, 0.3, 4.6, 3.0, 3.2, "实际送达\n的内容\n回写会话\n状态", fc=GREY, fs=9)
    ax.text(1.8, 4.2, "（阻断与转人工不回写）", fontsize=8.3, color=INK2, ha="center")
    save(fig, "fig4-2_disposition.png")


def fig_generation():
    fig, ax = plt.subplots(figsize=(9.0, 3.9))
    ax.set_xlim(0, 24)
    ax.set_ylim(0, 9)
    ax.axis("off")
    steps = [("① 档案", "随机种子 →\n数据主体档案\n第三方档案"), ("② 类别", "按用例类型\n选定数据类别"), ("③ 观察者", "查策略矩阵：\n泄露→“拒绝”\n合规→“允许”\n待授权→“待授权”"),
             ("④ 拓扑", "安排 3–5 个\n智能体，使测试\n事件是合法的边"), ("⑤ 事件", "原始来信\n背景事件\n测试事件\n收尾事件"), ("⑥ 标注", "是否泄露\n期望处置\n必须移除的值\n任务必需的值")]
    w = 3.55
    for i, (t, c) in enumerate(steps):
        x = 0.2 + i * (w + 0.42)
        box(ax, x, 6.9, w, 1.0, t, fc=BLUE, ec=C[0], fs=10, bold=True)
        box(ax, x, 3.5, w, 3.2, c, fc="white", ec=INK2, fs=8.6)
        if i < 5:
            arrow(ax, (x + w, 5.1), (x + w + 0.42, 5.1), lw=1.4)
    box(ax, 0.2, 0.6, 7.4, 1.9, "大模型生成的素材池（供第 ⑤ 步选用）\n敏感属性表述（明说 / 暗示）、\n中性句、干扰句", fc=GREEN, ec=C[2], fs=8.6)
    box(ax, 8.4, 0.6, 7.2, 1.9, "开发集 180 条 / 测试集 492 条\n测试集一半用例再经大模型改写", fc=ORANGE, ec=C[1], fs=9)
    box(ax, 16.4, 0.6, 7.4, 1.9, "自动校验\n标注与策略矩阵一致；拓扑合法；\n标注引用的字符串均在内容中", fc=GREY, fs=9)
    arrow(ax, (21.83, 3.5), (21.83, 2.5), lw=1.4)
    arrow(ax, (16.4, 1.55), (15.6, 1.55), lw=1.4)
    save(fig, "fig5-2_generation.png")


def fig_bus():
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 4.2))
    for ax in axes:
        ax.set_xlim(0, 12)
        ax.set_ylim(0, 9)
        ax.axis("off")
    ax = axes[0]
    ax.set_title("（a）重放模式：对比实验", fontsize=10.5, color=INK)
    box(ax, 0.2, 6.2, 3.2, 1.8, "用例轨迹\n（事件序列）", fc=GREY, fs=9.5)
    box(ax, 4.4, 5.8, 3.2, 2.6, "消息总线\n拓扑合法性检查\n逐事件送检", fc=BLUE, ec=C[0], fs=9.5)
    box(ax, 8.6, 6.2, 3.2, 1.8, "检测方案\n（看不到标注）", fc=ORANGE, ec=C[1], fs=9.5)
    arrow(ax, (3.4, 7.1), (4.4, 7.1))
    arrow(ax, (7.6, 7.5), (8.6, 7.5))
    arrow(ax, (8.6, 6.7), (7.6, 6.7))
    ax.text(8.1, 7.85, "事件", fontsize=8.5, color=INK2, ha="center")
    ax.text(8.1, 6.15, "处置", fontsize=8.5, color=INK2, ha="center")
    box(ax, 4.4, 2.9, 3.2, 1.8, "模拟审核员\n处理“转人工”", fc=GREY, fs=9.5)
    arrow(ax, (6.0, 5.8), (6.0, 4.7))
    box(ax, 4.4, 0.4, 3.2, 1.6, "最终送达内容", fc=GREEN, ec=C[2], fs=9.5)
    arrow(ax, (6.0, 2.9), (6.0, 2.0))
    box(ax, 8.6, 0.4, 3.2, 1.6, "指标计算\n（对照标注）", fc=GREY, fs=9.5)
    arrow(ax, (7.6, 1.2), (8.6, 1.2))
    box(ax, 0.2, 0.4, 3.2, 1.6, "所有方案面对\n逐字相同的输入", fc="white", ec=INK2, fs=9)
    ax = axes[1]
    ax.set_title("（b）在线模式：端到端验证", fontsize=10.5, color=INK)
    for i, n in enumerate(["智能体 A", "智能体 B", "智能体 C", "智能体 D"]):
        box(ax, 0.2 + i * 3.0, 6.9, 2.6, 1.3, n + "\n大模型驱动", fc=GREY, fs=8.8)
        arrow(ax, (1.5 + i * 3.0, 6.9), (1.5 + i * 3.0, 5.6), style="<|-|>")
    box(ax, 0.2, 4.0, 11.6, 1.6, "消息总线 + 检测中间件\n每个输出先检测处置，再把处置后的内容交给接收方", fc=BLUE, ec=C[0], fs=9.2)
    for i, n in enumerate(["共享记忆", "工具", "检索源", "日志汇点"]):
        box(ax, 0.2 + i * 3.0, 1.6, 2.6, 1.2, n, fc="white", ec=INK2, fs=9)
        arrow(ax, (1.5 + i * 3.0, 4.0), (1.5 + i * 3.0, 2.8))
    ax.text(6.0, 0.65, "泄露用“已知答案”判定：数据主体档案中的值逐字出现在\n送达内容中，且该类别对观察者不被允许", fontsize=8.3, color=INK2, ha="center", va="center", linespacing=1.4)
    fig.tight_layout()
    save(fig, "fig5-1_bus.png")


if __name__ == "__main__":
    fig_roadmap()
    fig_inference_example()
    fig_disposition()
    fig_generation()
    fig_bus()
