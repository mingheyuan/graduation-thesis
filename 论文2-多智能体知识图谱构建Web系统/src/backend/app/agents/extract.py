"""实体抽取智能体、关系抽取智能体，以及作为对照的单智能体基线。"""
from __future__ import annotations

from ..kg.models import Entity, KGSchema, Triple, clean_name, norm_key, text_contains
from ..llm.client import LLMClient
from ..pipeline.blackboard import (
    AUDIT_AGENT,
    ENTITY_AGENT,
    FUSION_AGENT,
    RELATION_AGENT,
    SINGLE_AGENT,
    Blackboard,
)
from ..pipeline.chunker import Chunk
from . import prompts


# ---------------------------------------------------------------------------
# 输出解析与校验（与大模型无关的纯函数，便于单元测试）
# ---------------------------------------------------------------------------
def parse_entities(raw: list, schema: KGSchema, text: str) -> tuple[list[Entity], int]:
    """校验模型输出的实体：名称须出现在原文、类型须在 Schema 内。返回 (实体, 丢弃数)。"""
    type_map = {t.lower(): t for t in schema.entity_type_names()}
    seen: set[tuple[str, str]] = set()
    out: list[Entity] = []
    dropped = 0
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            dropped += 1
            continue
        name = clean_name(item.get("name") or "")
        etype = type_map.get(str(item.get("type") or "").strip().lower(), "")
        if not name or not etype or not text_contains(text, name):
            dropped += 1
            continue
        key = (norm_key(name), etype)
        if key in seen:
            continue
        seen.add(key)
        out.append(Entity(name=name, type=etype))
    return out, dropped


def parse_triples(raw: list, schema: KGSchema) -> tuple[list[Triple], int]:
    """校验模型输出的三元组：字段齐全、关系名在 Schema 内、去重。返回 (三元组, 丢弃数)。"""
    rel_map = {r.name.lower(): r.name for r in schema.relation_types}
    seen: set[tuple[str, str, str]] = set()
    out: list[Triple] = []
    dropped = 0
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            dropped += 1
            continue
        head = clean_name(item.get("head") or "")
        tail = clean_name(item.get("tail") or "")
        rel = rel_map.get(str(item.get("relation") or "").strip().lower(), "")
        if not head or not tail or not rel:
            dropped += 1
            continue
        key = (norm_key(head), rel, norm_key(tail))
        if key in seen:
            continue
        seen.add(key)
        out.append(Triple(head=head, relation=rel, tail=tail, evidence=str(item.get("evidence") or "")[:300]))
    return out, dropped


def infer_type(schema: KGSchema, name: str, triples: list[Triple]) -> str:
    """实体未带类型时，按它在三元组中的位置从关系的类型约束推断。"""
    key = norm_key(name)
    for t in triples:
        rel = schema.relation(t.relation)
        if rel is None:
            continue
        if norm_key(t.head) == key and len(rel.domain) == 1:
            return rel.domain[0]
        if norm_key(t.tail) == key and len(rel.range) == 1:
            return rel.range[0]
    return ""


def complete_entities(
    schema: KGSchema, text: str, entities: list[Entity], triples: list[Triple], declared: list[Entity]
) -> list[Entity]:
    """找出三元组中用到、但实体列表里没有的实体（须出现在原文），返回需要补充的实体。"""
    known = {norm_key(e.name) for e in entities}
    declared_type = {norm_key(e.name): e.type for e in declared}
    added: list[Entity] = []
    for t in triples:
        for name in (t.head, t.tail):
            key = norm_key(name)
            if key in known or not text_contains(text, name):
                continue
            known.add(key)
            added.append(Entity(name=name, type=declared_type.get(key) or infer_type(schema, name, triples)))
    return added


# ---------------------------------------------------------------------------
# 智能体
# ---------------------------------------------------------------------------
class EntityAgent:
    name = ENTITY_AGENT

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run(self, bb: Blackboard, chunk: Chunk) -> list[Entity]:
        data, _ = self.llm.chat_json(prompts.entity_messages(bb.schema, chunk.text))
        entities, dropped = parse_entities(data.get("entities", []), bb.schema, chunk.text)
        bb.chunk_entities[chunk.id] = entities
        bb.bump("entity_dropped", dropped)
        bb.post(
            self.name,
            RELATION_AGENT,
            "result",
            f"文本块 {chunk.id + 1}：抽取到 {len(entities)} 个实体" + (f"，丢弃 {dropped} 个不合规输出" if dropped else ""),
            {"entities": [e.model_dump() for e in entities]},
            chunk.id,
        )
        return entities


class RelationAgent:
    name = RELATION_AGENT

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run(self, bb: Blackboard, chunk: Chunk) -> list[Triple]:
        entities = bb.chunk_entities.get(chunk.id, [])
        data, _ = self.llm.chat_json(prompts.relation_messages(bb.schema, chunk.text, entities))
        triples, dropped = parse_triples(data.get("triples", []), bb.schema)
        bb.bump("triple_dropped", dropped)
        self._feedback_entities(bb, chunk, entities, triples, data.get("new_entities", []))
        bb.chunk_triples[chunk.id] = triples
        bb.post(
            self.name,
            FUSION_AGENT if bb.options.fusion else AUDIT_AGENT,
            "result",
            f"文本块 {chunk.id + 1}：抽取到 {len(triples)} 个三元组",
            {"triples": [t.model_dump() for t in triples]},
            chunk.id,
        )
        return triples

    def _feedback_entities(
        self, bb: Blackboard, chunk: Chunk, entities: list[Entity], triples: list[Triple], raw_new: list
    ) -> None:
        """关系抽取时发现上游遗漏的实体 → 反馈给实体抽取智能体并补入实体列表。"""
        declared, _ = parse_entities(raw_new, bb.schema, chunk.text)
        added = complete_entities(bb.schema, chunk.text, entities, triples, declared)
        if added:
            entities.extend(added)
            bb.chunk_entities[chunk.id] = entities
            bb.bump("entity_feedback", len(added))
            bb.post(
                self.name,
                ENTITY_AGENT,
                "feedback",
                f"文本块 {chunk.id + 1}：补充 {len(added)} 个被遗漏的实体：" + "、".join(e.name for e in added),
                {"entities": [e.model_dump() for e in added]},
                chunk.id,
            )

    def supplement(self, bb: Blackboard, chunk: Chunk, suggestions: list[dict]) -> list[Triple]:
        """响应审核智能体的"疑似遗漏"反馈：复核后返回确认成立的补充三元组。"""
        entities = bb.chunk_entities.get(chunk.id, [])
        previous = bb.chunk_triples.get(chunk.id, [])
        data, _ = self.llm.chat_json(
            prompts.supplement_messages(bb.schema, chunk.text, entities, previous, suggestions)
        )
        triples, _ = parse_triples(data.get("triples", []), bb.schema)
        have = {(norm_key(t.head), t.relation, norm_key(t.tail)) for t in previous}
        confirmed = [
            t
            for t in triples
            if (norm_key(t.head), t.relation, norm_key(t.tail)) not in have
            and text_contains(chunk.text, t.head)
            and text_contains(chunk.text, t.tail)
            and norm_key(t.head) != norm_key(t.tail)
        ]
        if confirmed:
            self._feedback_entities(bb, chunk, entities, confirmed, [])
            bb.chunk_triples[chunk.id] = previous + confirmed
        bb.post(
            self.name,
            AUDIT_AGENT,
            "result",
            f"文本块 {chunk.id + 1}：复核 {len(suggestions)} 条疑似遗漏，确认补充 {len(confirmed)} 条",
            {"triples": [t.model_dump() for t in confirmed]},
            chunk.id,
        )
        return confirmed


class SingleAgent:
    """基线：一次调用同时输出实体和三元组，没有分工、融合与审核。"""

    name = SINGLE_AGENT

    def __init__(self, llm: LLMClient):
        self.llm = llm

    def run(self, bb: Blackboard, chunk: Chunk) -> None:
        data, resp = self.llm.chat_json(prompts.single_messages(bb.schema, chunk.text))
        if bb.options.self_check:
            # 对照组：同一个智能体自检一遍，调用次数与"实体 + 关系"两个智能体相同
            checked, _ = self.llm.chat_json(prompts.single_selfcheck_messages(bb.schema, chunk.text, resp.content))
            if checked:
                data = checked
        entities, e_drop = parse_entities(data.get("entities", []), bb.schema, chunk.text)
        triples, t_drop = parse_triples(data.get("triples", []), bb.schema)
        entities.extend(complete_entities(bb.schema, chunk.text, entities, triples, []))
        bb.chunk_entities[chunk.id] = entities
        bb.chunk_triples[chunk.id] = triples
        bb.bump("entity_dropped", e_drop)
        bb.bump("triple_dropped", t_drop)
        bb.post(
            self.name,
            "coordinator",
            "result",
            f"文本块 {chunk.id + 1}：抽取到 {len(entities)} 个实体、{len(triples)} 个三元组",
            {"entities": [e.model_dump() for e in entities], "triples": [t.model_dump() for t in triples]},
            chunk.id,
        )
