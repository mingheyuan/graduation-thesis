"""构建任务服务：在后台线程中运行多智能体流水线，并把结果写入图数据库。"""
from __future__ import annotations

import logging
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor

from ..db.database import Database
from ..graph.base import GraphStore
from ..kg.models import KGSchema, norm_key
from ..llm.client import LLMClient
from ..pipeline.blackboard import AgentMessage, BuildOptions
from ..pipeline.orchestrator import BuildResult, Coordinator

log = logging.getLogger("makg.builder")


def commit_result(store: GraphStore, db: Database, task_id: str, result: BuildResult, keep_isolated: bool = False) -> dict:
    """把一次构建的结果写入图数据库和审核记录表，返回入库统计。

    - 只有出现在未被拒绝的三元组中的实体才入库（keep_isolated=True 时孤立实体也入库）；
    - 已与库中实体对齐的节点合并别名，否则新建；
    - accepted / unreviewed 的三元组以 accepted 入库，pending 的以 pending 入库等待人工复核，rejected 的只留审核记录。
    """
    alive = [t for t in result.triples if t.status != "rejected"]
    used = {x for t in alive for x in (t.head_id, t.tail_id)}
    graph_ids: dict[str, str] = {}
    created = linked = 0
    for node in result.nodes:
        if node.id not in used and not keep_isolated:
            continue
        existing = store.get_entity(node.matched_graph_id) if node.matched_graph_id else None
        if existing is None:
            existing = store.find_exact(node.name, node.type)
        if existing is not None:
            names = [existing["name"], *existing["aliases"]]
            have = {norm_key(n) for n in names}
            extra = [n for n in [node.name, *node.aliases] if norm_key(n) not in have]
            store.update_entity(existing["id"], aliases=[*existing["aliases"], *extra],
                                type=existing["type"] or node.type, add_doc_id=task_id)
            graph_ids[node.id] = existing["id"]
            linked += 1
        else:
            graph_ids[node.id] = store.create_entity(node.name, node.type, node.aliases, node.description, task_id)["id"]
            created += 1

    names = {n.id: n.name for n in result.nodes}
    added = duplicated = 0
    for t in result.triples:
        record = {"head": names.get(t.head_id, t.head_mention), "relation": t.relation,
                  "tail": names.get(t.tail_id, t.tail_mention), "status": t.status if t.status != "unreviewed" else "accepted",
                  "confidence": t.confidence, "reason": t.reason, "source": t.source, "evidence": t.evidence}
        if t.status != "rejected":
            rel, is_new = store.add_relation(
                graph_ids[t.head_id], t.relation, graph_ids[t.tail_id],
                status="pending" if t.status == "pending" else "accepted",
                confidence=t.confidence, evidence=t.evidence, reason=t.reason, source=t.source, doc_id=task_id,
            )
            record["relation_id"] = rel["id"]
            added += int(is_new)
            duplicated += int(not is_new)
        db.add_audit_record(task_id, record)
    return {
        "entities_created": created,
        "entities_linked": linked,
        "relations_added": added,
        "relations_existing": duplicated,
        "triples_accepted": sum(1 for t in result.triples if t.status in ("accepted", "unreviewed")),
        "triples_pending": sum(1 for t in result.triples if t.status == "pending"),
        "triples_rejected": sum(1 for t in result.triples if t.status == "rejected"),
    }


class BuildService:
    def __init__(self, db: Database, store: GraphStore, llm: LLMClient, max_chunk_chars: int = 800, workers: int = 2):
        self.db, self.store, self.llm = db, store, llm
        self.max_chunk_chars = max_chunk_chars
        self.coordinator = Coordinator(llm, graph=store, facts=store)
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="build")
        self._commit_lock = threading.Lock()  # 入库串行化，避免并发任务创建重复实体

    def submit(self, user_id: int, title: str, text: str, schema_row: dict, options: BuildOptions) -> str:
        task_id = uuid.uuid4().hex[:12]
        self.db.create_task(task_id, user_id, title, schema_row["id"], schema_row["name"], options.model_dump(), text)
        schema = KGSchema.model_validate(schema_row["content"])
        self._pool.submit(self._run, task_id, text, schema, options)
        return task_id

    def _run(self, task_id: str, text: str, schema: KGSchema, options: BuildOptions) -> None:
        self.db.update_task(task_id, status="running")
        before = self.llm.usage.as_dict()

        def on_message(msg: AgentMessage) -> None:
            self.db.add_message(task_id, msg.model_dump())

        try:
            result = self.coordinator.build(text, schema, options, on_message=on_message,
                                            max_chunk_chars=self.max_chunk_chars)
            with self._commit_lock:
                committed = commit_result(self.store, self.db, task_id, result)
            after = self.llm.usage.as_dict()
            stats = {**result.stats, **committed, "elapsed": round(result.elapsed, 2),
                     "nodes": len(result.nodes), "llm": {k: after[k] - before[k] for k in after}}
            self.db.update_task(task_id, status="done", stats=stats, finished=True)
        except Exception as exc:  # noqa: BLE001 —— 任务失败要落库并让前端看到原因
            log.error("task %s failed: %s\n%s", task_id, exc, traceback.format_exc())
            self.db.update_task(task_id, status="failed", error=str(exc)[:500], finished=True)

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
