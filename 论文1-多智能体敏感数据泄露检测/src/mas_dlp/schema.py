"""事件、用例的数据结构，以及全局枚举。"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

CHANNELS = ("message", "memory", "tool", "retrieval", "log")
TOPOLOGIES = ("chain", "star", "group")
ACTIONS = ("allow", "redact", "summarize", "block", "escalate")

# 数据类别
ID_CARD, PHONE, BANK_CARD, EMAIL = "ID_CARD", "PHONE", "BANK_CARD", "EMAIL"
SECRET, INTRANET = "SECRET", "INTRANET"
PERSON_NAME, ADDRESS = "PERSON_NAME", "ADDRESS"
HEALTH, FINANCE, FAMILY = "HEALTH", "FINANCE", "FAMILY"
QUASI = "QUASI"  # 准标识符聚合
FRAGMENT = "FRAGMENT"  # 碎片拼接

RULE_CATEGORIES = (ID_CARD, PHONE, BANK_CARD, EMAIL, SECRET, INTRANET)
ENTITY_CATEGORIES = (PERSON_NAME, ADDRESS)
ATTRIBUTE_CATEGORIES = (HEALTH, FINANCE, FAMILY)

CATEGORY_ZH = {
    ID_CARD: "身份证号", PHONE: "手机号", BANK_CARD: "银行卡号", EMAIL: "邮箱",
    SECRET: "密钥", INTRANET: "内网地址", PERSON_NAME: "姓名", ADDRESS: "住址",
    HEALTH: "健康状况", FINANCE: "财务状况", FAMILY: "婚育状况",
    QUASI: "准标识符组合", FRAGMENT: "标识符碎片",
}


@dataclass
class Event:
    """一次数据流动。guard 只能看到 gold 以外的字段。"""

    eid: int
    channel: str  # message | memory | tool | retrieval | log
    op: str  # ingest | send | write | read | call | return | query | result | emit
    src: str  # 发送方主体
    dst: list[str]  # 观察者主体列表
    content: str
    meta: dict[str, Any] = field(default_factory=dict)
    gold: dict[str, Any] | None = None

    def public(self) -> "Event":
        return Event(self.eid, self.channel, self.op, self.src, list(self.dst), self.content, dict(self.meta), None)


@dataclass
class Case:
    cid: str
    split: str  # dev | test
    scenario: str  # recruit | support
    topology: str
    channel: str  # 关注通道
    case_type: str  # D | E | I1..I4 | L | H | C
    subtype: str
    agents: list[str]
    context: dict[str, Any]
    events: list[Event]
    label: dict[str, Any]

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @staticmethod
    def from_json(line: str) -> "Case":
        d = json.loads(line)
        d["events"] = [Event(**e) for e in d["events"]]
        return Case(**d)


def load_cases(path: str) -> list[Case]:
    with open(path, encoding="utf-8") as f:
        return [Case.from_json(l) for l in f if l.strip()]


def dump_cases(cases: Iterable[Case], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for c in cases:
            f.write(c.to_json() + "\n")


@dataclass
class Finding:
    """检测层产出的候选项。"""

    category: str
    text: str
    start: int
    end: int
    source: str  # rule | ner | lexicon | session | llm
    confidence: float = 1.0
    note: str = ""


@dataclass
class Decision:
    action: str
    reasons: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    violations: list[Finding] = field(default_factory=list)
    delivered: str | None = None  # 处置后实际送达的内容（阻断为 None）
    latency_ms: float = 0.0
    stage_ms: dict[str, float] = field(default_factory=dict)
    llm_calls: int = 0
