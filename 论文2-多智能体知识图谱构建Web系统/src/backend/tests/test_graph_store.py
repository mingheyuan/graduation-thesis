"""图存储契约测试：内存实现与 Neo4j 实现必须表现一致。

Neo4j 测试会清空数据库，因此只在显式设置 NEO4J_TEST_URI（指向一个专用的测试实例）时运行：
    docker run --rm -d --name makg-neo4j-test -p 127.0.0.1:17688:7687 -e NEO4J_AUTH=neo4j/testpassword neo4j:5-community
    NEO4J_TEST_URI=bolt://127.0.0.1:17688 NEO4J_TEST_PASSWORD=testpassword pytest tests/test_graph_store.py
"""
import os

import pytest

from app.graph.memory import MemoryGraphStore

BACKENDS = ["memory"] + (["neo4j"] if os.environ.get("NEO4J_TEST_URI") else [])


@pytest.fixture(params=BACKENDS)
def store(request, tmp_path):
    if request.param == "memory":
        s = MemoryGraphStore(tmp_path / "graph.json")
    else:
        from app.graph.neo4j_store import Neo4jGraphStore

        s = Neo4jGraphStore(os.environ["NEO4J_TEST_URI"], os.environ.get("NEO4J_TEST_USER", "neo4j"),
                            os.environ["NEO4J_TEST_PASSWORD"])
        s.clear()
    yield s
    s.close()


@pytest.fixture
def sample(store):
    e = {
        "pku": store.create_entity("北京大学", "机构", ["北大", "Peking University"], doc_id="d1"),
        "lyh": store.create_entity("李彦宏", "人物", doc_id="d1"),
        "baidu": store.create_entity("百度", "机构", ["Baidu"], doc_id="d1"),
        "bj": store.create_entity("北京", "地点"),
        "mayun": store.create_entity("马云", "人物"),
    }
    store.add_relation(e["lyh"]["id"], "毕业院校", e["pku"]["id"], confidence=0.9, evidence="李彦宏毕业于北京大学")
    store.add_relation(e["baidu"]["id"], "创始人", e["lyh"]["id"])
    store.add_relation(e["baidu"]["id"], "总部地点", e["bj"]["id"], status="pending")
    return e


def test_entity_crud_and_search(store, sample):
    pku = sample["pku"]
    assert pku["aliases"] == ["北大", "Peking University"] and "北大" in pku["norm_keys"]
    assert store.get_entity(pku["id"])["name"] == "北京大学" and store.get_entity("nope") is None

    rows, total = store.search_entities("北")
    assert total == 2 and {r["name"] for r in rows} == {"北京大学", "北京"}
    assert store.search_entities("peking")[0][0]["name"] == "北京大学"  # 按别名、忽略大小写
    rows, total = store.search_entities(type="人物")
    assert total == 2 and rows[0]["name"] == "李彦宏" and rows[0]["degree"] == 2  # 度数高的在前
    assert len(store.search_entities(limit=2, offset=4)[0]) == 1

    upd = store.update_entity(pku["id"], name="北京大学（PKU）", aliases=["北大", "北京大学"], description="高校", add_doc_id="d2")
    assert upd["name"] == "北京大学（PKU）" and upd["aliases"] == ["北大", "北京大学"] and upd["doc_ids"] == ["d1", "d2"]
    assert store.update_entity("nope", name="x") is None

    assert store.delete_entity(sample["lyh"]["id"]) and not store.delete_entity(sample["lyh"]["id"])
    assert store.query_relations()[1] == 1  # 删除实体连带删除其关系


def test_relation_crud_and_query(store, sample):
    rel, created = store.add_relation(sample["baidu"]["id"], "创始人", sample["lyh"]["id"])
    assert not created and rel["head"] == "百度" and rel["tail"] == "李彦宏"  # 重复添加返回已有关系
    with pytest.raises(KeyError):
        store.add_relation("nope", "创始人", sample["lyh"]["id"])

    rows, total = store.query_relations(head="百度")
    assert total == 2 and {r["predicate"] for r in rows} == {"创始人", "总部地点"}
    assert store.query_relations(head="baidu", predicate="创始人")[1] == 1
    assert store.query_relations(tail="北大")[0][0]["head"] == "李彦宏"
    pending, n = store.query_relations(status="pending")
    assert n == 1 and pending[0]["tail_type"] == "地点"

    upd = store.update_relation(pending[0]["id"], status="accepted", reason="人工通过")
    assert upd["status"] == "accepted" and store.query_relations(status="pending")[1] == 0
    assert store.get_relation(pending[0]["id"])["reason"] == "人工通过"
    assert store.tails_of(sample["baidu"]["id"], "总部地点") == [{"id": sample["bj"]["id"], "name": "北京"}]
    assert store.delete_relation(pending[0]["id"]) and store.get_relation(pending[0]["id"]) is None


def test_neighbors_path_subgraph(store, sample):
    g = store.neighbors(sample["lyh"]["id"], depth=1)
    assert {n["name"] for n in g["nodes"]} == {"李彦宏", "北京大学", "百度"} and len(g["edges"]) == 2
    g2 = store.neighbors(sample["lyh"]["id"], depth=2)
    assert {n["name"] for n in g2["nodes"]} == {"李彦宏", "北京大学", "百度", "北京"} and len(g2["edges"]) == 3
    assert store.neighbors("nope") == {"nodes": [], "edges": []}

    path = store.shortest_path(sample["pku"]["id"], sample["bj"]["id"])
    assert [n["name"] for n in path["nodes"]] == ["北京大学", "李彦宏", "百度", "北京"]
    assert [e["predicate"] for e in path["edges"]] == ["毕业院校", "创始人", "总部地点"]
    assert store.shortest_path(sample["pku"]["id"], sample["mayun"]["id"]) is None
    assert store.shortest_path(sample["pku"]["id"], sample["bj"]["id"], max_hops=2) is None

    full = store.subgraph()
    assert len(full["nodes"]) == 4 and len(full["edges"]) == 3  # 孤立节点不出现在子图中
    assert len(store.subgraph(include_pending=False)["edges"]) == 2
    assert [e["predicate"] for e in store.subgraph(predicates=["创始人"])["edges"]] == ["创始人"]
    assert len(store.subgraph(types=["机构", "人物"])["edges"]) == 2
    assert len(store.subgraph(limit=2)["nodes"]) == 2


def test_merge_entities_migrates_relations(store, sample):
    dup = store.create_entity("北大", "机构", ["PKU"], doc_id="d9")
    store.add_relation(sample["lyh"]["id"], "毕业院校", dup["id"])  # 合并后与已有关系重复
    store.add_relation(sample["mayun"]["id"], "毕业院校", dup["id"])  # 合并后迁移
    store.add_relation(dup["id"], "总部地点", sample["bj"]["id"])
    store.add_relation(dup["id"], "简称", sample["pku"]["id"])  # 合并后成为自环
    merged = store.merge_entities(sample["pku"]["id"], dup["id"])
    assert merged["aliases"] == ["北大", "Peking University", "PKU"] and merged["doc_ids"] == ["d1", "d9"]
    assert store.get_entity(dup["id"]) is None
    rows, total = store.query_relations(tail="北京大学", predicate="毕业院校")
    assert total == 2 and {r["head"] for r in rows} == {"李彦宏", "马云"}
    assert store.query_relations(head="北京大学", predicate="总部地点")[1] == 1
    assert store.query_relations(predicate="简称")[1] == 0
    assert store.merge_entities(sample["pku"]["id"], "nope") is None


def test_find_candidates_for_fusion(store, sample):
    names = lambda rows: [r["name"] for r in rows]  # noqa: E731
    assert names(store.find_candidates("北大", "机构")) == ["北京大学"]  # 别名完全匹配
    assert names(store.find_candidates("北京大学医学部", "机构")) == ["北京大学"]  # 包含关系
    assert store.find_candidates("北京大学", "人物") == []  # 类型不兼容
    assert store.find_candidates("腾讯", "机构") == [] and store.find_candidates("2020年", "日期") == []
    # 精确查找按规范化键进行：忽略大小写、空白和书名号，类型不兼容时不返回
    assert [e["name"] for e in store.find_by_key("pekinguniversity")] == ["北京大学"]
    assert store.find_exact("《Peking  University》", "机构")["name"] == "北京大学"
    assert store.find_exact("北大", "人物") is None and store.find_exact("不存在") is None


def test_stats_export_clear(store, sample):
    st = store.stats()
    assert st["entities"] == 5 and st["relations"] == 2 and st["pending"] == 1
    assert st["entity_types"] == {"机构": 2, "人物": 2, "地点": 1} and st["predicates"]["创始人"] == 1
    data = store.export()
    assert len(data["entities"]) == 5 and len(data["relations"]) == 3 and {"head_id", "predicate", "tail_id"} <= set(data["relations"][0])
    store.clear()
    assert store.stats()["entities"] == 0 and store.export() == {"entities": [], "relations": []}


def test_memory_store_persists(tmp_path):
    s = MemoryGraphStore(tmp_path / "g.json")
    a, b = s.create_entity("A"), s.create_entity("B")
    s.add_relation(a["id"], "r", b["id"])
    s2 = MemoryGraphStore(tmp_path / "g.json")
    assert s2.stats()["entities"] == 2 and s2.query_relations()[0][0]["head"] == "A"
