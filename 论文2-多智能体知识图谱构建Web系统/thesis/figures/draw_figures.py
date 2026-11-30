"""用 matplotlib 按坐标绘制论文中的全部结构图：
技术路线、系统用例、业务流程（泳道图）、总体架构、功能模块、三元组状态流转、业务数据库 E-R 图、
构建任务时序、智能体协作时序、知识融合流程、知识审核流程。

图是手工排版的：画布宽 16 个单位，对应版心宽度，图中字号即成品字号（7.5 至 9.5 磅）。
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
    admin_cases = ["维护实体与关系", "人工复核三元组", "管理 Schema", "管理用户与系统配置"]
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
    box(ax, 9.85, 1.75, 3.4, 1.4, "通过的写入图谱\n待复核的进入复核队列\n拒绝的只保留审核记录")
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


# ---------------------------------------------------------------------------
def layer(ax, x0, y0, x1, y1, title):
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor="white", edgecolor=EDGE, linewidth=LW))
    ax.text(x0 + 0.25, y1 - 0.32, title, ha="left", va="center", fontsize=8.5, color=INK, fontweight="bold")


def architecture() -> None:
    fig, ax = canvas(16, 11.15)
    L, R = 0.2, 13.5                                  # 各层的左右边界；右侧留出一条通道画跨层的箭头
    # 表现层
    layer(ax, L, 9.35, R, 10.95, "表现层：Vue 3 单页应用")
    for i, name in enumerate(["图谱构建", "图谱可视化", "图谱查询", "知识管理", "审核中心"]):
        box(ax, 1.75 + i * 2.55, 9.9, 2.1, 0.7, name)
    # 服务层
    layer(ax, L, 6.85, R, 8.45, "服务层：FastAPI")
    for i, name in enumerate(["接口与进度推送", "认证鉴权", "构建任务服务", "图谱查询与问答"]):
        box(ax, 2.0 + i * 3.25, 7.4, 2.75, 0.7, name)
    # 智能体层：智能体、黑板、模型客户端自上而下排三行
    layer(ax, L, 2.55, R, 5.95, "智能体层")
    names = ["协调器", "实体抽取\n智能体", "关系抽取\n智能体", "知识融合\n智能体", "知识审核\n智能体"]
    xs = [1.4 + i * 2.72 for i in range(5)]
    for x, name in zip(xs, names):
        box(ax, x, 4.8, 1.9, 0.95, name)
    for a, b in zip(xs, xs[1:]):
        arrow(ax, [(a + 0.95, 4.8), (b - 0.95, 4.8)])
    box(ax, 6.85, 3.75, 12.5, 0.55, "黑板：任务的共享数据与智能体消息日志")
    box(ax, 6.85, 3.05, 12.5, 0.55, "大语言模型客户端：统一的调用接口、JSON 解析、缓存与重试")
    for x in xs:
        line(ax, [(x, 4.325), (x, 4.025)], dashed=True)
    # 数据层
    layer(ax, L, 0.2, R, 1.75, "数据层与外部服务")
    box(ax, 2.2, 0.72, 2.9, 0.7, "Neo4j 图数据库")
    box(ax, 5.6, 0.72, 3.1, 0.7, "SQLite 业务数据库")
    box(ax, 10.3, 0.72, 5.2, 0.7, "大语言模型服务（OpenAI 兼容接口）", fs=8)
    # 层间箭头
    arrow(ax, [(6.85, 9.35), (6.85, 8.45)], label="HTTP / JSON，SSE", label_at=(8.25, 8.9))
    arrow(ax, [(6.85, 8.45), (6.85, 9.35)])
    arrow(ax, [(6.85, 6.85), (6.85, 5.95)], label="提交构建任务，读取消息与结果", label_at=(9.05, 6.4))
    arrow(ax, [(2.2, 2.55), (2.2, 1.75)], label="查询已有知识，写入图谱", label_at=(4.0, 2.15))
    arrow(ax, [(10.3, 2.55), (10.3, 1.75)], label="调用模型", label_at=(11.05, 2.15))
    arrow(ax, [(R, 7.65), (14.6, 7.65), (14.6, 0.95), (R, 0.95)], label="图查询\n业务数据\n读写", label_at=(14.95, 4.3))
    save(fig, "fig4-1-architecture.png")


# ---------------------------------------------------------------------------
def states() -> None:
    fig, ax = canvas(16, 7.6)
    ax.add_patch(Ellipse((0.5, 3.9), 0.32, 0.32, facecolor=INK, edgecolor=INK))
    box(ax, 3.1, 3.9, 1.7, 0.8, "未审核", shape="round")
    box(ax, 9.2, 6.3, 1.7, 0.8, "通过", shape="round")
    box(ax, 9.2, 3.9, 1.7, 0.8, "待复核", shape="round")
    box(ax, 9.2, 1.1, 1.7, 0.8, "拒绝", shape="round")
    box(ax, 14.0, 6.3, 3.7, 0.9, "写入图数据库\n（状态为 accepted）", fs=8, fill="white")
    box(ax, 14.0, 3.9, 3.7, 0.9, "写入图数据库（pending）\n进入人工复核队列", fs=8, fill="white")
    box(ax, 14.0, 1.1, 3.7, 0.9, "不入库（已入库的删除）\n只保留审核记录", fs=8, fill="white")
    arrow(ax, [(0.66, 3.9), (2.25, 3.9)], label="抽取与融合", label_at=(1.45, 4.15))
    # 未审核 -> 三种结论
    arrow(ax, [(3.6, 4.3), (8.35, 6.15)], label="大语言模型判为成立且置信度达标\n修正合法；关闭审核时直接通过", label_at=(5.35, 5.75))
    arrow(ax, [(3.95, 3.9), (8.35, 3.9)], label="置信度低；模型未给出结论\n仅规则校验时类型约束不符", label_at=(6.15, 3.9))
    arrow(ax, [(3.6, 3.5), (8.35, 1.25)], label="违反硬规则；大语言模型判为不成立\n修正不合法", label_at=(5.35, 2.05))
    # 反馈补充的三元组直接通过
    arrow(ax, [(0.5, 4.06), (0.5, 7.15), (9.2, 7.15), (9.2, 6.7)],
          label="反馈补充：审核智能体提出遗漏、关系抽取智能体确认成立", label_at=(4.85, 7.15))
    # 通过 <-> 待复核 -> 拒绝
    arrow(ax, [(8.9, 5.9), (8.9, 4.3)], label="函数型关系\n取值冲突", label_at=(8.0, 5.1))
    arrow(ax, [(9.5, 4.3), (9.5, 5.9)], label="管理员通过", label_at=(10.4, 5.1))
    arrow(ax, [(9.2, 3.5), (9.2, 1.5)], label="管理员驳回", label_at=(10.1, 2.5))
    arrow(ax, [(10.05, 6.3), (12.15, 6.3)])
    arrow(ax, [(10.05, 3.9), (12.15, 3.9)])
    arrow(ax, [(10.05, 1.1), (12.15, 1.1)])
    save(fig, "fig4-3-states.png")


# ---------------------------------------------------------------------------
def fusion_flow() -> None:
    fig, ax = canvas(16, 6.5)
    y1, y2, y3 = 5.7, 3.55, 1.2
    box(ax, 1.75, y1, 2.9, 1.0, "各文本块的\n实体提及与三元组")
    box(ax, 5.5, y1, 3.2, 1.0, "名称规范化\n按规范化键精确归并")
    box(ax, 9.4, y1, 3.2, 1.0, "从图数据库取出\n名称相近的已有实体")
    box(ax, 13.7, y1, 4.0, 1.0, "生成候选对：包含、首字母\n缩写、简称、高相似度", fs=8)
    arrow(ax, [(3.2, y1), (3.9, y1)])
    arrow(ax, [(7.1, y1), (7.8, y1)])
    arrow(ax, [(11.0, y1), (11.7, y1)])
    box(ax, 13.7, y2, 2.9, 1.3, "候选对的类型", shape="diamond")
    arrow(ax, [(13.7, y1 - 0.5), (13.7, y2 + 0.65)])
    box(ax, 9.2, y2, 3.6, 1.0, "大语言模型结合上下文\n判定是否为同一实体")
    arrow(ax, [(12.25, y2), (11.0, y2)], label="其余候选", label_at=(11.62, y2 + 0.28))
    box(ax, 9.2, y3, 4.5, 1.0, "并查集合并\n选规范名，其余写法记为别名")
    arrow(ax, [(9.2, y2 - 0.5), (9.2, y3 + 0.5)], label="是", label_at=(9.5, 2.4))
    arrow(ax, [(13.7, y2 - 0.65), (13.7, y3), (11.45, y3)], label="首字母缩写，或与库中\n名称完全相同：直接合并", label_at=(13.7, 2.0), fs=7.5)
    box(ax, 4.95, y3, 3.2, 1.0, "三元组头尾映射到\n实体节点并去重")
    arrow(ax, [(6.95, y3), (6.55, y3)])
    arrow(ax, [(7.4, y2), (4.95, y2), (4.95, y3 + 0.5)], label="否：保持独立", label_at=(6.1, y2 + 0.28))
    box(ax, 1.6, y3, 2.8, 1.0, "融合后的\n实体节点与三元组")
    arrow(ax, [(3.35, y3), (3.0, y3)])
    save(fig, "fig5-2-fusion.png")


# ---------------------------------------------------------------------------
def audit_flow() -> None:
    fig, ax = canvas(16, 10.15, y0=0.6)
    y1, y2, y3, y4 = 9.0, 5.9, 3.55, 1.4
    ax.text(0.2, 10.4, "硬规则：关系在 Schema 内，头尾实体不同，头尾实体都出现在原文中", ha="left", va="center",
            fontsize=7.5, color=INK)
    box(ax, 1.3, y1, 2.2, 1.0, "融合后的\n候选三元组")
    box(ax, 4.3, y1, 2.6, 1.3, "满足硬规则？", shape="diamond", fs=8)
    box(ax, 7.7, y1, 2.6, 1.0, "类型约束检查\n不符者附加提示")
    box(ax, 11.2, y1, 2.9, 1.0, "大语言模型\n对照原文逐条核验")
    arrow(ax, [(2.4, y1), (3.0, y1)])
    arrow(ax, [(5.6, y1), (6.4, y1)], label="是", label_at=(6.0, y1 + 0.28))
    arrow(ax, [(9.0, y1), (9.75, y1)])
    # 第二行：四种去向
    box(ax, 4.3, y2, 1.7, 0.8, "拒绝", shape="round")
    box(ax, 7.7, y2, 3.5, 1.5, "修正结果合法\n且不重复？", shape="diamond", fs=8)
    box(ax, 11.2, y2, 1.7, 0.8, "通过", shape="round")
    box(ax, 14.2, y2, 2.7, 1.0, "关系抽取智能体\n确认疑似遗漏")
    arrow(ax, [(4.3, y1 - 0.65), (4.3, y2 + 0.4)], label="否", label_at=(4.6, 7.4))
    arrow(ax, [(10.1, y1 - 0.5), (5.0, y2 + 0.4)], label="reject", label_at=(6.9, 7.3))
    arrow(ax, [(10.7, y1 - 0.5), (8.0, y2 + 0.62)], label="revise", label_at=(9.35, 7.5))
    arrow(ax, [(11.2, y1 - 0.5), (11.2, y2 + 0.4)], label="accept 且\n置信度达标", label_at=(11.2, 7.45))
    arrow(ax, [(12.2, y1 - 0.5), (14.0, y2 + 0.5)], label="疑似遗漏", label_at=(13.5, 7.5), dashed=True)
    arrow(ax, [(5.95, y2), (5.15, y2)], label="否", label_at=(5.55, y2 + 0.28))
    arrow(ax, [(9.45, y2), (10.35, y2)], label="是", label_at=(9.9, y2 + 0.28))
    arrow(ax, [(12.85, y2), (12.05, y2)], label="确认\n成立", label_at=(12.45, y2 + 0.45), dashed=True)
    # 第三、四行：冲突检测与入库
    box(ax, 11.2, y3, 3.0, 1.5, "函数型关系\n取值冲突？", shape="diamond", fs=8)
    box(ax, 14.2, y3, 2.2, 0.8, "待人工复核", shape="round")
    arrow(ax, [(11.2, y2 - 0.4), (11.2, y3 + 0.75)])
    arrow(ax, [(12.7, y3), (13.1, y3)], label="是", label_at=(12.85, y3 + 0.42))
    arrow(ax, [(12.65, y1), (15.8, y1), (15.8, y3), (15.3, y3)],
          label="accept 但置信度低，\n或模型没有给出结论", label_at=(14.25, y1 + 0.5))
    box(ax, 11.2, y4, 2.6, 0.8, "写入图数据库")
    box(ax, 14.2, y4, 2.6, 0.8, "人工复核队列")
    arrow(ax, [(11.2, y3 - 0.75), (11.2, y4 + 0.4)], label="否", label_at=(11.5, 2.3))
    arrow(ax, [(14.2, y3 - 0.4), (14.2, y4 + 0.4)])
    box(ax, 4.3, y3, 2.5, 0.95, "不入库\n只保留审核记录", fs=8, fill="white")
    arrow(ax, [(4.3, y2 - 0.4), (4.3, y3 + 0.475)])
    save(fig, "fig5-3-audit.png")


# ---------------------------------------------------------------------------
def box2(ax, x, y, w, h, title, detail, fill=FILL):
    """两行的节点：第一行是加粗的名称，第二行是小一号的说明。"""
    ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, facecolor=fill, edgecolor=EDGE, linewidth=LW))
    ax.text(x, y + 0.21, title, ha="center", va="center", fontsize=8.5, color=INK, fontweight="bold")
    ax.text(x, y - 0.24, detail, ha="center", va="center", fontsize=7.5, color=INK)


def roadmap() -> None:
    fig, ax = canvas(16, 10.3, y0=0.1)
    box2(ax, 8.0, 9.7, 10.4, 1.1, "文献调研与需求分析", "大语言模型信息抽取 · 知识融合 · 质量校验 · 多智能体系统")
    box2(ax, 8.0, 8.1, 10.4, 1.1, "总体设计", "系统架构 · 图谱 Schema · 智能体交互协议")
    arrow(ax, [(8.0, 9.15), (8.0, 8.65)])
    xs = [2.15, 6.05, 9.95, 13.85]
    line(ax, [(8.0, 7.55), (8.0, 7.25)])
    line(ax, [(xs[0], 7.25), (xs[-1], 7.25)])
    line(ax, [(xs[0], 5.85), (xs[-1], 5.85)])
    for x, name in zip(xs, ["实体抽取智能体", "关系抽取智能体", "知识融合智能体", "知识审核智能体"]):
        box(ax, x, 6.55, 3.3, 0.8, name, bold=True)
        arrow(ax, [(x, 7.25), (x, 6.95)])
        line(ax, [(x, 6.15), (x, 5.85)])
    box2(ax, 8.0, 5.0, 10.4, 1.1, "协同机制", "黑板 · 消息协议 · 协调器 · 协作回路")
    arrow(ax, [(8.0, 5.85), (8.0, 5.55)])
    box2(ax, 4.3, 3.4, 7.4, 1.1, "后端服务", "构建任务 · 图数据库 · 查询与管理接口")
    box2(ax, 4.3, 1.9, 7.4, 1.1, "Web 前端", "过程展示 · 可视化 · 查询 · 管理 · 人工审核")
    box2(ax, 12.1, 2.65, 7.0, 1.1, "对比实验", "公开数据集 · P / R / F1 · 与单智能体及消融配置比较")
    arrow(ax, [(4.3, 4.45), (4.3, 3.95)])
    arrow(ax, [(12.1, 4.45), (12.1, 3.2)])
    arrow(ax, [(4.3, 2.85), (4.3, 2.45)])
    box(ax, 8.0, 0.55, 5.0, 0.8, "系统测试与论文撰写", bold=True)
    arrow(ax, [(4.3, 1.35), (4.3, 0.55), (5.5, 0.55)])
    arrow(ax, [(12.1, 2.1), (12.1, 0.55), (10.5, 0.55)])
    save(fig, "fig1-1-roadmap.png")


# ---------------------------------------------------------------------------
ROW = 0.44


def entity(ax, x, top, w, name, fields):
    """画一张数据表：表头是表名，每行是 字段名、类型、主外键标记。返回 (左, 右, 上, 下)。"""
    ax.add_patch(Rectangle((x - w / 2, top - ROW), w, ROW, facecolor=FILL, edgecolor=EDGE, linewidth=LW))
    ax.text(x, top - ROW / 2, name, ha="center", va="center", fontsize=8, color=INK, fontweight="bold")
    bottom = top - ROW * (len(fields) + 1)
    ax.add_patch(Rectangle((x - w / 2, bottom), w, ROW * len(fields), facecolor="white", edgecolor=EDGE, linewidth=LW))
    for i, (field, kind, key) in enumerate(fields):
        y = top - ROW * (i + 1.5)
        ax.text(x - w / 2 + 0.2, y, field, ha="left", va="center", fontsize=8, color=INK)
        ax.text(x + w / 2 - 0.75, y, kind, ha="right", va="center", fontsize=7.5, color="#555555")
        ax.text(x + w / 2 - 0.15, y, key, ha="right", va="center", fontsize=7.5, color=INK)
    return x - w / 2, x + w / 2, top, bottom


def relation(ax, pts, verb, verb_at, one_at, many_at):
    line(ax, pts)
    for text, at in ((verb, verb_at), ("1", one_at), ("N", many_at)):
        ax.text(at[0], at[1], text, ha="center", va="center", fontsize=7.5, color=INK,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8})


def er() -> None:
    fig, ax = canvas(16, 8.6)
    w = 4.3
    users = entity(ax, 2.4, 8.3, w, "users（用户）", [
        ("id", "int", "PK"), ("username", "string", ""), ("password_hash", "string", ""), ("salt", "string", ""),
        ("role", "string", "")])
    schemas = entity(ax, 2.4, 3.0, w, "schemas（图谱 Schema）", [
        ("id", "int", "PK"), ("name", "string", ""), ("content", "json", ""), ("builtin", "bool", "")])
    tasks = entity(ax, 8.0, 6.3, w, "tasks（构建任务）", [
        ("id", "string", "PK"), ("user_id", "int", "FK"), ("schema_id", "int", "FK"), ("options", "json", ""),
        ("status", "string", ""), ("text", "text", ""), ("stats", "json", "")])
    messages = entity(ax, 13.5, 8.3, 4.7, "task_messages（智能体消息）", [
        ("id", "int", "PK"), ("task_id", "string", "FK"), ("seq", "int", ""), ("sender", "string", ""),
        ("receiver", "string", ""), ("type", "string", ""), ("payload", "json", "")])
    audits = entity(ax, 13.5, 4.2, 4.7, "audit_records（审核记录）", [
        ("id", "int", "PK"), ("task_id", "string", "FK"), ("head", "string", ""), ("relation", "string", ""),
        ("tail", "string", ""), ("status", "string", ""), ("confidence", "float", ""), ("decided_by", "string", "")])
    ty = tasks[2] - ROW * 2.5          # tasks.user_id 所在的行
    sy = tasks[2] - ROW * 3.5          # tasks.schema_id 所在的行
    relation(ax, [(users[1], 7.2), (5.2, 7.2), (5.2, ty), (tasks[0], ty)], "提交", (5.2, 6.3), (4.8, 7.42), (5.6, ty + 0.22))
    relation(ax, [(schemas[1], 2.1), (5.2, 2.1), (5.2, sy), (tasks[0], sy)], "使用", (5.2, 3.4), (4.8, 2.32), (5.6, sy - 0.22))
    iy = tasks[2] - ROW * 1.5          # tasks.id 所在的行
    relation(ax, [(tasks[1], iy), (10.8, iy), (10.8, 7.2), (messages[0], 7.2)], "产生", (10.8, 6.55), (10.4, iy + 0.22), (11.2, 7.42))
    relation(ax, [(tasks[1], iy - 0.12), (10.8, iy - 0.12), (10.8, 3.1), (audits[0], 3.1)], "产生", (10.8, 4.3), (10.4, iy - 0.36), (11.2, 3.32))
    save(fig, "fig4-4-er.png")


# ---------------------------------------------------------------------------
def sequence(name, width, parts, steps, step=0.7, fs=7.5):
    """时序图。parts: [(键, 名称, x, 框宽)]；steps 的元素为
    ("msg", 起, 止, 文字[, 虚线])、("self", 键, 文字)、("frame", 标签, 起始步, 结束步, 左, 右, 标签在左上角还是右上角)。"""
    rows = [s for s in steps if s[0] != "frame"]
    height = 1.3 + step * len(rows) + 0.35
    fig, ax = canvas(width, height)
    xs = {k: x for k, _, x, _ in parts}
    top = height - 0.15
    for k, label, x, w in parts:
        ax.plot([x, x], [0.15, top - 0.7], color="#999999", linewidth=0.7, linestyle=(0, (3, 3)), zorder=0)
        box(ax, x, top - 0.35, w, 0.7, label, fs=8)
    ys, y = [], top - 0.7 - 0.25
    for s in rows:
        y -= step
        ys.append(y)
        if s[0] == "msg":
            a, b, text = xs[s[1]], xs[s[2]], s[3]
            dashed = len(s) > 4 and s[4]
            arrow(ax, [(a, y), (b, y)], dashed=dashed)
            ax.text((a + b) / 2, y + 0.25, text, ha="center", va="center", fontsize=fs, color=INK,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.6})
        else:
            ax.text(xs[s[1]], y + 0.08, s[2], ha="center", va="center", fontsize=fs, color=INK, linespacing=1.3,
                    bbox={"facecolor": "white", "edgecolor": EDGE, "linewidth": LW * 0.8, "pad": 2.5})
    for s in steps:
        if s[0] == "frame":
            _, label, first, last, x0, x1, side = s
            y_top, y_bot = ys[first] + 0.52, ys[last] - 0.2
            ax.add_patch(Rectangle((x0, y_bot), x1 - x0, y_top - y_bot, facecolor="none", edgecolor="#777777",
                                   linewidth=0.7, linestyle=(0, (2, 2))))
            ax.text(x0 + 0.1 if side == "left" else x1 - 0.1, y_top - 0.17, label, ha=side, va="center", fontsize=7, color=INK,
                    bbox={"facecolor": FILL, "edgecolor": "#777777", "linewidth": 0.6, "pad": 1.5})
    save(fig, name)


def task_sequence() -> None:
    parts = [("B", "浏览器", 1.0, 1.6), ("A", "接口层", 5.1, 1.6), ("T", "构建任务服务", 7.6, 2.1),
             ("C", "协调器与智能体", 10.5, 2.3), ("D", "SQLite 业务库", 13.0, 2.1), ("G", "Neo4j", 15.1, 1.4)]
    steps = [
        ("msg", "B", "A", "POST /tasks（文本、Schema、选项）"),
        ("msg", "A", "D", "写入任务记录（queued）"),
        ("msg", "A", "T", "提交到后台线程池"),
        ("msg", "A", "B", "返回任务编号", True),
        ("msg", "B", "A", "GET /tasks/{id}/events（SSE）"),
        ("msg", "T", "C", "执行流水线"),
        ("msg", "C", "D", "写入消息表"),
        ("msg", "A", "B", "推送 message 事件", True),
        ("frame", "循环：每产生一条智能体消息", 6, 7, 0.15, 13.6, "left"),
        ("msg", "C", "T", "节点、三元组与审核结论", True),
        ("msg", "T", "G", "实体对齐入库，写入关系"),
        ("msg", "T", "D", "写入审核记录，更新任务状态（done）"),
        ("msg", "A", "B", "推送 done 事件（统计信息）", True),
        ("msg", "B", "A", "GET /tasks/{id}（审核记录）"),
    ]
    sequence("fig4-5-task-sequence.png", 16, parts, steps)


def agent_sequence() -> None:
    parts = [("C", "协调器", 1.0, 1.6), ("E", "实体抽取智能体", 4.1, 2.4), ("R", "关系抽取智能体", 7.5, 2.4),
             ("F", "知识融合智能体", 10.8, 2.4), ("A", "知识审核智能体", 14.0, 2.4)]
    steps = [
        ("msg", "C", "E", "task：处理文本块"),
        ("msg", "E", "R", "result：实体列表"),
        ("msg", "R", "E", "feedback：遗漏的实体（补入列表）", True),
        ("msg", "R", "F", "result：三元组与证据"),
        ("frame", "各文本块并行执行", 0, 3, 0.15, 12.2, "right"),
        ("self", "F", "规范化、生成候选对、判定、合并"),
        ("msg", "F", "A", "result：实体节点与去重后的三元组"),
        ("self", "A", "规则校验：硬规则拒绝，软规则提示"),
        ("self", "A", "大语言模型逐条核验"),
        ("msg", "A", "R", "feedback：疑似遗漏的三元组", True),
        ("msg", "R", "A", "result：确认成立的补充三元组"),
        ("msg", "A", "C", "decision：通过 / 拒绝 / 待人工复核"),
    ]
    sequence("fig5-1-sequence.png", 16.4, parts, steps)


if __name__ == "__main__":
    roadmap()
    usecase()
    flow()
    architecture()
    modules()
    states()
    er()
    task_sequence()
    agent_sequence()
    fusion_flow()
    audit_flow()
