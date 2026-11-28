"""Neo4j 图存储。

实体为 (:Entity) 节点；所有关系使用同一关系类型 REL，关系名放在 predicate 属性中。
全部 Cypher 语句都通过参数传值，不拼接用户输入（变长路径的跳数是经过范围校验的整数）。
"""
from __future__ import annotations

import logging

from neo4j import GraphDatabase

from ..kg.models import norm_key
from .base import GraphStore, keys_of, new_id, now_iso

# 空库上查询尚不存在的属性时驱动会打印警告，属正常情况，这里只保留错误级别
logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)

_REL_RETURN = (
    "r{.*, head_id: h.id, tail_id: t.id, head: h.name, tail: t.name, head_type: h.type, tail_type: t.type} AS rel"
)


class Neo4jGraphStore(GraphStore):
    def __init__(self, uri: str, user: str, password: str, database: str | None = None):
        self._driver = GraphDatabase.driver(uri, auth=(user, password))
        self._db = database
        self._driver.verify_connectivity()
        self._run("CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE")
        self._run("CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type)")
        self._run("CREATE INDEX rel_id IF NOT EXISTS FOR ()-[r:REL]-() ON (r.id)")
        self._run("CREATE INDEX rel_predicate IF NOT EXISTS FOR ()-[r:REL]-() ON (r.predicate)")

    def close(self) -> None:
        self._driver.close()

    def _run(self, query: str, **params) -> list[dict]:
        with self._driver.session(database=self._db) as session:
            return [rec.data() for rec in session.run(query, **params)]

    # ---- 实体 ----
    def create_entity(self, name, type="", aliases=None, description="", doc_id=None):
        aliases = [a for a in dict.fromkeys(aliases or []) if norm_key(a) != norm_key(name)]
        props = {"id": new_id(), "name": name, "type": type, "aliases": aliases, "description": description,
                 "norm_keys": keys_of(name, aliases), "doc_ids": [doc_id] if doc_id else [],
                 "created_at": now_iso(), "updated_at": now_iso()}
        return self._run("CREATE (e:Entity) SET e = $props RETURN e{.*} AS e", props=props)[0]["e"]

    def get_entity(self, entity_id):
        rows = self._run("MATCH (e:Entity {id: $id}) RETURN e{.*} AS e", id=entity_id)
        return rows[0]["e"] if rows else None

    def update_entity(self, entity_id, *, name=None, type=None, aliases=None, description=None, add_doc_id=None):
        e = self.get_entity(entity_id)
        if e is None:
            return None
        if name is not None:
            e["name"] = name
        if type is not None:
            e["type"] = type
        if aliases is not None:
            e["aliases"] = list(dict.fromkeys(aliases))
        if description is not None:
            e["description"] = description
        if add_doc_id and add_doc_id not in e["doc_ids"]:
            e["doc_ids"] = [*e["doc_ids"], add_doc_id]
        e["aliases"] = [a for a in e["aliases"] if norm_key(a) != norm_key(e["name"])]
        e["norm_keys"] = keys_of(e["name"], e["aliases"])
        e["updated_at"] = now_iso()
        return self._run("MATCH (e:Entity {id: $id}) SET e = $props RETURN e{.*} AS e", id=entity_id, props=e)[0]["e"]

    def delete_entity(self, entity_id):
        rows = self._run("MATCH (e:Entity {id: $id}) DETACH DELETE e RETURN count(*) AS n", id=entity_id)
        return bool(rows and rows[0]["n"])

    def search_entities(self, q="", type="", limit=20, offset=0):
        key = norm_key(q)
        where = "WHERE ($type = '' OR e.type = $type) AND ($key = '' OR any(k IN e.norm_keys WHERE k CONTAINS $key))"
        total = self._run(f"MATCH (e:Entity) {where} RETURN count(e) AS n", type=type, key=key)[0]["n"]
        rows = self._run(
            f"MATCH (e:Entity) {where} "
            "WITH e, COUNT { (e)-[:REL]-() } AS degree, ($key IN e.norm_keys) AS exact "
            "RETURN e{.*, degree: degree} AS e ORDER BY exact DESC, degree DESC, e.name SKIP $offset LIMIT $limit",
            type=type, key=key, offset=offset, limit=limit,
        )
        return [r["e"] for r in rows], total

    def find_by_key(self, key):
        rows = self._run("MATCH (e:Entity) WHERE $key IN e.norm_keys RETURN e{.*} AS e ORDER BY e.created_at, e.id LIMIT 50", key=key)
        return [r["e"] for r in rows]

    def prefilter(self, key):
        rows = self._run(
            "MATCH (e:Entity) WHERE any(k IN e.norm_keys WHERE k CONTAINS $first OR $key CONTAINS left(k, 1)) "
            "RETURN e{.*} AS e LIMIT 1000",
            first=key[:1], key=key,
        )
        return [r["e"] for r in rows]

    def merge_entities(self, keep_id, remove_id):
        keep, remove = self.get_entity(keep_id), self.get_entity(remove_id)
        if keep is None or remove is None or keep_id == remove_id:
            return None
        aliases = [a for a in dict.fromkeys([*keep["aliases"], remove["name"], *remove["aliases"]])
                   if norm_key(a) != norm_key(keep["name"])]
        props = {**keep, "aliases": aliases, "norm_keys": keys_of(keep["name"], aliases),
                 "doc_ids": list(dict.fromkeys([*keep["doc_ids"], *remove["doc_ids"]])),
                 "description": keep["description"] or remove["description"], "updated_at": now_iso()}
        with self._driver.session(database=self._db) as session:
            def work(tx):
                # 迁移出边与入边：合并后成为自环或与已有关系重复的直接丢弃
                tx.run(
                    "MATCH (x:Entity {id: $remove})-[r:REL]->(t:Entity), (k:Entity {id: $keep}) "
                    "WHERE t.id <> $keep AND NOT EXISTS { (k)-[:REL {predicate: r.predicate}]->(t) } "
                    "CREATE (k)-[n:REL]->(t) SET n = properties(r)", remove=remove_id, keep=keep_id)
                tx.run(
                    "MATCH (h:Entity)-[r:REL]->(x:Entity {id: $remove}), (k:Entity {id: $keep}) "
                    "WHERE h.id <> $keep AND NOT EXISTS { (h)-[:REL {predicate: r.predicate}]->(k) } "
                    "CREATE (h)-[n:REL]->(k) SET n = properties(r)", remove=remove_id, keep=keep_id)
                tx.run("MATCH (x:Entity {id: $remove}) DETACH DELETE x", remove=remove_id)
                tx.run("MATCH (k:Entity {id: $keep}) SET k = $props", keep=keep_id, props=props)
            session.execute_write(work)
        return self.get_entity(keep_id)

    # ---- 关系 ----
    def add_relation(self, head_id, predicate, tail_id, *, status="accepted", confidence=None, evidence="",
                     reason="", source="extract", doc_id=None):
        rid = new_id()
        props = {"id": rid, "status": status, "confidence": confidence, "evidence": evidence, "reason": reason,
                 "source": source, "doc_id": doc_id, "created_at": now_iso()}
        rows = self._run(
            "MATCH (h:Entity {id: $h}), (t:Entity {id: $t}) "
            "MERGE (h)-[r:REL {predicate: $p}]->(t) ON CREATE SET r += $props "
            f"RETURN {_REL_RETURN}",
            h=head_id, t=tail_id, p=predicate, props=props,
        )
        if not rows:
            raise KeyError("头或尾实体不存在")
        return rows[0]["rel"], rows[0]["rel"]["id"] == rid

    def get_relation(self, relation_id):
        rows = self._run(f"MATCH (h:Entity)-[r:REL {{id: $id}}]->(t:Entity) RETURN {_REL_RETURN}", id=relation_id)
        return rows[0]["rel"] if rows else None

    def update_relation(self, relation_id, **fields):
        props = {k: fields[k] for k in ("predicate", "status", "confidence", "evidence", "reason") if fields.get(k) is not None}
        rows = self._run(
            f"MATCH (h:Entity)-[r:REL {{id: $id}}]->(t:Entity) SET r += $props RETURN {_REL_RETURN}",
            id=relation_id, props=props,
        )
        return rows[0]["rel"] if rows else None

    def delete_relation(self, relation_id):
        rows = self._run("MATCH ()-[r:REL {id: $id}]->() DELETE r RETURN count(*) AS n", id=relation_id)
        return bool(rows and rows[0]["n"])

    def query_relations(self, head="", predicate="", tail="", status="", limit=20, offset=0):
        params = {"p": predicate, "status": status, "hk": norm_key(head), "tk": norm_key(tail)}
        match = (
            "MATCH (h:Entity)-[r:REL]->(t:Entity) "
            "WHERE ($p = '' OR r.predicate = $p) AND ($status = '' OR r.status = $status) "
            "AND ($hk = '' OR any(k IN h.norm_keys WHERE k CONTAINS $hk)) "
            "AND ($tk = '' OR any(k IN t.norm_keys WHERE k CONTAINS $tk)) "
        )
        total = self._run(match + "RETURN count(r) AS n", **params)[0]["n"]
        rows = self._run(
            match + f"RETURN {_REL_RETURN} ORDER BY r.created_at DESC, r.id SKIP $offset LIMIT $limit",
            **params, offset=offset, limit=limit,
        )
        return [r["rel"] for r in rows], total

    def tails_of(self, head_id, predicate):
        return self._run(
            "MATCH (:Entity {id: $h})-[r:REL {predicate: $p}]->(t:Entity) WHERE r.status = 'accepted' "
            "RETURN t.id AS id, t.name AS name", h=head_id, p=predicate)

    # ---- 图查询 ----
    def _graph(self, node_ids: list[str], rel_ids: list[str] | None = None) -> dict:
        nodes = self._run("MATCH (e:Entity) WHERE e.id IN $ids RETURN e{.*} AS e", ids=node_ids)
        by_id = {r["e"]["id"]: r["e"] for r in nodes}
        if rel_ids is None:
            edges = self._run(
                f"MATCH (h:Entity)-[r:REL]->(t:Entity) WHERE h.id IN $ids AND t.id IN $ids RETURN {_REL_RETURN}",
                ids=node_ids)
        else:
            edges = self._run(f"MATCH (h:Entity)-[r:REL]->(t:Entity) WHERE r.id IN $rids RETURN {_REL_RETURN}", rids=rel_ids)
            order = {rid: i for i, rid in enumerate(rel_ids)}
            edges.sort(key=lambda r: order.get(r["rel"]["id"], 0))
        return {"nodes": [by_id[i] for i in node_ids if i in by_id], "edges": [r["rel"] for r in edges]}

    def neighbors(self, entity_id, depth=1, limit=200):
        depth = max(1, min(int(depth), 4))
        rows = self._run(
            f"MATCH (s:Entity {{id: $id}}) OPTIONAL MATCH (s)-[:REL*1..{depth}]-(n:Entity) "
            "WITH s, collect(DISTINCT n.id)[..$limit] AS ids RETURN [s.id] + ids AS ids",
            id=entity_id, limit=max(0, limit - 1),
        )
        if not rows:
            return {"nodes": [], "edges": []}
        ids = list(dict.fromkeys(rows[0]["ids"]))
        return self._graph(ids)

    def shortest_path(self, source_id, target_id, max_hops=6):
        max_hops = max(1, min(int(max_hops), 10))
        if source_id == target_id:
            e = self.get_entity(source_id)
            return {"nodes": [e], "edges": []} if e else None
        rows = self._run(
            f"MATCH (a:Entity {{id: $s}}), (b:Entity {{id: $t}}), p = shortestPath((a)-[:REL*..{max_hops}]-(b)) "
            "RETURN [n IN nodes(p) | n.id] AS nids, [r IN relationships(p) | r.id] AS rids",
            s=source_id, t=target_id,
        )
        if not rows:
            return None
        return self._graph(rows[0]["nids"], rows[0]["rids"])

    def subgraph(self, types=None, predicates=None, limit=300, include_pending=True):
        rows = self._run(
            "MATCH (h:Entity)-[r:REL]->(t:Entity) "
            "WHERE (size($preds) = 0 OR r.predicate IN $preds) "
            "AND (size($types) = 0 OR (h.type IN $types AND t.type IN $types)) "
            "AND ($pending OR r.status = 'accepted') "
            "RETURN r.id AS rid, h.id AS h, t.id AS t ORDER BY r.created_at DESC, r.id LIMIT $cap",
            preds=predicates or [], types=types or [], pending=include_pending, cap=limit * 4,
        )
        nodes: dict[str, None] = {}
        picked = []
        for row in rows:
            extra = {row["h"], row["t"]} - set(nodes)
            if len(nodes) + len(extra) > limit:
                continue
            nodes.update(dict.fromkeys(sorted(extra)))
            picked.append(row["rid"])
        return self._graph(list(nodes), picked)

    def stats(self):
        n = self._run("MATCH (e:Entity) RETURN count(e) AS n")[0]["n"]
        rel = {r["status"]: r["n"] for r in self._run("MATCH ()-[r:REL]->() RETURN r.status AS status, count(r) AS n")}
        types = self._run("MATCH (e:Entity) RETURN CASE WHEN e.type = '' THEN '未分类' ELSE e.type END AS k, count(e) AS n ORDER BY n DESC")
        preds = self._run("MATCH ()-[r:REL]->() RETURN r.predicate AS k, count(r) AS n ORDER BY n DESC")
        return {"entities": n, "relations": rel.get("accepted", 0), "pending": rel.get("pending", 0),
                "entity_types": {r["k"]: r["n"] for r in types}, "predicates": {r["k"]: r["n"] for r in preds}}

    def export(self):
        ents = self._run("MATCH (e:Entity) RETURN e{.*} AS e ORDER BY e.created_at, e.id")
        rels = self._run("MATCH (h:Entity)-[r:REL]->(t:Entity) RETURN r{.*, head_id: h.id, tail_id: t.id} AS r ORDER BY r.created_at, r.id")
        return {"entities": [r["e"] for r in ents], "relations": [r["r"] for r in rels]}

    def clear(self):
        self._run("MATCH (e:Entity) DETACH DELETE e")
