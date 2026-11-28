"""知识融合智能体：实体规范化、同义归并、与库中已有实体对齐、三元组去重。

流程：
1. 规范化并按名称精确归并，得到"原型节点"；
2. 用字符串规则生成候选实体对（包含、缩写、高相似度）——相当于实体消解中的 blocking；
3. 高置信的规则直接合并；其余候选交给大模型结合上下文判定；
4. 用并查集合并，选出规范名，其余写法记为别名；
5. 把三元组的头尾映射到融合后的节点并去重。
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Protocol

from rapidfuzz import fuzz

from ..kg.models import FusedEntity, FusedTriple, KGSchema, norm_key
from ..llm.client import LLMClient
from ..pipeline.blackboard import AUDIT_AGENT, COORDINATOR, FUSION_AGENT, Blackboard
from . import prompts

_TOKEN = re.compile(r"[A-Za-z0-9]+|[一-鿿]")
_HAS_CJK = re.compile(r"[一-鿿]")
# 值类型实体（日期、数值）只做精确归并，不参与模糊匹配
LITERAL_HINTS = ("time", "date", "num", "日期", "时间", "数值", "数量", "number", "text", "文本")
_STOP = {"the", "of", "and", "a", "an", "in", "for", "de", "la", "von", "van"}
BATCH = 12  # 每次大模型调用判定的候选对数


class GraphLookup(Protocol):
    """融合时查询库中已有实体的接口（由图存储实现）。"""

    def find_candidates(self, name: str, etype: str, limit: int = 5) -> list[dict]:
        """返回可能与 name 指向同一实体的已有实体：[{"id","name","type","aliases"}]"""
        ...


@dataclass
class Proto:
    """原型节点：名称精确归并后的一组提及。"""

    idx: int
    names: Counter = field(default_factory=Counter)  # 各种写法 -> 出现次数
    types: Counter = field(default_factory=Counter)
    chunk_ids: list[int] = field(default_factory=list)
    graph: dict | None = None  # 若代表库中已有实体

    @property
    def name(self) -> str:
        return self.names.most_common(1)[0][0]

    @property
    def type(self) -> str:
        return self.types.most_common(1)[0][0] if self.types else ""


def is_literal_type(etype: str) -> bool:
    t = etype.lower()
    return any(h in t for h in LITERAL_HINTS)


def tokens(name: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(name)]


def is_acronym(short: str, long: str) -> bool:
    """short 是否为 long 的首字母缩写（WHO / World Health Organization；U.S. / United States）。"""
    s = re.sub(r"[^A-Za-z]", "", short).lower()
    words = [w for w in tokens(long) if w.isascii()]
    if len(s) < 2 or len(words) < 2:
        return False
    full = "".join(w[0] for w in words)
    core = "".join(w[0] for w in words if w not in _STOP)
    return s in (full, core)


def is_subsequence(short: str, long: str) -> bool:
    it = iter(long)
    return all(ch in it for ch in short)


def name_relation(a: str, b: str) -> str | None:
    """判断两个名称的字符串关系，返回候选理由；无关则返回 None。"""
    ka, kb = norm_key(a), norm_key(b)
    if not ka or not kb or ka == kb:
        return None
    short, long = (a, b) if len(ka) <= len(kb) else (b, a)
    ks, kl = norm_key(short), norm_key(long)
    if is_acronym(short, long):
        return "acronym"
    if _HAS_CJK.search(ks) or _HAS_CJK.search(kl):
        if len(ks) >= 2 and ks in kl:
            return "contain"
        # 中文简称：简称是全称的子序列（北大 / 北京大学，交大 / 国立交通大学）
        if 2 <= len(ks) < len(kl) and is_subsequence(ks, kl):
            return "abbrev"
    else:
        ts, tl = tokens(short), tokens(long)
        if ts and len(ts) < len(tl) and all(t in tl for t in ts) and any(len(t) > 2 for t in ts):
            return "contain"
    if len(ks) >= 4 and fuzz.ratio(ks, kl) >= 88:
        return "similar"
    return None


def types_compatible(a: str, b: str) -> bool:
    return not a or not b or a == b


class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


class FusionAgent:
    name = FUSION_AGENT

    def __init__(self, llm: LLMClient | None, graph: GraphLookup | None = None):
        self.llm = llm
        self.graph = graph

    # ------------------------------------------------------------------
    def run(self, bb: Blackboard) -> None:
        opts = bb.options
        # 注意：同一个智能体实例会被多个构建任务并发使用，运行期数据一律放在局部变量或黑板上
        protos, contexts = self._build_protos(bb)
        n_mentions = len(protos)
        uf = UnionFind(len(protos))
        merged_rule = merged_llm = asked = 0
        decisions: list[dict] = []

        if opts.fusion:
            n_local = len(protos)
            protos = self._attach_graph_candidates(protos)
            uf = UnionFind(len(protos))
            auto, ambiguous = self._candidates(protos, n_local)
            for i, j, why in auto:
                if not self._can_union(uf, protos, i, j):
                    continue
                uf.union(i, j)
                merged_rule += 1
                decisions.append({"a": protos[i].name, "b": protos[j].name, "same": True, "by": f"rule:{why}"})
            if opts.fusion_rule_merge_all:
                # 纯规则融合（对照组）：所有字符串候选对一律合并，不经大模型判定
                for i, j, why in ambiguous:
                    if self._can_union(uf, protos, i, j):
                        uf.union(i, j)
                        merged_rule += 1
                        decisions.append({"a": protos[i].name, "b": protos[j].name, "same": True, "by": f"rule:{why}"})
            elif opts.fusion_llm and self.llm is not None and ambiguous:
                asked = len(ambiguous)
                for i, j, same, reason in self._adjudicate(bb, protos, ambiguous, contexts):
                    decisions.append({"a": protos[i].name, "b": protos[j].name, "same": same, "by": "llm", "reason": reason})
                    if same and self._can_union(uf, protos, i, j):
                        uf.union(i, j)
                        merged_llm += 1

        self._materialize(bb, protos, uf)
        n_raw = sum(len(v) for v in bb.chunk_triples.values())
        bb.stats.update(
            fusion_mentions=n_mentions,
            fusion_nodes=len(bb.nodes),
            fusion_rule_merges=merged_rule,
            fusion_llm_pairs=asked,
            fusion_llm_merges=merged_llm,
            fusion_triples_in=n_raw,
            fusion_triples_out=len(bb.triples),
        )
        if opts.fusion:
            linked = sum(1 for n in bb.nodes if n.matched_graph_id)
            bb.post(
                self.name,
                AUDIT_AGENT if opts.audit else COORDINATOR,
                "result",
                f"{n_mentions} 个实体名归并为 {len(bb.nodes)} 个节点（规则合并 {merged_rule} 次，"
                f"大模型判定 {asked} 对、合并 {merged_llm} 对"
                + (f"，与库中已有实体对齐 {linked} 个" if linked else "")
                + f"）；三元组 {n_raw} → {len(bb.triples)}",
                {"decisions": decisions[:200]},
            )

    # ------------------------------------------------------------------
    def _build_protos(self, bb: Blackboard) -> tuple[list[Proto], dict[int, str]]:
        by_key: dict[str, Proto] = {}
        for cid in sorted(bb.chunk_entities):
            for e in bb.chunk_entities[cid]:
                key = norm_key(e.name)
                if not key:
                    continue
                p = by_key.get(key)
                if p is None:
                    p = by_key[key] = Proto(idx=len(by_key))
                p.names[e.name] += 1
                if e.type:
                    p.types[e.type] += 1
                if cid not in p.chunk_ids:
                    p.chunk_ids.append(cid)
        return list(by_key.values()), self._collect_contexts(bb, by_key)

    @staticmethod
    def _collect_contexts(bb: Blackboard, by_key: dict[str, Proto]) -> dict[int, str]:
        """为每个原型节点取一段包含其名称的原文作为上下文。"""
        from ..pipeline.chunker import split_sentences

        ctx: dict[int, str] = {}
        sents = {c.id: split_sentences(c.text) or [c.text] for c in bb.chunks}
        for p in by_key.values():
            name = p.name
            for cid in p.chunk_ids:
                hit = next((s for s in sents.get(cid, []) if norm_key(name) in norm_key(s)), None)
                if hit:
                    ctx[p.idx] = hit[:200]
                    break
        return ctx

    def _attach_graph_candidates(self, protos: list[Proto]) -> list[Proto]:
        """把库中可能相同的已有实体作为额外的原型节点加入，参与同一套归并流程。"""
        if self.graph is None:
            return protos
        seen: dict[str, int] = {}
        out = list(protos)
        for p in protos:
            if is_literal_type(p.type):
                continue
            for cand in self.graph.find_candidates(p.name, p.type):
                if cand["id"] in seen:
                    continue
                g = Proto(idx=len(out), graph=cand)
                g.names[cand["name"]] += 1
                for alias in cand.get("aliases") or []:
                    g.names[alias] += 0
                if cand.get("type"):
                    g.types[cand["type"]] += 1
                seen[cand["id"]] = g.idx
                out.append(g)
        return out

    def _candidates(self, protos: list[Proto], n_local: int):
        """生成候选对。返回 (规则直接合并的, 需大模型判定的)。至少一方是本次新抽取的实体。"""
        auto, ambiguous = [], []
        for i in range(n_local):
            a = protos[i]
            if is_literal_type(a.type):
                continue
            for j in range(i + 1, len(protos)):
                b = protos[j]
                if is_literal_type(b.type) or not types_compatible(a.type, b.type):
                    continue
                why = None
                exact = False
                for na in a.names:
                    for nb in b.names:
                        if norm_key(na) == norm_key(nb):
                            exact = True
                        why = why or name_relation(na, nb)
                if exact:  # 与库中实体的名称或别名完全一致
                    auto.append((i, j, "exact"))
                elif why == "acronym":
                    auto.append((i, j, why))
                elif why:
                    ambiguous.append((i, j, why))
        return auto, ambiguous

    def _adjudicate(self, bb: Blackboard, protos: list[Proto], pairs: list[tuple[int, int, str]], contexts: dict[int, str]):
        lang = bb.schema.language
        for start in range(0, len(pairs), BATCH):
            batch = pairs[start : start + BATCH]
            items = []
            for k, (i, j, _) in enumerate(batch, 1):
                items.append(
                    {
                        "id": k,
                        "a": {"name": protos[i].name, "type": protos[i].type, "context": self._context(protos[i], contexts)},
                        "b": {"name": protos[j].name, "type": protos[j].type, "context": self._context(protos[j], contexts)},
                    }
                )
            data, _ = self.llm.chat_json(prompts.fusion_messages(lang, items))
            verdicts = {}
            for d in data.get("decisions", []) if isinstance(data.get("decisions"), list) else []:
                if isinstance(d, dict) and isinstance(d.get("id"), int):
                    verdicts[d["id"]] = (bool(d.get("same")), str(d.get("reason") or ""))
            for k, (i, j, _) in enumerate(batch, 1):
                same, reason = verdicts.get(k, (False, "未返回判定"))
                yield i, j, same, reason

    @staticmethod
    def _context(p: Proto, contexts: dict[int, str]) -> str:
        if p.graph is not None:
            desc = p.graph.get("description") or ""
            aliases = "、".join(p.graph.get("aliases") or [])
            return f"（图谱中已有实体）{desc} {('别名: ' + aliases) if aliases else ''}".strip()
        return contexts.get(p.idx, "")

    @staticmethod
    def _can_union(uf: UnionFind, protos: list[Proto], i: int, j: int) -> bool:
        """一个簇最多对齐到一个库中实体，避免把库里两个不同的实体间接合并。"""
        ri, rj = uf.find(i), uf.find(j)
        if ri == rj:
            return True
        graph_ids = set()
        for k, p in enumerate(protos):
            if p.graph is not None and uf.find(k) in (ri, rj):
                graph_ids.add(p.graph["id"])
        return len(graph_ids) <= 1

    # ------------------------------------------------------------------
    def _materialize(self, bb: Blackboard, protos: list[Proto], uf: UnionFind) -> None:
        clusters: dict[int, list[Proto]] = {}
        for k, p in enumerate(protos):
            clusters.setdefault(uf.find(k), []).append(p)

        bb.nodes, bb.mention_index = [], {}
        for members in clusters.values():
            local = [m for m in members if m.graph is None]
            if not local:
                continue  # 只含库中实体、没有新提及的簇不产生节点
            graph = next((m.graph for m in members if m.graph is not None), None)
            names: Counter = Counter()
            types: Counter = Counter()
            chunk_ids: list[int] = []
            for m in local:
                names.update(m.names)
                types.update(m.types)
                chunk_ids.extend(c for c in m.chunk_ids if c not in chunk_ids)
            canonical = graph["name"] if graph else self._canonical(names)
            etype = (graph.get("type") if graph else "") or (types.most_common(1)[0][0] if types else "")
            node = FusedEntity(
                id=f"n{len(bb.nodes) + 1}",
                name=canonical,
                type=etype,
                aliases=sorted(n for n in names if norm_key(n) != norm_key(canonical)),
                chunk_ids=sorted(chunk_ids),
                matched_graph_id=graph["id"] if graph else None,
            )
            bb.nodes.append(node)
            for n in names:
                bb.mention_index[norm_key(n)] = node.id

        bb.triples, bb.triple_index = [], {}
        for cid in sorted(bb.chunk_triples):
            for t in bb.chunk_triples[cid]:
                add_triple(bb, t.head, t.relation, t.tail, t.evidence, cid, "extract")

    @staticmethod
    def _canonical(names: Counter) -> str:
        """规范名：优先选最完整（最长）的写法，长度相同时选出现次数多的。"""
        return max(names, key=lambda n: (len(norm_key(n)), names[n], n))


def ensure_node(bb: Blackboard, mention: str, etype: str = "", chunk_id: int = 0) -> str:
    """取提及对应的节点 id；没有则新建节点（用于审核阶段新增或修正的三元组）。"""
    key = norm_key(mention)
    if key in bb.mention_index:
        return bb.mention_index[key]
    node = FusedEntity(id=f"n{len(bb.nodes) + 1}", name=mention, type=etype, chunk_ids=[chunk_id])
    bb.nodes.append(node)
    bb.mention_index[key] = node.id
    return node.id


def triple_key(schema: KGSchema, head_id: str, relation: str, tail_id: str) -> tuple[str, str, str]:
    rel = schema.relation(relation)
    if rel is not None and rel.symmetric and tail_id < head_id:
        head_id, tail_id = tail_id, head_id
    return head_id, relation, tail_id


def add_triple(
    bb: Blackboard,
    head: str,
    relation: str,
    tail: str,
    evidence: str,
    chunk_id: int,
    source: str,
) -> FusedTriple | None:
    """把提及级三元组映射到节点并去重。重复则返回 None。"""
    head_id = ensure_node(bb, head, chunk_id=chunk_id)
    tail_id = ensure_node(bb, tail, chunk_id=chunk_id)
    key = triple_key(bb.schema, head_id, relation, tail_id)
    if key in bb.triple_index:
        return None
    ft = FusedTriple(
        id=f"t{len(bb.triples) + 1}",
        head_id=head_id,
        relation=relation,
        tail_id=tail_id,
        head_mention=head,
        tail_mention=tail,
        evidence=evidence,
        chunk_id=chunk_id,
        source=source,  # type: ignore[arg-type]
    )
    bb.triple_index[key] = ft
    bb.triples.append(ft)
    return ft
