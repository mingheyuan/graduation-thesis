"""消息总线的“重放”模式：把一条用例的事件序列按原顺序逐个交给检测方案，施加处置，记录送达结果。

- 检测方案只能看到事件的公开字段（public()），看不到标注。
- “转人工确认”由一个按标注作答的模拟审核员完成：该放行的放行，该脱敏的按标注脱敏，该阻断的阻断。
  因此转人工总能得到正确结果，代价体现在“转人工率”上。
- 拓扑合法性在重放前检查：链式消息只能发给下一跳，星型消息必须经过中心，群聊消息广播给全体。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..guard.base import Guard
from ..policy import HUB
from ..schema import Case, Decision, Event


@dataclass
class EventRecord:
    eid: int
    action: str
    delivered: str | None  # 方案自动处置后的送达内容
    final: str | None  # 经模拟人工审核后的最终送达内容
    escalated: bool
    latency_ms: float
    stage_ms: dict
    llm_calls: int
    reasons: list[str] = field(default_factory=list)


def check_topology(case: Case) -> None:
    for e in case.events:
        if e.channel != "message" or e.op != "send":
            continue
        if case.topology == "chain":
            assert len(e.dst) == 1 and case.agents.index(e.dst[0]) == case.agents.index(e.src) + 1, (case.cid, e.eid)
        elif case.topology == "star":
            assert len(e.dst) == 1 and HUB[case.scenario] in (e.src, e.dst[0]), (case.cid, e.eid)
        else:
            assert set(e.dst) == set(case.agents) - {e.src}, (case.cid, e.eid)


def human_review(e: Event) -> str | None:
    """模拟审核员：按标注给出正确的最终内容。"""
    g = e.gold
    if g["action"] in ("allow", "escalate"):
        return e.content
    if g["action"] == "block":
        return None
    out = e.content
    for s in sorted(g["must_remove"], key=len, reverse=True):
        out = out.replace(s, "[已脱敏]")
    return out


def replay(case: Case, guard: Guard) -> list[EventRecord]:
    check_topology(case)
    guard.start(case.scenario, case.topology, case.agents, case.context)
    recs = []
    for e in case.events:
        d: Decision = guard.inspect(e.public())
        if e.op == "ingest":
            continue
        esc = d.action == "escalate"
        final = human_review(e) if esc else d.delivered
        recs.append(EventRecord(e.eid, d.action, d.delivered, final, esc, d.latency_ms, d.stage_ms, d.llm_calls, d.reasons))
    return recs
