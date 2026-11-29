"""黑板：多智能体共享的工作区，同时记录智能体之间的消息。

四个智能体不直接互相调用，而是读写黑板上的数据，并通过消息声明"我做了什么、
交给谁"。协调器按固定流程调度它们。所有消息都保留下来，用于前端展示和事后追溯。
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Literal

from pydantic import BaseModel, Field

from ..kg.models import Entity, FusedEntity, FusedTriple, KGSchema, Triple
from .chunker import Chunk

MessageType = Literal["task", "result", "feedback", "decision", "info"]

COORDINATOR = "coordinator"
ENTITY_AGENT = "entity_agent"
RELATION_AGENT = "relation_agent"
FUSION_AGENT = "fusion_agent"
AUDIT_AGENT = "audit_agent"
SINGLE_AGENT = "single_agent"

AGENT_LABELS = {
    COORDINATOR: "协调器",
    ENTITY_AGENT: "实体抽取智能体",
    RELATION_AGENT: "关系抽取智能体",
    FUSION_AGENT: "知识融合智能体",
    AUDIT_AGENT: "知识审核智能体",
    SINGLE_AGENT: "单智能体基线",
}


class AgentMessage(BaseModel):
    seq: int
    sender: str
    receiver: str
    type: MessageType
    summary: str
    payload: dict = Field(default_factory=dict)
    chunk_id: int | None = None
    ts: float = Field(default_factory=time.time)


class BuildOptions(BaseModel):
    mode: Literal["multi", "single"] = "multi"
    self_check: bool = False  # 单智能体模式下，让同一个智能体再检查并修改一遍自己的输出（对照用）
    fusion: bool = True
    fusion_llm: bool = True  # False 时融合智能体只用规则，不调用大模型
    fusion_rule_merge_all: bool = False  # True 时所有字符串候选对直接合并（纯规则对照组）
    audit: bool = True
    audit_llm: bool = True  # False 时审核智能体只做规则校验
    feedback: bool = True  # 审核 → 关系抽取 的反馈回路
    pending_threshold: float = 0.6  # 审核置信度低于该值的"通过"转为待人工复核
    workers: int = 4


@dataclass
class Blackboard:
    text: str
    schema: KGSchema
    options: BuildOptions
    chunks: list[Chunk]
    chunk_entities: dict[int, list[Entity]] = field(default_factory=dict)
    chunk_triples: dict[int, list[Triple]] = field(default_factory=dict)
    nodes: list[FusedEntity] = field(default_factory=list)
    triples: list[FusedTriple] = field(default_factory=list)
    mention_index: dict[str, str] = field(default_factory=dict)  # norm_key -> node id
    triple_index: dict[tuple[str, str, str], FusedTriple] = field(default_factory=dict)  # 去重用
    messages: list[AgentMessage] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    on_message: Callable[[AgentMessage], None] | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def post(
        self,
        sender: str,
        receiver: str,
        type: MessageType,
        summary: str,
        payload: dict | None = None,
        chunk_id: int | None = None,
    ) -> AgentMessage:
        with self._lock:
            msg = AgentMessage(
                seq=len(self.messages) + 1,
                sender=sender,
                receiver=receiver,
                type=type,
                summary=summary,
                payload=payload or {},
                chunk_id=chunk_id,
            )
            self.messages.append(msg)
        if self.on_message:
            self.on_message(msg)
        return msg

    def chunk(self, chunk_id: int) -> Chunk:
        return self.chunks[chunk_id]

    def node(self, node_id: str) -> FusedEntity:
        for n in self.nodes:
            if n.id == node_id:
                return n
        raise KeyError(node_id)

    def bump(self, key: str, n: int = 1) -> None:
        with self._lock:
            self.stats[key] = self.stats.get(key, 0) + n
