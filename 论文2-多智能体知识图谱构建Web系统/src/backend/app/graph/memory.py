"""内存图存储：用于单元测试和无 Neo4j 环境下的快速体验，可选地持久化为 JSON 文件。"""
from __future__ import annotations

import json
import threading
from collections import Counter, deque
from pathlib import Path

from ..kg.models import norm_key
from .base import GraphStore, keys_of, new_id, now_iso


class MemoryGraphStore(GraphStore):
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self.entities: dict[str, dict] = {}
        self.relations: dict[str, dict] = {}
        if self.path and self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.entities = {e["id"]: e for e in data.get("entities", [])}
            self.relations = {r["id"]: r for r in data.get("relations", [])}

    def _save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.export(), ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)

    def _rel_view(self, r: dict) -> dict:
        h, t = self.entities.get(r["head_id"]), self.entities.get(r["tail_id"])
        return {**r, "head": h["name"] if h else "", "tail": t["name"] if t else "",
                "head_type": h["type"] if h else "", "tail_type": t["type"] if t else ""}

    # ---- 实体 ----
    def create_entity(self, name, type="", aliases=None, description="", doc_id=None):
        with self._lock:
            aliases = [a for a in dict.fromkeys(aliases or []) if norm_key(a) != norm_key(name)]
            e = {"id": new_id(), "name": name, "type": type, "aliases": aliases, "description": description,
                 "norm_keys": keys_of(name, aliases), "doc_ids": [doc_id] if doc_id else [],
                 "created_at": now_iso(), "updated_at": now_iso()}
            self.entities[e["id"]] = e
            self._save()
            return dict(e)

    def get_entity(self, entity_id):
        e = self.entities.get(entity_id)
        return dict(e) if e else None

    def update_entity(self, entity_id, *, name=None, type=None, aliases=None, description=None, add_doc_id=None):
        with self._lock:
            e = self.entities.get(entity_id)
            if e is None:
                return None
            if name is not None:
                e["name"] = name
            if type is not None:
                e["type"] = type
            if aliases is not None:
                e["aliases"] = [a for a in dict.fromkeys(aliases) if norm_key(a) != norm_key(e["name"])]
            if description is not None:
                e["description"] = description
            if add_doc_id and add_doc_id not in e["doc_ids"]:
                e["doc_ids"].append(add_doc_id)
            e["aliases"] = [a for a in e["aliases"] if norm_key(a) != norm_key(e["name"])]
            e["norm_keys"] = keys_of(e["name"], e["aliases"])
            e["updated_at"] = now_iso()
            self._save()
            return dict(e)

    def delete_entity(self, entity_id):
        with self._lock:
            if entity_id not in self.entities:
                return False
            del self.entities[entity_id]
            for rid in [rid for rid, r in self.relations.items() if entity_id in (r["head_id"], r["tail_id"])]:
                del self.relations[rid]
            self._save()
            return True

    def search_entities(self, q="", type="", limit=20, offset=0):
        key = norm_key(q)
        rows = [e for e in self.entities.values()
                if (not type or e["type"] == type) and (not key or any(key in k for k in e["norm_keys"]))]
        degree = Counter()
        for r in self.relations.values():
            degree[r["head_id"]] += 1
            degree[r["tail_id"]] += 1
        # 名称完全匹配的排在前面，其次按度数
        rows.sort(key=lambda e: (key not in e["norm_keys"], -degree[e["id"]], e["name"]))
        return [{**e, "degree": degree[e["id"]]} for e in rows[offset: offset + limit]], len(rows)

    def find_by_key(self, key):
        return [dict(e) for e in self.entities.values() if key in e["norm_keys"]]

    def prefilter(self, key):
        return [dict(e) for e in self.entities.values()
                if any(key[:1] in k or k[:1] in key for k in e["norm_keys"])]

    def merge_entities(self, keep_id, remove_id):
        with self._lock:
            keep, remove = self.entities.get(keep_id), self.entities.get(remove_id)
            if keep is None or remove is None or keep_id == remove_id:
                return None
            keep["aliases"] = [a for a in dict.fromkeys([*keep["aliases"], remove["name"], *remove["aliases"]])
                               if norm_key(a) != norm_key(keep["name"])]
            keep["norm_keys"] = keys_of(keep["name"], keep["aliases"])
            keep["doc_ids"] = list(dict.fromkeys([*keep["doc_ids"], *remove["doc_ids"]]))
            if not keep["description"]:
                keep["description"] = remove["description"]
            keep["updated_at"] = now_iso()
            existing = {(r["head_id"], r["predicate"], r["tail_id"]) for r in self.relations.values()}
            for rid, r in list(self.relations.items()):
                if remove_id not in (r["head_id"], r["tail_id"]):
                    continue
                head = keep_id if r["head_id"] == remove_id else r["head_id"]
                tail = keep_id if r["tail_id"] == remove_id else r["tail_id"]
                if head == tail or (head, r["predicate"], tail) in existing:
                    del self.relations[rid]  # 合并后成为自环或重复
                else:
                    r["head_id"], r["tail_id"] = head, tail
                    existing.add((head, r["predicate"], tail))
            del self.entities[remove_id]
            self._save()
            return dict(keep)

    # ---- 关系 ----
    def add_relation(self, head_id, predicate, tail_id, *, status="accepted", confidence=None, evidence="",
                     reason="", source="extract", doc_id=None):
        with self._lock:
            if head_id not in self.entities or tail_id not in self.entities:
                raise KeyError("头或尾实体不存在")
            for r in self.relations.values():
                if (r["head_id"], r["predicate"], r["tail_id"]) == (head_id, predicate, tail_id):
                    return self._rel_view(r), False
            r = {"id": new_id(), "head_id": head_id, "predicate": predicate, "tail_id": tail_id, "status": status,
                 "confidence": confidence, "evidence": evidence, "reason": reason, "source": source,
                 "doc_id": doc_id, "created_at": now_iso()}
            self.relations[r["id"]] = r
            self._save()
            return self._rel_view(r), True

    def get_relation(self, relation_id):
        r = self.relations.get(relation_id)
        return self._rel_view(r) if r else None

    def update_relation(self, relation_id, **fields):
        with self._lock:
            r = self.relations.get(relation_id)
            if r is None:
                return None
            for k in ("predicate", "status", "confidence", "evidence", "reason"):
                if fields.get(k) is not None:
                    r[k] = fields[k]
            self._save()
            return self._rel_view(r)

    def delete_relation(self, relation_id):
        with self._lock:
            ok = self.relations.pop(relation_id, None) is not None
            if ok:
                self._save()
            return ok

    def query_relations(self, head="", predicate="", tail="", status="", limit=20, offset=0):
        hk, tk = norm_key(head), norm_key(tail)
        rows = []
        for r in self.relations.values():
            h, t = self.entities[r["head_id"]], self.entities[r["tail_id"]]
            if predicate and r["predicate"] != predicate:
                continue
            if status and r["status"] != status:
                continue
            if hk and not any(hk in k for k in h["norm_keys"]):
                continue
            if tk and not any(tk in k for k in t["norm_keys"]):
                continue
            rows.append(r)
        rows.sort(key=lambda r: r["created_at"], reverse=True)
        return [self._rel_view(r) for r in rows[offset: offset + limit]], len(rows)

    def tails_of(self, head_id, predicate):
        return [{"id": r["tail_id"], "name": self.entities[r["tail_id"]]["name"]}
                for r in self.relations.values()
                if r["head_id"] == head_id and r["predicate"] == predicate and r["status"] == "accepted"]

    # ---- 图查询 ----
    def _adjacent(self, entity_id):
        for r in self.relations.values():
            if r["head_id"] == entity_id:
                yield r, r["tail_id"]
            elif r["tail_id"] == entity_id:
                yield r, r["head_id"]

    def _graph(self, node_ids, rel_ids):
        return {"nodes": [dict(self.entities[i]) for i in node_ids if i in self.entities],
                "edges": [self._rel_view(self.relations[i]) for i in rel_ids]}

    def neighbors(self, entity_id, depth=1, limit=200):
        if entity_id not in self.entities:
            return {"nodes": [], "edges": []}
        seen, rels, frontier = {entity_id: None}, {}, [entity_id]
        for _ in range(max(1, depth)):
            nxt = []
            for nid in frontier:
                for r, other in self._adjacent(nid):
                    if other not in seen and len(seen) >= limit:
                        continue
                    rels[r["id"]] = None
                    if other not in seen:
                        seen[other] = None
                        nxt.append(other)
            frontier = nxt
        return self._graph(list(seen), list(rels))

    def shortest_path(self, source_id, target_id, max_hops=6):
        if source_id not in self.entities or target_id not in self.entities:
            return None
        prev: dict[str, tuple[str, str] | None] = {source_id: None}
        queue = deque([(source_id, 0)])
        while queue:
            nid, d = queue.popleft()
            if nid == target_id:
                break
            if d >= max_hops:
                continue
            for r, other in self._adjacent(nid):
                if other not in prev:
                    prev[other] = (nid, r["id"])
                    queue.append((other, d + 1))
        if target_id not in prev:
            return None
        nodes, rels, cur = [target_id], [], target_id
        while prev[cur] is not None:
            cur, rid = prev[cur]
            nodes.append(cur)
            rels.append(rid)
        return self._graph(nodes[::-1], rels[::-1])

    def subgraph(self, types=None, predicates=None, limit=300, include_pending=True):
        rels = [r for r in self.relations.values()
                if (not predicates or r["predicate"] in predicates) and (include_pending or r["status"] == "accepted")]
        rels.sort(key=lambda r: r["created_at"], reverse=True)
        nodes, picked = {}, []
        for r in rels:
            h, t = self.entities[r["head_id"]], self.entities[r["tail_id"]]
            if types and (h["type"] not in types or t["type"] not in types):
                continue
            extra = {r["head_id"], r["tail_id"]} - set(nodes)
            if len(nodes) + len(extra) > limit:
                continue
            nodes.update(dict.fromkeys(extra))
            picked.append(r["id"])
        return self._graph(list(nodes), picked)

    def stats(self):
        return {
            "entities": len(self.entities),
            "relations": sum(1 for r in self.relations.values() if r["status"] == "accepted"),
            "pending": sum(1 for r in self.relations.values() if r["status"] == "pending"),
            "entity_types": dict(Counter(e["type"] or "未分类" for e in self.entities.values()).most_common()),
            "predicates": dict(Counter(r["predicate"] for r in self.relations.values()).most_common()),
        }

    def export(self):
        return {"entities": [dict(e) for e in self.entities.values()],
                "relations": [dict(r) for r in self.relations.values()]}

    def clear(self):
        with self._lock:
            self.entities.clear()
            self.relations.clear()
            self._save()
