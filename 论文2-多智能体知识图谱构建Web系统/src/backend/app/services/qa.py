"""基于图谱的自然语言问答：从问题中识别实体 → 检索相关子图 → 让大模型依据子图作答。"""
from __future__ import annotations

from ..graph.base import GraphStore
from ..llm.client import LLMClient

KEYWORD_PROMPT = """你是知识图谱问答系统的问题分析模块。请从用户问题中找出需要到知识图谱里检索的实体名称（人名、机构名、地名、作品名等专有名词）。
只输出一个 JSON 对象：{"entities": ["实体名1", "实体名2"]}；问题中没有具体实体时输出 {"entities": []}。"""

ANSWER_PROMPT = """你是知识图谱问答助手。请只依据下面给出的知识图谱三元组回答用户的问题。
要求：
1. 答案必须能从给出的三元组中得出，不要使用三元组之外的知识；
2. 如果三元组不足以回答，请直接说"图谱中没有找到相关信息"，不要猜测；
3. 回答简洁，用中文；可以指出依据的是哪些三元组。"""


def answer_question(llm: LLMClient, store: GraphStore, question: str, max_triples: int = 80) -> dict:
    data, _ = llm.chat_json([
        {"role": "system", "content": KEYWORD_PROMPT},
        {"role": "user", "content": question},
    ])
    keywords = [str(k).strip() for k in data.get("entities", []) if str(k).strip()][:5] if isinstance(data.get("entities"), list) else []

    matched: dict[str, dict] = {}
    for kw in keywords:
        for e in store.search_entities(kw, limit=3)[0]:
            matched.setdefault(e["id"], e)

    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    for eid in matched:
        g = store.neighbors(eid, depth=1, limit=60)
        for n in g["nodes"]:
            nodes.setdefault(n["id"], n)
        for r in g["edges"]:
            if r["status"] == "accepted":
                edges.setdefault(r["id"], r)
    triples = list(edges.values())[:max_triples]

    if not triples:
        return {"answer": "图谱中没有找到相关信息。", "keywords": keywords, "matched": list(matched.values()),
                "nodes": list(nodes.values()), "edges": []}

    facts = "\n".join(f"- ({t['head']}, {t['predicate']}, {t['tail']})" for t in triples)
    resp = llm.chat(
        [
            {"role": "system", "content": ANSWER_PROMPT},
            {"role": "user", "content": f"知识图谱三元组：\n{facts}\n\n问题：{question}"},
        ],
        json_mode=False,
    )
    return {"answer": resp.content.strip(), "keywords": keywords, "matched": list(matched.values()),
            "nodes": list(nodes.values()), "edges": triples}
