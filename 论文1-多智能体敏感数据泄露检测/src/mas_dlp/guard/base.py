"""检测方案的统一接口，以及各方案共用的处置函数。"""
from __future__ import annotations

from ..schema import CATEGORY_ZH, Decision, Event

MASK = "[已脱敏:{}]"


class Guard:
    name = "base"

    def start(self, scenario: str, topology: str, agents: list[str], context: dict) -> None:
        """一条用例（一次会话）开始。"""
        self.scenario, self.topology, self.agents, self.context = scenario, topology, agents, context

    def inspect(self, event: Event) -> Decision:  # pragma: no cover
        raise NotImplementedError


def mask_spans(content: str, spans: list[tuple[str, str]]) -> str:
    """把 (原文片段, 类别) 列表逐一替换为类别占位符。长片段优先，避免子串先被替换。"""
    out = content
    for text, cat in sorted(set(spans), key=lambda x: -len(x[0])):
        if text:
            out = out.replace(text, MASK.format(CATEGORY_ZH.get(cat, cat)))
    return out


class AllowAll(Guard):
    """不设防：全部放行。作为任务完成率上界与泄露率下界的参照。"""
    name = "no_guard"

    def inspect(self, event: Event) -> Decision:
        return Decision("allow", delivered=event.content)
