"""用 matplotlib 绘制三张结构图：图 3-1 系统用例图、图 3-2 业务流程（泳道图）、图 4-2 功能模块图。

这三张图用 Mermaid 自动布局时又高又窄，放进版心后文字太小，因此改为按坐标手工排版。
用法: python thesis/figures/draw_figures.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
plt.rcParams["font.family"] = ["PingFang SC", "Heiti SC", "Arial Unicode MS", "sans-serif"]
INCH_PER_UNIT = 0.381            # 16 个单位约等于 15.5 cm 的版心宽度，图中字号即成品字号
FILL, EDGE, INK = "#f2f2f2", "#555555", "#111111"
LW = 0.9


def canvas(width: float, height: float, y0: float = 0.0):
    fig, ax = plt.subplots(figsize=(width * INCH_PER_UNIT, height * INCH_PER_UNIT))
    ax.set_xlim(0, width)
    ax.set_ylim(y0, y0 + height)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    return fig, ax


def save(fig, name: str) -> None:
    fig.savefig(HERE / name, dpi=300, facecolor="white")
    plt.close(fig)
    print("drawn", name)


def box(ax, x, y, w, h, text, fs=8.5, shape="rect", fill=FILL, bold=False):
    """以 (x, y) 为中心画一个节点。shape: rect / round / diamond / ellipse。"""
    if shape == "diamond":
        patch = Polygon([(x - w / 2, y), (x, y + h / 2), (x + w / 2, y), (x, y - h / 2)], closed=True,
                        facecolor=fill, edgecolor=EDGE, linewidth=LW)
    elif shape == "ellipse":
        patch = Ellipse((x, y), w, h, facecolor=fill, edgecolor=EDGE, linewidth=LW)
    elif shape == "round":
        patch = FancyBboxPatch((x - w / 2 + 0.15, y - h / 2 + 0.15), w - 0.3, h - 0.3, boxstyle="round,pad=0.15",
                               facecolor=fill, edgecolor=EDGE, linewidth=LW)
    else:
        patch = Rectangle((x - w / 2, y - h / 2), w, h, facecolor=fill, edgecolor=EDGE, linewidth=LW)
    ax.add_patch(patch)
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=INK, linespacing=1.35,
            fontweight="bold" if bold else "normal")


def line(ax, pts, dashed=False):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=EDGE, linewidth=LW, linestyle=(0, (4, 3)) if dashed else "-", solid_capstyle="butt")


def arrow(ax, pts, label="", label_at=None, dashed=False, hollow=False, fs=7.5, ha="center", va="center"):
    """沿折线 pts 画箭头，箭头在最后一段的末端。"""
    if len(pts) > 2:
        line(ax, pts[:-1], dashed)
    style = "-|>,head_length=5,head_width=2.4" if not hollow else "-|>,head_length=7,head_width=4"
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle=style, mutation_scale=1, edgecolor=EDGE, linewidth=LW,
                                 linestyle=(0, (4, 3)) if dashed else "-", shrinkA=0, shrinkB=0,
                                 facecolor="white" if hollow else EDGE, zorder=3))
    if label:
        lx, ly = label_at if label_at else ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
        ax.text(lx, ly, label, ha=ha, va=va, fontsize=fs, color=INK,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8})


def actor(ax, x, y, name):
    """UML 参与者小人，(x, y) 为躯干中点。"""
    ax.add_patch(Ellipse((x, y + 0.85), 0.5, 0.5, facecolor="white", edgecolor=EDGE, linewidth=LW))
    line(ax, [(x, y + 0.6), (x, y - 0.25)])
    line(ax, [(x - 0.5, y + 0.3), (x + 0.5, y + 0.3)])
    line(ax, [(x, y - 0.25), (x - 0.4, y - 0.95)])
    line(ax, [(x, y - 0.25), (x + 0.4, y - 0.95)])
    ax.text(x, y - 1.3, name, ha="center", va="center", fontsize=9, color=INK)


# ---------------------------------------------------------------------------
def usecase() -> None:
    fig, ax = canvas(16, 10.4)
    ax.add_patch(Rectangle((3.2, 1.3), 9.6, 8.8, facecolor="white", edgecolor=EDGE, linewidth=LW))
    ax.text(8.0, 9.7, "知识图谱自动构建系统", ha="center", va="center", fontsize=9.5, color=INK, fontweight="bold")
    ux, ax_ = 1.3, 14.7
    actor(ax, ux, 5.6, "普通用户")
    actor(ax, ax_, 5.6, "管理员")
    user_cases = ["登录", "提交文本构建图谱", "查看构建过程与任务记录", "浏览图谱可视化", "检索实体、关系与路径", "自然语言问答"]
    admin_cases = ["维护实体与关系", "人工复核待审三元组", "管理 Schema", "管理用户与系统配置"]
    for i, name in enumerate(user_cases):
        y = 8.75 - i * 1.3
        box(ax, 5.6, y, 4.1, 0.9, name, shape="ellipse", fill="white")
        line(ax, [(ux + 0.6, 5.75), (5.6 - 2.05, y)])
    for i, name in enumerate(admin_cases):
        y = 8.1 - i * 1.6
        box(ax, 10.4, y, 4.1, 0.9, name, shape="ellipse", fill="white")
        line(ax, [(ax_ - 0.6, 5.75), (10.4 + 2.05, y)])
    # 泛化：管理员是一种普通用户
    arrow(ax, [(ax_, 4.0), (ax_, 0.55), (ux, 0.55), (ux, 4.0)], hollow=True)
    ax.text(8.0, 0.55, "泛化：管理员具有普通用户的全部权限", ha="center", va="center", fontsize=8, color=INK,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 2})
    save(fig, "fig3-1-usecase.png")


# ---------------------------------------------------------------------------
def flow() -> None:
    fig, ax = canvas(16, 11.75, y0=-0.35)
    lanes = [("用户", 0.1, 4.7), ("系统", 4.7, 11.7), ("管理员", 11.7, 15.9)]
    top, bottom, head = 11.3, -0.25, 0.7
    for name, x0, x1 in lanes:
        ax.add_patch(Rectangle((x0, bottom), x1 - x0, top - bottom, facecolor="white", edgecolor=EDGE, linewidth=LW))
        ax.add_patch(Rectangle((x0, top - head), x1 - x0, head, facecolor=FILL, edgecolor=EDGE, linewidth=LW))
        ax.text((x0 + x1) / 2, top - head / 2, name, ha="center", va="center", fontsize=9.5, color=INK, fontweight="bold")
    U, S, M = 2.4, 8.2, 13.8
    # 用户：登录、提交
    ax.add_patch(Ellipse((U, 10.15), 0.34, 0.34, facecolor=INK, edgecolor=INK))
    box(ax, U, 9.3, 2.4, 0.7, "登录")
    box(ax, U, 7.9, 3.9, 1.1, "输入或上传文本\n选择 Schema 与构建选项")
    arrow(ax, [(U, 9.98), (U, 9.65)])
    arrow(ax, [(U, 8.95), (U, 8.45)])
    # 系统：校验、建任务、执行
    box(ax, S, 7.9, 2.6, 1.3, "参数校验", shape="diamond")
    arrow(ax, [(U + 1.95, 8.1), (S - 0.9, 8.1)])
    arrow(ax, [(S - 0.9, 7.7), (U + 1.95, 7.7)], label="不通过，提示错误", label_at=(5.95, 7.42))
    box(ax, S, 6.35, 3.4, 1.0, "创建构建任务\n返回任务编号")
    arrow(ax, [(S, 7.25), (S, 6.85)], label="通过", label_at=(S + 0.5, 7.05))
    box(ax, S, 4.95, 4.2, 1.0, "后台执行多智能体流水线\n逐条保存智能体消息")
    arrow(ax, [(S, 5.85), (S, 5.45)])
    box(ax, U, 4.95, 3.3, 1.0, "实时查看四个\n智能体的协同过程")
    arrow(ax, [(S - 2.1, 4.95), (U + 1.65, 4.95)], label="推送消息", label_at=(5.15, 5.2), dashed=True)
    box(ax, S, 3.45, 2.8, 1.2, "执行成功？", shape="diamond")
    arrow(ax, [(S, 4.45), (S, 4.05)])
    # 失败分支
    box(ax, 6.35, 1.75, 2.9, 1.0, "记录错误原因\n任务置为失败")
    arrow(ax, [(S - 1.4, 3.45), (6.35, 3.45), (6.35, 2.25)], label="否", label_at=(6.35, 2.9))
    box(ax, U, 1.75, 3.0, 0.7, "查看失败原因")
    arrow(ax, [(6.35 - 1.45, 1.75), (U + 1.5, 1.75)])
    # 成功分支
    box(ax, 9.85, 1.75, 3.4, 1.4, "通过的写入图谱\n待复核的进入审核队列\n拒绝的只保留审核记录")
    arrow(ax, [(S + 1.4, 3.45), (9.85, 3.45), (9.85, 2.45)], label="是", label_at=(9.85, 2.95))
    box(ax, M, 1.75, 3.5, 1.4, "有待复核的条目时：\n在审核中心逐条\n通过或驳回")
    arrow(ax, [(9.85 + 1.7, 1.75), (M - 1.75, 1.75)])
    box(ax, U, 0.45, 3.0, 1.0, "查看结果摘要\n浏览与查询图谱")
    arrow(ax, [(9.85, 1.05), (9.85, 0.45), (U + 1.5, 0.45)])
    line(ax, [(M, 1.05), (M, 0.45), (9.85, 0.45)])
    save(fig, "fig3-2-flow.png")


# ---------------------------------------------------------------------------
def modules() -> None:
    fig, ax = canvas(16, 7.6, y0=0.6)
    groups = [
        ("图谱构建", ["文本输入与文件上传", "Schema 与构建选项", "多智能体协同抽取", "过程实时展示", "任务记录"]),
        ("图谱可视化", ["图谱渲染与布局", "类型筛选与实体定位", "详情查看与邻居展开", "导出图片"]),
        ("图谱查询", ["实体检索与邻域", "三元组查询", "最短路径", "自然语言问答"]),
        ("图谱管理", ["实体增删改与合并", "关系增删改", "人工审核", "Schema 管理", "数据导出"]),
        ("系统管理", ["登录认证", "用户管理", "运行配置查看", "模型连通性测试"]),
    ]
    box(ax, 8.0, 7.6, 7.2, 0.8, "多智能体知识图谱自动构建系统", fs=9.5, bold=True)
    bus = 6.75
    line(ax, [(8.0, 7.2), (8.0, bus)])
    xs = [1.65 + i * 3.175 for i in range(5)]
    line(ax, [(xs[0], bus), (xs[-1], bus)])
    for x, (name, items) in zip(xs, groups):
        line(ax, [(x, bus), (x, 6.35)])
        box(ax, x, 6.0, 2.6, 0.7, name, fs=9, bold=True)
        trunk = x - 1.3
        for j, item in enumerate(items):
            y = 4.95 - j * 0.95
            box(ax, x + 0.2, y, 2.75, 0.66, item, fs=7.5, fill="white")
            line(ax, [(trunk, y), (x + 0.2 - 1.375, y)])
        line(ax, [(trunk, 5.65), (trunk, 4.95 - (len(items) - 1) * 0.95)])
    save(fig, "fig4-2-modules.png")


if __name__ == "__main__":
    usecase()
    flow()
    modules()
