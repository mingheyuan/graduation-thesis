"""协调器：按"实体抽取 → 关系抽取 → 知识融合 → 知识审核"的流程调度四个智能体。"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from pydantic import BaseModel, Field

from ..agents.audit import AuditAgent, FactLookup
from ..agents.extract import EntityAgent, RelationAgent, SingleAgent
from ..agents.fusion import FusionAgent, GraphLookup
from ..kg.models import Entity, FusedEntity, FusedTriple, KGSchema
from ..llm.client import LLMClient
from .blackboard import COORDINATOR, ENTITY_AGENT, SINGLE_AGENT, AgentMessage, Blackboard, BuildOptions
from .chunker import Chunk, chunk_text


class BuildResult(BaseModel):
    nodes: list[FusedEntity]
    triples: list[FusedTriple]
    chunk_entities: dict[int, list[Entity]]
    chunks: list[str]
    messages: list[AgentMessage]
    stats: dict = Field(default_factory=dict)
    elapsed: float = 0.0

    def accepted(self) -> list[FusedTriple]:
        return [t for t in self.triples if t.status in ("accepted", "unreviewed")]

    def mention_entities(self) -> list[Entity]:
        """提及级实体（各文本块实体的并集），用于句子级评测。"""
        return [e for cid in sorted(self.chunk_entities) for e in self.chunk_entities[cid]]


class Coordinator:
    def __init__(
        self,
        llm: LLMClient,
        graph: GraphLookup | None = None,
        facts: FactLookup | None = None,
    ):
        self.llm = llm
        self.entity_agent = EntityAgent(llm)
        self.relation_agent = RelationAgent(llm)
        self.single_agent = SingleAgent(llm)
        self.fusion_agent = FusionAgent(llm, graph)
        self.audit_agent = AuditAgent(llm, self.relation_agent, facts)

    def build(
        self,
        text: str,
        schema: KGSchema,
        options: BuildOptions | None = None,
        on_message: Callable[[AgentMessage], None] | None = None,
        max_chunk_chars: int = 800,
        chunks: list[str] | None = None,
    ) -> BuildResult:
        """对一篇文本运行完整流水线。chunks 给定时不再自动切分（评测时一句/一篇即一块）。"""
        options = options or BuildOptions()
        started = time.time()
        chunk_list = (
            [Chunk(i, c) for i, c in enumerate(chunks)] if chunks is not None else chunk_text(text, max_chunk_chars)
        )
        bb = Blackboard(text=text, schema=schema, options=options, chunks=chunk_list, on_message=on_message)
        first = SINGLE_AGENT if options.mode == "single" else ENTITY_AGENT
        bb.post(COORDINATOR, first, "task", f"开始构建：文本共 {len(text)} 字，切分为 {len(chunk_list)} 个文本块",
                {"options": options.model_dump()})

        # 阶段一、二：逐块抽取（块之间并行，块内先实体后关系）
        def extract(chunk: Chunk) -> None:
            if options.mode == "single":
                self.single_agent.run(bb, chunk)
            else:
                self.entity_agent.run(bb, chunk)
                self.relation_agent.run(bb, chunk)

        with ThreadPoolExecutor(max_workers=max(1, options.workers)) as pool:
            list(pool.map(extract, chunk_list))

        # 阶段三：融合。关闭融合时仍调用它完成"按名称精确归并"，但不做同义归并
        self.fusion_agent.run(bb)

        # 阶段四：审核（含向关系抽取智能体的反馈回路）
        if options.mode == "multi" and options.audit:
            self.audit_agent.run(bb)

        bb.stats["chunks"] = len(chunk_list)
        bb.post(COORDINATOR, COORDINATOR, "info",
                f"构建结束：{len(bb.nodes)} 个实体节点，{sum(1 for t in bb.triples if t.status != 'rejected')} 条未被拒绝的三元组")
        return BuildResult(
            nodes=bb.nodes,
            triples=bb.triples,
            chunk_entities=bb.chunk_entities,
            chunks=[c.text for c in chunk_list],
            messages=bb.messages,
            stats=dict(bb.stats),
            elapsed=time.time() - started,
        )
