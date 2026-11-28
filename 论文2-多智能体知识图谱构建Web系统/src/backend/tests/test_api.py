"""接口层集成测试：内存图存储 + 假模型，走通"登录 → 提交文本 → 自动构建 → 查询 → 管理 → 审核"。"""
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.database import Database
from app.graph.memory import MemoryGraphStore
from app.main import build_context, create_app

TEXT = "马云在杭州创办了阿里巴巴。马云毕业于杭州师范学院。"
REPLIES = {
    "实体抽取智能体": {"entities": [{"name": "马云", "type": "人物"}, {"name": "阿里巴巴", "type": "机构"},
                                 {"name": "杭州师范学院", "type": "机构"}, {"name": "杭州", "type": "地点"}]},
    "关系抽取智能体": {"triples": [
        {"head": "阿里巴巴", "relation": "创始人", "tail": "马云", "evidence": "马云在杭州创办了阿里巴巴"},
        {"head": "马云", "relation": "毕业院校", "tail": "杭州师范学院", "evidence": "马云毕业于杭州师范学院"},
        {"head": "阿里巴巴", "relation": "总部地点", "tail": "杭州", "evidence": "在杭州创办"},
        {"head": "马云", "relation": "出生地", "tail": "杭州", "evidence": "在杭州"},
    ], "new_entities": []},
    "知识审核智能体": {"reviews": [
        {"id": 1, "verdict": "accept", "confidence": 0.95, "reason": "原文明确"},
        {"id": 2, "verdict": "accept", "confidence": 0.95, "reason": "原文明确"},
        {"id": 3, "verdict": "accept", "confidence": 0.4, "reason": "只说在杭州创办，总部不确定"},
        {"id": 4, "verdict": "reject", "confidence": 0.9, "reason": "原文未提出生地"},
    ], "missing": []},
}


@pytest.fixture
def client(tmp_path, make_llm):
    settings = Settings(_env_file=None, data_dir=str(tmp_path), admin_username="admin", admin_password="admin-pass-1",
                        jwt_secret="test-secret", graph_backend="memory", llm_api_key="")

    def qa_router(messages):
        system = messages[0]["content"]
        if "问题分析模块" in system:
            return {"entities": ["马云"]}
        return {}

    llm, script = make_llm({**REPLIES, "unknown": qa_router})
    ctx = build_context(settings, store=MemoryGraphStore(), llm=llm, db=Database(":memory:"))
    with TestClient(create_app(ctx)) as c:
        c.script = script
        yield c


def login(client, username="admin", password="admin-pass-1") -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def wait_done(client, headers, task_id) -> dict:
    for _ in range(100):
        task = client.get(f"/api/tasks/{task_id}", headers=headers).json()
        if task["status"] in ("done", "failed"):
            return task
        time.sleep(0.05)
    raise AssertionError("任务未在限定时间内完成")


def schema_id(client, headers, name="通用百科（中文）") -> int:
    return next(s["id"] for s in client.get("/api/schemas", headers=headers).json() if s["name"] == name)


def test_auth_required_and_login(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/graph/stats").status_code == 401
    assert client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    headers = login(client)
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "admin"
    assert client.get("/api/graph/stats", headers={"Authorization": "Bearer bad.token"}).status_code == 401


def test_full_flow_build_query_manage_review(client):
    h = login(client)
    sid = schema_id(client, h)
    r = client.post("/api/tasks", headers=h, data={"schema_id": sid, "text": TEXT, "title": "马云", "options": "{}"})
    assert r.status_code == 201, r.text
    task = wait_done(client, h, r.json()["id"])
    assert task["status"] == "done", task["error"]
    assert task["stats"]["triples_accepted"] == 2 and task["stats"]["triples_pending"] == 1 and task["stats"]["triples_rejected"] == 1
    assert [m["sender"] for m in task["messages"]][:2] == ["coordinator", "entity_agent"]
    assert {a["status"] for a in task["audit_records"]} == {"accepted", "pending", "rejected"}

    # SSE 事件流：补发全部消息并以 done 结束
    with client.stream("GET", f"/api/tasks/{task['id']}/events", headers=h) as s:
        body = "".join(s.iter_text())
    assert body.count("event: message") == len(task["messages"]) and "event: done" in body

    # 统计与查询
    stats = client.get("/api/graph/stats", headers=h).json()
    assert stats["entities"] == 4 and stats["relations"] == 2 and stats["pending"] == 1
    ents = client.get("/api/graph/entities", headers=h, params={"q": "马"}).json()
    assert ents["total"] == 1 and ents["items"][0]["name"] == "马云"
    ma = ents["items"][0]["id"]
    detail = client.get(f"/api/graph/entities/{ma}", headers=h).json()
    assert {r["predicate"] for r in detail["relations"]} == {"创始人", "毕业院校"}
    assert len(client.get(f"/api/graph/neighbors/{ma}", headers=h, params={"depth": 2}).json()["nodes"]) == 4
    rels = client.get("/api/graph/relations", headers=h, params={"head": "阿里", "predicate": "创始人"}).json()
    assert rels["total"] == 1 and rels["items"][0]["evidence"] == "马云在杭州创办了阿里巴巴"
    school = client.get("/api/graph/entities", headers=h, params={"q": "师范"}).json()["items"][0]["id"]
    hz = client.get("/api/graph/entities", headers=h, params={"q": "杭州", "type": "地点"}).json()["items"][0]["id"]
    path = client.get("/api/graph/path", headers=h, params={"source": school, "target": hz}).json()
    assert path["found"] and [n["name"] for n in path["nodes"]] == ["杭州师范学院", "马云", "阿里巴巴", "杭州"]
    assert len(client.get("/api/graph/subgraph", headers=h, params={"include_pending": False}).json()["edges"]) == 2

    # 人工审核：通过待复核条目
    pending = client.get("/api/review/pending", headers=h).json()
    assert pending["total"] == 1 and pending["items"][0]["predicate"] == "总部地点"
    rid = pending["items"][0]["id"]
    assert client.post(f"/api/review/{rid}", headers=h, json={"action": "approve"}).status_code == 200
    assert client.get("/api/graph/stats", headers=h).json()["pending"] == 0
    assert client.post(f"/api/review/{rid}", headers=h, json={"action": "approve"}).status_code == 404
    records = client.get(f"/api/tasks/{task['id']}", headers=h).json()["audit_records"]
    assert next(a for a in records if a["relation"] == "总部地点")["decided_by"] == "admin"

    # 管理：新增、修改、合并、删除
    new = client.post("/api/graph/entities", headers=h, json={"name": "Jack Ma", "type": "人物"}).json()
    assert client.post("/api/graph/entities", headers=h, json={"name": "jack ma", "type": "人物"}).status_code == 409
    assert client.put(f"/api/graph/entities/{new['id']}", headers=h, json={"description": "英文名"}).json()["description"] == "英文名"
    merged = client.post("/api/graph/entities/merge", headers=h, json={"keep_id": ma, "remove_id": new["id"]}).json()
    assert merged["aliases"] == ["Jack Ma"] and client.get(f"/api/graph/entities/{new['id']}", headers=h).status_code == 404
    rel = client.post("/api/graph/relations", headers=h, json={"head_id": ma, "predicate": "出生地", "tail_id": hz})
    assert rel.status_code == 201 and rel.json()["source"] == "manual"
    assert client.post("/api/graph/relations", headers=h, json={"head_id": ma, "predicate": "出生地", "tail_id": hz}).status_code == 409
    assert client.post("/api/graph/relations", headers=h, json={"head_id": ma, "predicate": "x", "tail_id": ma}).status_code == 400
    assert client.put(f"/api/graph/relations/{rel.json()['id']}", headers=h, json={"predicate": "居住地"}).json()["predicate"] == "居住地"
    assert client.delete(f"/api/graph/relations/{rel.json()['id']}", headers=h).json() == {"ok": True}

    # 导出
    assert len(client.get("/api/graph/export", headers=h).json()["entities"]) == 4
    csv_text = client.get("/api/graph/export", headers=h, params={"format": "csv"}).text
    assert "head,predicate,tail" in csv_text and "阿里巴巴,创始人,马云" in csv_text

    # 再次提交相同文本：实体与库中已有实体对齐，不产生重复节点和重复关系
    r2 = client.post("/api/tasks", headers=h, data={"schema_id": sid, "text": TEXT, "options": "{}"})
    task2 = wait_done(client, h, r2.json()["id"])
    assert task2["stats"]["entities_created"] == 0 and task2["stats"]["relations_added"] == 0
    assert client.get("/api/graph/stats", headers=h).json()["entities"] == 4


def test_qa_uses_graph_triples(client):
    h = login(client)
    r = client.post("/api/tasks", headers=h, data={"schema_id": schema_id(client, h), "text": TEXT, "options": "{}"})
    wait_done(client, h, r.json()["id"])
    out = client.post("/api/graph/qa", headers=h, json={"question": "马云毕业于哪所学校？"}).json()
    assert out["keywords"] == ["马云"] and {e["predicate"] for e in out["edges"]} == {"创始人", "毕业院校"}
    answer_call = client.script.calls[-1][1]
    assert "(马云, 毕业院校, 杭州师范学院)" in answer_call[-1]["content"] and "总部地点" not in answer_call[-1]["content"]


def test_task_validation_and_upload(client):
    h = login(client)
    sid = schema_id(client, h)
    assert client.post("/api/tasks", headers=h, data={"schema_id": sid, "text": "  "}).status_code == 400
    assert client.post("/api/tasks", headers=h, data={"schema_id": 9999, "text": "x"}).status_code == 404
    assert client.post("/api/tasks", headers=h, data={"schema_id": sid, "text": "x" * 20001}).status_code == 400
    assert client.post("/api/tasks", headers=h, data={"schema_id": sid}, files={"file": ("a.exe", b"x")}).status_code == 400
    r = client.post("/api/tasks", headers=h, data={"schema_id": sid, "options": json.dumps({"audit": False})},
                    files={"file": ("马云.txt", TEXT.encode("gbk"))})
    assert r.status_code == 201
    task = wait_done(client, h, r.json()["id"])
    assert task["title"] == "马云.txt" and task["options"]["audit"] is False and task["stats"]["triples_accepted"] == 4


def test_schema_management_and_permissions(client):
    h = login(client)
    # 内置 Schema 入库时已补全默认字段，前端可以直接使用
    assert all({"examples", "guidelines", "language"} <= set(s["content"]) for s in client.get("/api/schemas", headers=h).json())
    custom = {"name": "测试", "language": "zh", "entity_types": [{"name": "人物"}],
              "relation_types": [{"name": "朋友", "domain": ["人物"], "range": ["人物"], "symmetric": True}]}
    created = client.post("/api/schemas", headers=h, json=custom)
    assert created.status_code == 201 and client.post("/api/schemas", headers=h, json=custom).status_code == 409
    sid = created.json()["id"]
    bad = {**custom, "name": "坏", "relation_types": [{"name": "r", "domain": ["不存在"]}]}
    assert client.post("/api/schemas", headers=h, json=bad).status_code == 422
    custom["description"] = "改过"
    assert client.put(f"/api/schemas/{sid}", headers=h, json=custom).json()["description"] == "改过"
    builtin = schema_id(client, h)
    assert client.delete(f"/api/schemas/{builtin}", headers=h).status_code == 400
    assert client.delete(f"/api/schemas/{sid}", headers=h).json() == {"ok": True}

    # 普通用户：可以查询和提交任务，不能改图谱、不能管理 Schema 和用户，看不到别人的任务
    assert client.post("/api/users", headers=h, json={"username": "alice", "password": "short"}).status_code == 422
    assert client.post("/api/users", headers=h, json={"username": "alice", "password": "alice-pass-1"}).status_code == 201
    assert client.post("/api/users", headers=h, json={"username": "alice", "password": "alice-pass-1"}).status_code == 409
    admin_task = client.post("/api/tasks", headers=h, data={"schema_id": builtin, "text": TEXT}).json()["id"]
    wait_done(client, h, admin_task)
    u = login(client, "alice", "alice-pass-1")
    assert client.get("/api/graph/stats", headers=u).status_code == 200
    assert client.post("/api/graph/entities", headers=u, json={"name": "x"}).status_code == 403
    assert client.post("/api/schemas", headers=u, json=custom).status_code == 403
    assert client.get("/api/users", headers=u).status_code == 403
    assert client.get(f"/api/tasks/{admin_task}", headers=u).status_code == 404
    assert client.get("/api/tasks", headers=u).json()["total"] == 0
    assert client.get("/api/tasks", headers=h).json()["total"] == 1
    info = client.get("/api/system/info", headers=u).json()
    assert info["llm_key_configured"] is False and "llm_api_key" not in info
