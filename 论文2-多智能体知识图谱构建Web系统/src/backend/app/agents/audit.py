"""知识审核智能体：规则校验 + 大模型事实核验 + 向关系抽取智能体反馈疑似遗漏。

审核结论：
- accepted：自动入库；
- rejected：丢弃（保留审核记录）；
- pending：审核智能体把握不足或存在冲突，进入人工复核队列。
"""
from __future__ import annotations

import threading
from typing import Protocol

from ..kg.models import FusedTriple, clean_name, norm_key, text_contains
from ..llm.client import LLMClient
from ..pipeline.blackboard import AUDIT_AGENT, COORDINATOR, RELATION_AGENT, Blackboard
from . import prompts
from .extract import RelationAgent
from .fusion import add_triple, ensure_node, triple_key


class FactLookup(Protocol):
    """审核时查询库中已有事实的接口（用于函数型关系的冲突检测）。"""

    def tails_of(self, head_graph_id: str, relation: str) -> list[dict]:
        """返回库中 (head, relation, ?) 的尾实体：[{"id","name"}]"""
        ...


class AuditAgent:
    name = AUDIT_AGENT

    def __init__(self, llm: LLMClient | None, relation_agent: RelationAgent | None = None, facts: FactLookup | None = None):
        self.llm = llm
        self.relation_agent = relation_agent
        self.facts = facts
        # 智能体实例被多个构建任务共用：除这把锁外不保存任何运行期状态
        self._lock = threading.Lock()  # 各文本块并行审核，写黑板时加锁

    # ------------------------------------------------------------------
    def run(self, bb: Blackboard, chunk_ids: list[int] | None = None) -> None:
        """审核黑板上的三元组。chunk_ids 为空表示审核全部文本块。"""
        from concurrent.futures import ThreadPoolExecutor

        ids = sorted({t.chunk_id for t in bb.triples} | set(bb.chunk_entities)) if chunk_ids is None else chunk_ids
        bb.triple_index = {triple_key(bb.schema, t.head_id, t.relation, t.tail_id): t for t in bb.triples}
        for t in bb.triples:
            self.rule_check(bb, t)
        if bb.options.audit_llm and self.llm is not None:
            with ThreadPoolExecutor(max_workers=max(1, bb.options.workers)) as pool:
                suggestions = list(pool.map(lambda cid: (cid, self._review_chunk(bb, cid)), ids))
            if bb.options.feedback and self.relation_agent is not None:
                # 反馈回路：逐块串行处理，新增三元组要写回黑板
                for cid, missing in suggestions:
                    if missing:
                        self._feedback(bb, cid, missing)
        else:
            for t in bb.triples:
                if t.status == "unreviewed":
                    t.status = "pending" if t.rule_flags else "accepted"
                    t.reason = "规则校验通过" if t.status == "accepted" else "；".join(t.rule_flags)
        self._conflict_check(bb)
        self._prune_nodes(bb)
        counts = {s: sum(1 for t in bb.triples if t.status == s) for s in ("accepted", "rejected", "pending")}
        bb.stats.update({f"audit_{k}": v for k, v in counts.items()})
        bb.post(
            self.name,
            COORDINATOR,
            "decision",
            f"审核完成：通过 {counts['accepted']} 条，拒绝 {counts['rejected']} 条，待人工复核 {counts['pending']} 条"
            + (f"；经反馈补充 {bb.stats.get('audit_feedback_added', 0)} 条" if bb.stats.get("audit_feedback_added") else "")
            + (f"；剔除实体 {bb.stats.get('audit_entity_dropped', 0)} 个、改正实体类型 {bb.stats.get('audit_entity_retyped', 0)} 个"
               if bb.stats.get("audit_entity_dropped") or bb.stats.get("audit_entity_retyped") else ""),
            {"counts": counts},
        )

    # ------------------------------------------------------------------
    def rule_check(self, bb: Blackboard, t: FusedTriple) -> None:
        """硬规则不通过直接拒绝；软规则（类型约束）只作为提示交给大模型核对。"""
        text = bb.chunk(t.chunk_id).text
        rel = bb.schema.relation(t.relation)
        hard = None
        if rel is None:
            hard = "关系名不在 Schema 中"
        elif t.head_id == t.tail_id:
            hard = "头尾实体相同"
        elif not text_contains(text, t.head_mention) or not text_contains(text, t.tail_mention):
            hard = "实体未出现在原文中"
        if hard:
            t.status, t.reason, t.confidence = "rejected", f"规则拒绝：{hard}", 1.0
            bb.bump("audit_rule_rejected")
            return
        head, tail = bb.node(t.head_id), bb.node(t.tail_id)
        zh = bb.schema.language == "zh"
        if rel.domain and head.type and head.type not in rel.domain:
            t.rule_flags.append(
                f"头实体类型为{head.type}，应为{'/'.join(rel.domain)}" if zh
                else f"head type is {head.type}, expected {'/'.join(rel.domain)}"
            )
        if rel.range and tail.type and tail.type not in rel.range:
            t.rule_flags.append(
                f"尾实体类型为{tail.type}，应为{'/'.join(rel.range)}" if zh
                else f"tail type is {tail.type}, expected {'/'.join(rel.range)}"
            )

    # ------------------------------------------------------------------
    def _review_chunk(self, bb: Blackboard, chunk_id: int) -> list[dict]:
        """大模型核验一个文本块的全部候选三元组，返回它认为遗漏的三元组。"""
        chunk = bb.chunk(chunk_id)
        cands = [t for t in bb.triples if t.chunk_id == chunk_id and t.status == "unreviewed"]
        entities = bb.chunk_entities.get(chunk_id, [])
        if not cands and not entities:
            return []
        items = [
            {"id": k, "head": t.head_mention, "relation": t.relation, "tail": t.tail_mention, "flags": t.rule_flags}
            for k, t in enumerate(cands, 1)
        ]
        data, _ = self.llm.chat_json(prompts.audit_messages(bb.schema, chunk.text, entities, items))
        reviews = {}
        for r in data.get("reviews", []) if isinstance(data.get("reviews"), list) else []:
            if isinstance(r, dict) and isinstance(r.get("id"), int):
                reviews[r["id"]] = r
        with self._lock:
            for k, t in enumerate(cands, 1):
                self._apply_review(bb, t, reviews.get(k))
            self._apply_entity_fixes(bb, chunk_id, data.get("entity_fixes"))
        missing = data.get("missing", [])
        return [m for m in missing if isinstance(m, dict)] if isinstance(missing, list) else []

    def _apply_entity_fixes(self, bb: Blackboard, chunk_id: int, fixes) -> None:
        """审核实体列表：删除不合格的实体、纠正类型。被未拒绝的三元组引用的实体不会被删除。"""
        if not isinstance(fixes, list):
            return
        types = {t.lower(): t for t in bb.schema.entity_type_names()}
        used = set()
        for t in bb.triples:
            if t.chunk_id == chunk_id and t.status != "rejected":
                used.update((norm_key(t.head_mention), norm_key(t.tail_mention)))
        entities = bb.chunk_entities.get(chunk_id, [])
        by_key = {norm_key(e.name): e for e in entities}
        for fix in fixes:
            if not isinstance(fix, dict):
                continue
            key = norm_key(clean_name(fix.get("name") or ""))
            ent = by_key.get(key)
            if ent is None:
                continue
            action = str(fix.get("action") or "").lower()
            if action == "drop" and key not in used:
                entities.remove(ent)
                del by_key[key]
                bb.bump("audit_entity_dropped")
            elif action == "retype":
                new_type = types.get(str(fix.get("type") or "").strip().lower())
                if new_type and new_type != ent.type:
                    ent.type = new_type
                    bb.bump("audit_entity_retyped")
                    node_id = bb.mention_index.get(key)
                    if node_id:
                        node = bb.node(node_id)
                        if len(node.aliases) == 0:
                            node.type = new_type

    def _prune_nodes(self, bb: Blackboard) -> None:
        """删除所有提及都被审核剔除、且没有被任何未拒绝三元组引用的节点。"""
        alive = {norm_key(e.name) for ents in bb.chunk_entities.values() for e in ents}
        used = {x for t in bb.triples if t.status != "rejected" for x in (t.head_id, t.tail_id)}
        keep = []
        for n in bb.nodes:
            names = [n.name, *n.aliases]
            if n.id in used or any(norm_key(x) in alive for x in names):
                keep.append(n)
            else:
                for x in names:
                    bb.mention_index.pop(norm_key(x), None)
        bb.nodes[:] = keep

    def _apply_review(self, bb: Blackboard, t: FusedTriple, review: dict | None) -> None:
        if review is None:
            t.status, t.reason = "pending", "审核智能体未给出结论"
            return
        verdict = str(review.get("verdict") or "").lower()
        try:
            conf = max(0.0, min(1.0, float(review.get("confidence"))))
        except (TypeError, ValueError):
            conf = None
        t.confidence = conf
        t.reason = str(review.get("reason") or "")[:300]
        if verdict == "accept":
            low = conf is not None and conf < bb.options.pending_threshold
            t.status = "pending" if low else "accepted"
        elif verdict == "revise":
            self._apply_revision(bb, t, review.get("revised"))
        else:
            t.status = "rejected"
            bb.bump("audit_llm_rejected")

    def _apply_revision(self, bb: Blackboard, t: FusedTriple, revised) -> None:
        """审核智能体给出修正：校验修正结果，合法则替换原三元组。"""
        text = bb.chunk(t.chunk_id).text
        ok = isinstance(revised, dict)
        if ok:
            head = clean_name(revised.get("head") or "")
            tail = clean_name(revised.get("tail") or "")
            rel = bb.schema.relation(str(revised.get("relation") or "").strip())
            ok = bool(
                head and tail and rel is not None
                and text_contains(text, head) and text_contains(text, tail)
                and norm_key(head) != norm_key(tail)
            )
        if not ok:
            t.status = "rejected"
            t.reason = (t.reason + "（修正结果不合法，按拒绝处理）").strip()
            bb.bump("audit_llm_rejected")
            return
        head_id = ensure_node(bb, head, chunk_id=t.chunk_id)
        tail_id = ensure_node(bb, tail, chunk_id=t.chunk_id)
        new_key = triple_key(bb.schema, head_id, rel.name, tail_id)
        old_key = triple_key(bb.schema, t.head_id, t.relation, t.tail_id)
        if new_key == old_key:
            t.status = "accepted"
            return
        if new_key in bb.triple_index:  # 修正后与已有三元组重复
            t.status = "rejected"
            t.reason = (t.reason + "（修正后与已有三元组重复）").strip()
            return
        bb.triple_index.pop(old_key, None)
        original = f"({t.head_mention}, {t.relation}, {t.tail_mention})"
        t.head_id, t.tail_id, t.relation = head_id, tail_id, rel.name
        t.head_mention, t.tail_mention = head, tail
        t.source, t.status = "revise", "accepted"
        t.reason = f"由 {original} 修正。{t.reason}"
        bb.triple_index[new_key] = t
        bb.bump("audit_revised")

    # ------------------------------------------------------------------
    def _feedback(self, bb: Blackboard, chunk_id: int, missing: list[dict]) -> None:
        """把疑似遗漏的三元组反馈给关系抽取智能体复核；双方一致确认的才补入。"""
        chunk = bb.chunk(chunk_id)
        suggestions = []
        for m in missing:
            head, tail = clean_name(m.get("head") or ""), clean_name(m.get("tail") or "")
            rel = bb.schema.relation(str(m.get("relation") or "").strip())
            if not head or not tail or rel is None or norm_key(head) == norm_key(tail):
                continue
            if not text_contains(chunk.text, head) or not text_contains(chunk.text, tail):
                continue
            h_id, t_id = bb.mention_index.get(norm_key(head)), bb.mention_index.get(norm_key(tail))
            if h_id and t_id and triple_key(bb.schema, h_id, rel.name, t_id) in bb.triple_index:
                continue  # 候选中已有（含已被拒绝的）
            suggestions.append({"head": head, "relation": rel.name, "tail": tail})
        if not suggestions:
            return
        bb.bump("audit_feedback_suggested", len(suggestions))
        bb.post(
            self.name,
            RELATION_AGENT,
            "feedback",
            f"文本块 {chunk_id + 1}：发现 {len(suggestions)} 条疑似遗漏的三元组，请复核",
            {"suggestions": suggestions},
            chunk_id,
        )
        for tr in self.relation_agent.supplement(bb, chunk, suggestions):
            ft = add_triple(bb, tr.head, tr.relation, tr.tail, tr.evidence, chunk_id, "feedback")
            if ft is None:
                continue
            self.rule_check(bb, ft)
            if ft.status == "unreviewed":
                ft.status = "accepted"
                ft.reason = "审核智能体提出、关系抽取智能体复核确认"
                bb.bump("audit_feedback_added")

    # ------------------------------------------------------------------
    def _conflict_check(self, bb: Blackboard) -> None:
        """函数型关系（同一头实体只应有一个尾实体）出现多个不同取值时，转人工复核。"""
        groups: dict[tuple[str, str], list[FusedTriple]] = {}
        for t in bb.triples:
            rel = bb.schema.relation(t.relation)
            if t.status == "accepted" and rel is not None and rel.functional:
                groups.setdefault((t.head_id, t.relation), []).append(t)
        for (head_id, relation), items in groups.items():
            tails = {t.tail_id for t in items}
            existing: list[dict] = []
            graph_id = bb.node(head_id).matched_graph_id
            if self.facts is not None and graph_id:
                existing = self.facts.tails_of(graph_id, relation)
            conflict_existing = [
                e for e in existing
                if all(e["id"] != bb.node(t.tail_id).matched_graph_id and norm_key(e["name"]) != norm_key(bb.node(t.tail_id).name) for t in items)
            ]
            if len(tails) > 1 or conflict_existing:
                for t in items:
                    t.status = "pending"
                    others = sorted(bb.node(x).name for x in tails if x != t.tail_id) + [e["name"] for e in conflict_existing]
                    t.reason = f"函数型关系取值冲突（另有：{'、'.join(others)}）。" + t.reason
                    bb.bump("audit_conflicts")
