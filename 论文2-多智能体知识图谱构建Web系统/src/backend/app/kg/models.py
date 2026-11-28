"""知识图谱 Schema 与抽取结果的数据模型。"""
from __future__ import annotations

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
class EntityType(BaseModel):
    name: str
    description: str = ""


class RelationType(BaseModel):
    name: str
    description: str = ""
    domain: list[str] = Field(default_factory=list)  # 允许的头实体类型，空表示不限
    range: list[str] = Field(default_factory=list)  # 允许的尾实体类型，空表示不限
    symmetric: bool = False
    functional: bool = False  # 同一头实体至多一个尾实体（如"出生日期"）


class ExampleEntity(BaseModel):
    name: str
    type: str


class ExampleTriple(BaseModel):
    head: str
    relation: str
    tail: str


class Example(BaseModel):
    """小样本示例，同一批示例按各智能体的输出格式分别渲染。"""

    text: str
    entities: list[ExampleEntity] = Field(default_factory=list)
    triples: list[ExampleTriple] = Field(default_factory=list)


class KGSchema(BaseModel):
    name: str
    description: str = ""
    language: Literal["zh", "en"] = "zh"
    entity_types: list[EntityType]
    relation_types: list[RelationType]
    examples: list[Example] = Field(default_factory=list)
    guidelines: str = ""  # 针对该 Schema 的补充标注约定，会写进各智能体的提示词

    def entity_type_names(self) -> list[str]:
        return [t.name for t in self.entity_types]

    def relation(self, name: str) -> RelationType | None:
        for r in self.relation_types:
            if r.name == name:
                return r
        return None


# ---------------------------------------------------------------------------
# 抽取结果
# ---------------------------------------------------------------------------
class Entity(BaseModel):
    name: str
    type: str = ""
    description: str = ""


class Triple(BaseModel):
    head: str
    relation: str
    tail: str
    evidence: str = ""


AuditStatus = Literal["accepted", "rejected", "pending", "unreviewed"]


class FusedEntity(BaseModel):
    """融合后的实体节点：一个规范名 + 若干别名（原文提及）。"""

    id: str
    name: str
    type: str = ""
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    chunk_ids: list[int] = Field(default_factory=list)
    matched_graph_id: str | None = None  # 若与库中已有实体对齐，记录其 id


class FusedTriple(BaseModel):
    id: str
    head_id: str
    relation: str
    tail_id: str
    # 原文中的提及（用于审核时对照原文，以及句子级评测）
    head_mention: str
    tail_mention: str
    evidence: str = ""
    chunk_id: int = 0
    source: Literal["extract", "feedback", "revise"] = "extract"
    status: AuditStatus = "unreviewed"
    confidence: float | None = None
    reason: str = ""
    rule_flags: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 文本规范化
# ---------------------------------------------------------------------------
_WRAPPERS = [("《", "》"), ("“", "”"), ("\"", "\""), ("'", "'"), ("「", "」"), ("『", "』"), ("<", ">"), ("〈", "〉")]
_WS = re.compile(r"\s+")


def clean_name(name: str) -> str:
    """去掉首尾空白与成对的包裹符号（书名号、引号），保留大小写。"""
    s = _WS.sub(" ", unicodedata.normalize("NFKC", str(name))).strip()
    changed = True
    while changed and len(s) >= 2:
        changed = False
        for left, right in _WRAPPERS:
            left_n, right_n = unicodedata.normalize("NFKC", left), unicodedata.normalize("NFKC", right)
            if s.startswith(left_n) and s.endswith(right_n) and len(s) > len(left_n) + len(right_n):
                s = s[len(left_n) : len(s) - len(right_n)].strip()
                changed = True
    return s


def norm_key(name: str) -> str:
    """用于判等的规范化键：clean_name + 小写 + 去掉全部空白。"""
    return _WS.sub("", clean_name(name)).lower()


def text_contains(text: str, name: str) -> bool:
    """名称是否出现在原文中（忽略大小写与空白差异）。"""
    key = norm_key(name)
    return bool(key) and key in _WS.sub("", unicodedata.normalize("NFKC", text)).lower()
