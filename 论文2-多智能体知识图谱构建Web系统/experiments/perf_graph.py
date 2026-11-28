"""图查询接口的性能测试：在万级节点规模的合成图上测量各查询接口的响应时间。

合成图：N 个实体、M 条关系（随机连边，固定种子）。通过 FastAPI 的进程内测试客户端调用真实接口
（含鉴权、参数校验、序列化），底层为 Neo4j。测试会清空目标数据库，请指向专用的测试实例：

    docker run --rm -d --name makg-neo4j-test -p 127.0.0.1:17688:7687 -e NEO4J_AUTH=neo4j/testpassword neo4j:5-community
    NEO4J_TEST_URI=bolt://127.0.0.1:17688 NEO4J_TEST_PASSWORD=testpassword python experiments/perf_graph.py
"""
from __future__ import annotations

import json
import os
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.db.database import Database  # noqa: E402
from app.graph.neo4j_store import Neo4jGraphStore  # noqa: E402
from app.llm.client import LLMClient  # noqa: E402
from app.main import build_context, create_app  # noqa: E402

N, M, SEED, REPEAT = 10000, 30000, 42, 100
TYPES = ["人物", "机构", "地点", "作品", "事件"]
PREDICATES = ["任职于", "位于", "作者", "参与", "隶属于", "毕业院校", "创始人", "配偶"]
SURNAMES = "赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜"
CHARS = "明华国建文志伟强军平东海云峰丽芳秀英敏静燕玲娟红霞梅兰春雪山川河湖林森宇宙星辰光辉"


def build_graph(store: Neo4jGraphStore) -> list[str]:
    rng = random.Random(SEED)
    store.clear()
    names = set()
    while len(names) < N:
        names.add(rng.choice(SURNAMES) + "".join(rng.choice(CHARS) for _ in range(rng.randint(2, 4))) + str(rng.randint(0, 999)))
    t0 = time.time()
    rows = [{"name": n, "type": rng.choice(TYPES)} for n in sorted(names)]
    # 批量写入（UNWIND），避免逐条往返
    from app.graph.base import keys_of, new_id, now_iso

    ents = [{"id": new_id(), "name": r["name"], "type": r["type"], "aliases": [], "description": "",
             "norm_keys": keys_of(r["name"], []), "doc_ids": [], "created_at": now_iso(), "updated_at": now_iso()} for r in rows]
    for i in range(0, N, 2000):
        store._run("UNWIND $rows AS row CREATE (e:Entity) SET e = row", rows=ents[i: i + 2000])
    ids = [e["id"] for e in ents]
    pairs = set()
    while len(pairs) < M:
        a, b = rng.sample(ids, 2)
        pairs.add((a, rng.choice(PREDICATES), b))
    rels = [{"h": h, "t": t, "p": p, "props": {"id": new_id(), "status": "accepted", "confidence": 0.9, "evidence": "",
                                              "reason": "", "source": "extract", "doc_id": None, "created_at": now_iso()}}
            for h, p, t in sorted(pairs)]
    for i in range(0, M, 2000):
        store._run("UNWIND $rows AS row MATCH (h:Entity {id: row.h}), (t:Entity {id: row.t}) "
                   "CREATE (h)-[r:REL {predicate: row.p}]->(t) SET r += row.props", rows=rels[i: i + 2000])
    print(f"合成图写入完成：{N} 个实体、{M} 条关系，用时 {time.time() - t0:.1f}s", flush=True)
    return ids


def measure(fn, repeat: int = REPEAT) -> dict:
    fn()  # 预热
    times = []
    for _ in range(repeat):
        t = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t) * 1000)
    times.sort()
    return {"median_ms": round(statistics.median(times), 1), "p95_ms": round(times[int(0.95 * len(times)) - 1], 1),
            "max_ms": round(times[-1], 1)}


def main() -> None:
    store = Neo4jGraphStore(os.environ["NEO4J_TEST_URI"], os.environ.get("NEO4J_TEST_USER", "neo4j"), os.environ["NEO4J_TEST_PASSWORD"])
    ids = build_graph(store)
    rng = random.Random(SEED + 1)
    settings = Settings(_env_file=None, data_dir=tempfile.mkdtemp(), admin_password="perf-test-pass", jwt_secret="perf",
                        graph_backend="neo4j", llm_api_key="")
    llm = LLMClient("http://unused", "unused", transport=lambda body: {"choices": [{"message": {"content": "{}"}}]})
    ctx = build_context(settings, store=store, llm=llm, db=Database(":memory:"))
    results = {}
    with TestClient(create_app(ctx)) as c:
        token = c.post("/api/auth/login", json={"username": "admin", "password": "perf-test-pass"}).json()["token"]
        h = {"Authorization": f"Bearer {token}"}

        def get(path, **params):
            r = c.get(path, headers=h, params=params)
            assert r.status_code == 200, r.text
            return r.json()

        cases = {
            "统计概览 /graph/stats": lambda: get("/api/graph/stats"),
            "实体检索（关键字） /graph/entities": lambda: get("/api/graph/entities", q=rng.choice(SURNAMES) + rng.choice(CHARS), size=20),
            "实体详情 /graph/entities/{id}": lambda: get(f"/api/graph/entities/{rng.choice(ids)}"),
            "1 跳邻域 /graph/neighbors": lambda: get(f"/api/graph/neighbors/{rng.choice(ids)}", depth=1),
            "2 跳邻域 /graph/neighbors": lambda: get(f"/api/graph/neighbors/{rng.choice(ids)}", depth=2),
            "最短路径 /graph/path": lambda: get("/api/graph/path", source=rng.choice(ids), target=rng.choice(ids)),
            "三元组查询 /graph/relations": lambda: get("/api/graph/relations", head=rng.choice(SURNAMES), predicate=rng.choice(PREDICATES), size=20),
            "子图（200 节点） /graph/subgraph": lambda: get("/api/graph/subgraph", limit=200),
        }
        for name, fn in cases.items():
            results[name] = measure(fn)
            print(f"{name:40s} {results[name]}", flush=True)
    out = {"entities": N, "relations": M, "seed": SEED, "repeat": REPEAT, "backend": "Neo4j 5 Community (Docker, heap 384m)",
           "note": "进程内调用 FastAPI 接口，时间含鉴权、查询与序列化", "results": results}
    path = ROOT / "experiments" / "results" / "perf_graph.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    # 应用退出时已关闭连接，这里重新连接后清理合成数据
    cleanup = Neo4jGraphStore(os.environ["NEO4J_TEST_URI"], os.environ.get("NEO4J_TEST_USER", "neo4j"), os.environ["NEO4J_TEST_PASSWORD"])
    cleanup.clear()
    cleanup.close()
    print("结果写入", path)


if __name__ == "__main__":
    main()
