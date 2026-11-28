"""图存储抽象接口。业务代码只依赖该接口，底层可以是 Neo4j，也可以是内存实现。"""
from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from ..agents.fusion import is_literal_type, name_relation
from ..kg.models import norm_key


def new_id() -> str:
    return uuid.uuid4().hex[:16]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def keys_of(name: str, aliases: list[str]) -> list[str]:
    """实体的全部规范化键（规范名 + 别名），去重保序。"""
    out: list[str] = []
    for n in [name, *aliases]:
        k = norm_key(n)
        if k and k not in out:
            out.append(k)
    return out


def rank_candidates(name: str, etype: str, rows: list[dict], limit: int) -> list[dict]:
    """从粗筛结果中挑出与 name 可能指向同一实体的已有实体（名称完全相同或存在字符串关系）。"""
    if is_literal_type(etype):
        return []
    key = norm_key(name)
    scored = []
    for row in rows:
        if etype and row.get("type") and row["type"] != etype:
            continue
        names = [row["name"], *(row.get("aliases") or [])]
        if any(norm_key(n) == key for n in names):
            scored.append((0, row))
        elif any(name_relation(name, n) for n in names):
            scored.append((1, row))
    scored.sort(key=lambda x: (x[0], x[1]["name"]))
    return [row for _, row in scored[:limit]]


class GraphStore(ABC):
    """属性图存储。实体和关系都以 dict 形式返回，字段见 docs/总体设计.md 第 2.2 节。"""

    # ---- 实体 ----
    @abstractmethod
    def create_entity(self, name: str, type: str = "", aliases: list[str] | None = None,
                      description: str = "", doc_id: str | None = None) -> dict: ...

    @abstractmethod
    def get_entity(self, entity_id: str) -> dict | None: ...

    @abstractmethod
    def update_entity(self, entity_id: str, *, name: str | None = None, type: str | None = None,
                      aliases: list[str] | None = None, description: str | None = None,
                      add_doc_id: str | None = None) -> dict | None: ...

    @abstractmethod
    def delete_entity(self, entity_id: str) -> bool: ...

    @abstractmethod
    def search_entities(self, q: str = "", type: str = "", limit: int = 20, offset: int = 0) -> tuple[list[dict], int]: ...

    @abstractmethod
    def prefilter(self, key: str) -> list[dict]:
        """粗筛：返回规范化键含有 key 的首字符、或其首字符出现在 key 中的实体。"""

    @abstractmethod
    def find_by_key(self, key: str) -> list[dict]:
        """规范名或别名的规范化键恰好等于 key 的实体（精确查找，不受粗筛数量上限影响）。"""

    def find_candidates(self, name: str, etype: str, limit: int = 5) -> list[dict]:
        """融合智能体用：库中可能与 name 指向同一实体的已有实体。"""
        key = norm_key(name)
        if not key:
            return []
        rows = {row["id"]: row for row in [*self.find_by_key(key), *self.prefilter(key)]}
        return rank_candidates(name, etype, list(rows.values()), limit)

    def find_exact(self, name: str, etype: str = "") -> dict | None:
        """名称或别名与 name 完全一致（规范化后）且类型兼容的已有实体。"""
        key = norm_key(name)
        if not key:
            return None
        for row in self.find_by_key(key):
            if not etype or not row.get("type") or row["type"] == etype:
                return row
        return None

    @abstractmethod
    def merge_entities(self, keep_id: str, remove_id: str) -> dict | None:
        """把 remove 合并进 keep：名称并入别名，关系迁移并去重。"""

    # ---- 关系 ----
    @abstractmethod
    def add_relation(self, head_id: str, predicate: str, tail_id: str, *, status: str = "accepted",
                     confidence: float | None = None, evidence: str = "", reason: str = "",
                     source: str = "extract", doc_id: str | None = None) -> tuple[dict, bool]:
        """新增关系；(head, predicate, tail) 已存在时返回已有关系。返回 (关系, 是否新建)。"""

    @abstractmethod
    def get_relation(self, relation_id: str) -> dict | None: ...

    @abstractmethod
    def update_relation(self, relation_id: str, **fields) -> dict | None: ...

    @abstractmethod
    def delete_relation(self, relation_id: str) -> bool: ...

    @abstractmethod
    def query_relations(self, head: str = "", predicate: str = "", tail: str = "", status: str = "",
                        limit: int = 20, offset: int = 0) -> tuple[list[dict], int]:
        """按头实体名/关系名/尾实体名（子串匹配）和状态查询三元组。"""

    @abstractmethod
    def tails_of(self, head_id: str, predicate: str) -> list[dict]:
        """审核智能体用：库中 (head, predicate, ?) 的尾实体。"""

    # ---- 图查询 ----
    @abstractmethod
    def neighbors(self, entity_id: str, depth: int = 1, limit: int = 200) -> dict: ...

    @abstractmethod
    def shortest_path(self, source_id: str, target_id: str, max_hops: int = 6) -> dict | None: ...

    @abstractmethod
    def subgraph(self, types: list[str] | None = None, predicates: list[str] | None = None,
                 limit: int = 300, include_pending: bool = True) -> dict: ...

    @abstractmethod
    def stats(self) -> dict: ...

    @abstractmethod
    def export(self) -> dict: ...

    @abstractmethod
    def clear(self) -> None: ...

    def close(self) -> None:  # noqa: B027
        pass
