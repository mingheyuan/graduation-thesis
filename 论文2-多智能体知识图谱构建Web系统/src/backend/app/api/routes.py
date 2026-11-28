"""REST 接口。路径与职责见 docs/总体设计.md 第 5 节。"""
from __future__ import annotations

import asyncio
import csv
import io
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field, ValidationError

from ..kg.models import KGSchema
from ..pipeline.blackboard import AGENT_LABELS, BuildOptions
from ..security import create_token, hash_password, verify_password
from ..services.qa import answer_question
from .deps import AppContext, admin_user, current_user, get_ctx

router = APIRouter(prefix="/api")


# ===========================================================================
# 认证与用户
# ===========================================================================
class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_\-]+$")
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="user", pattern="^(admin|user)$")


@router.post("/auth/login")
def login(body: LoginIn, ctx: AppContext = Depends(get_ctx)):
    user = ctx.db.get_user(body.username)
    if user is None or not verify_password(body.password, user["password_hash"], user["salt"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_token(user["id"], user["username"], user["role"], ctx.jwt_secret, ctx.settings.jwt_expire_hours)
    return {"token": token, "user": {"id": user["id"], "username": user["username"], "role": user["role"]}}


@router.get("/auth/me")
def me(user: dict = Depends(current_user)):
    return user


@router.get("/users")
def list_users(_: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    return ctx.db.list_users()


@router.post("/users", status_code=201)
def create_user(body: UserIn, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    if ctx.db.get_user(body.username):
        raise HTTPException(status_code=409, detail="用户名已存在")
    digest, salt = hash_password(body.password)
    uid = ctx.db.create_user(body.username, digest, salt, body.role)
    return {"id": uid, "username": body.username, "role": body.role}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, admin: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="不能删除当前登录的账号")
    ctx.db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    return {"ok": True}


# ===========================================================================
# Schema
# ===========================================================================
def _validate_schema(content: dict) -> dict:
    try:
        schema = KGSchema.model_validate(content)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=f"Schema 格式不正确：{exc.errors()[0]['msg']}") from None
    if not schema.entity_types or not schema.relation_types:
        raise HTTPException(status_code=422, detail="Schema 至少需要一个实体类型和一个关系类型")
    types = set(schema.entity_type_names())
    for rel in schema.relation_types:
        unknown = [t for t in [*rel.domain, *rel.range] if t not in types]
        if unknown:
            raise HTTPException(status_code=422, detail=f"关系「{rel.name}」引用了未定义的实体类型：{'、'.join(unknown)}")
    return schema.model_dump()


@router.get("/schemas")
def list_schemas(_: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    return ctx.db.list_schemas()


@router.post("/schemas", status_code=201)
def create_schema(content: dict, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    content = _validate_schema(content)
    if ctx.db.get_schema_by_name(content["name"]):
        raise HTTPException(status_code=409, detail="已存在同名 Schema")
    return ctx.db.get_schema(ctx.db.save_schema(content))


@router.put("/schemas/{schema_id}")
def update_schema(schema_id: int, content: dict, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    if ctx.db.get_schema(schema_id) is None:
        raise HTTPException(status_code=404, detail="Schema 不存在")
    content = _validate_schema(content)
    other = ctx.db.get_schema_by_name(content["name"])
    if other and other["id"] != schema_id:
        raise HTTPException(status_code=409, detail="已存在同名 Schema")
    ctx.db.save_schema(content, schema_id=schema_id)
    return ctx.db.get_schema(schema_id)


@router.delete("/schemas/{schema_id}")
def delete_schema(schema_id: int, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    row = ctx.db.get_schema(schema_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Schema 不存在")
    if row["builtin"]:
        raise HTTPException(status_code=400, detail="内置 Schema 不能删除")
    ctx.db.delete_schema(schema_id)
    return {"ok": True}


# ===========================================================================
# 构建任务
# ===========================================================================
def _decode_upload(raw: bytes) -> str:
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail="无法识别文件编码，请使用 UTF-8 或 GBK 编码的文本文件")


@router.post("/tasks", status_code=201)
async def create_task(
    schema_id: int = Form(...),
    title: str = Form(""),
    text: str = Form(""),
    options: str = Form("{}"),
    file: UploadFile | None = File(None),
    user: dict = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
):
    if file is not None and file.filename:
        if not file.filename.lower().endswith((".txt", ".md")):
            raise HTTPException(status_code=400, detail="只支持 .txt 或 .md 文件")
        raw = await file.read(ctx.settings.max_text_chars * 4 + 1)
        text = _decode_upload(raw)
        title = title or file.filename
    text = text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="请输入文本或上传文件")
    if len(text) > ctx.settings.max_text_chars:
        raise HTTPException(status_code=400, detail=f"文本过长（{len(text)} 字），上限为 {ctx.settings.max_text_chars} 字")
    schema_row = ctx.db.get_schema(schema_id)
    if schema_row is None:
        raise HTTPException(status_code=404, detail="Schema 不存在")
    try:
        opts = BuildOptions.model_validate({**json.loads(options or "{}"), "workers": ctx.settings.pipeline_workers})
    except (ValueError, ValidationError):
        raise HTTPException(status_code=422, detail="构建选项格式不正确") from None
    title = (title or text[:20]).strip()[:80]
    task_id = ctx.builder.submit(user["id"], title, text, schema_row, opts)
    return {"id": task_id, "status": "queued"}


def _own_task(ctx: AppContext, user: dict, task_id: str) -> dict:
    task = ctx.db.get_task(task_id)
    if task is None or (user["role"] != "admin" and task["user_id"] != user["id"]):
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.get("/tasks")
def list_tasks(page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=100),
               user: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    uid = None if user["role"] == "admin" else user["id"]
    items, total = ctx.db.list_tasks(uid, size, (page - 1) * size)
    return {"items": items, "total": total}


@router.get("/tasks/{task_id}")
def get_task(task_id: str, user: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    task = _own_task(ctx, user, task_id)
    return {**task, "messages": ctx.db.list_messages(task_id), "audit_records": ctx.db.list_audit_records(task_id),
            "agent_labels": AGENT_LABELS}


@router.get("/tasks/{task_id}/events")
async def task_events(task_id: str, user: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    """SSE：先补发已有消息，再持续推送新消息，任务结束时发送 done 事件。"""
    _own_task(ctx, user, task_id)

    async def stream():
        last = 0
        while True:
            task = ctx.db.get_task(task_id)
            for msg in ctx.db.list_messages(task_id, last):
                last = msg["seq"]
                yield f"event: message\ndata: {json.dumps(msg, ensure_ascii=False)}\n\n"
            if task is None or task["status"] in ("done", "failed"):
                final = {"status": task["status"] if task else "failed", "stats": task["stats"] if task else {},
                         "error": task["error"] if task else "任务不存在"}
                yield f"event: done\ndata: {json.dumps(final, ensure_ascii=False)}\n\n"
                return
            yield f"event: status\ndata: {json.dumps({'status': task['status']})}\n\n"
            await asyncio.sleep(0.6)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ===========================================================================
# 图谱查询
# ===========================================================================
@router.get("/graph/stats")
def graph_stats(_: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    return ctx.store.stats()


@router.get("/graph/subgraph")
def graph_subgraph(types: str = "", predicates: str = "", limit: int = Query(200, ge=1, le=1000),
                   include_pending: bool = True, _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    split = lambda s: [x for x in s.split(",") if x]  # noqa: E731
    return ctx.store.subgraph(split(types), split(predicates), limit, include_pending)


@router.get("/graph/entities")
def search_entities(q: str = "", type: str = "", page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=200),
                    _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    items, total = ctx.store.search_entities(q, type, size, (page - 1) * size)
    return {"items": items, "total": total}


@router.get("/graph/entities/{entity_id}")
def get_entity(entity_id: str, _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    entity = ctx.store.get_entity(entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail="实体不存在")
    graph = ctx.store.neighbors(entity_id, depth=1, limit=500)
    return {**entity, "relations": graph["edges"]}


@router.get("/graph/neighbors/{entity_id}")
def neighbors(entity_id: str, depth: int = Query(1, ge=1, le=3), limit: int = Query(200, ge=1, le=1000),
              _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    if ctx.store.get_entity(entity_id) is None:
        raise HTTPException(status_code=404, detail="实体不存在")
    return ctx.store.neighbors(entity_id, depth, limit)


@router.get("/graph/path")
def shortest_path(source: str, target: str, max_hops: int = Query(6, ge=1, le=10),
                  _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    if ctx.store.get_entity(source) is None or ctx.store.get_entity(target) is None:
        raise HTTPException(status_code=404, detail="实体不存在")
    path = ctx.store.shortest_path(source, target, max_hops)
    return {"found": path is not None, **(path or {"nodes": [], "edges": []})}


@router.get("/graph/relations")
def query_relations(head: str = "", predicate: str = "", tail: str = "", status: str = "",
                    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=200),
                    _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    items, total = ctx.store.query_relations(head, predicate, tail, status, size, (page - 1) * size)
    return {"items": items, "total": total}


class QuestionIn(BaseModel):
    question: str = Field(min_length=2, max_length=300)


@router.post("/graph/qa")
def graph_qa(body: QuestionIn, _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    return answer_question(ctx.llm, ctx.store, body.question)


# ===========================================================================
# 图谱管理（管理员）
# ===========================================================================
class EntityIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    type: str = Field(default="", max_length=50)
    aliases: list[str] = Field(default_factory=list, max_length=50)
    description: str = Field(default="", max_length=2000)


class EntityPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    type: str | None = Field(default=None, max_length=50)
    aliases: list[str] | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=2000)


class MergeIn(BaseModel):
    keep_id: str
    remove_id: str


class RelationIn(BaseModel):
    head_id: str
    predicate: str = Field(min_length=1, max_length=100)
    tail_id: str
    evidence: str = Field(default="", max_length=1000)


class RelationPatch(BaseModel):
    predicate: str | None = Field(default=None, min_length=1, max_length=100)
    evidence: str | None = Field(default=None, max_length=1000)


@router.post("/graph/entities", status_code=201)
def create_entity(body: EntityIn, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    if ctx.store.find_exact(body.name, body.type):
        raise HTTPException(status_code=409, detail="已存在同名同类型的实体")
    return ctx.store.create_entity(body.name.strip(), body.type, body.aliases, body.description)


@router.put("/graph/entities/{entity_id}")
def update_entity(entity_id: str, body: EntityPatch, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    entity = ctx.store.update_entity(entity_id, **body.model_dump())
    if entity is None:
        raise HTTPException(status_code=404, detail="实体不存在")
    return entity


@router.delete("/graph/entities/{entity_id}")
def delete_entity(entity_id: str, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    if not ctx.store.delete_entity(entity_id):
        raise HTTPException(status_code=404, detail="实体不存在")
    return {"ok": True}


@router.post("/graph/entities/merge")
def merge_entities(body: MergeIn, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    merged = ctx.store.merge_entities(body.keep_id, body.remove_id)
    if merged is None:
        raise HTTPException(status_code=400, detail="实体不存在，或试图把实体与自身合并")
    return merged


@router.post("/graph/relations", status_code=201)
def create_relation(body: RelationIn, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    if body.head_id == body.tail_id:
        raise HTTPException(status_code=400, detail="头实体和尾实体不能相同")
    try:
        rel, created = ctx.store.add_relation(body.head_id, body.predicate.strip(), body.tail_id,
                                              evidence=body.evidence, source="manual", reason="人工录入")
    except KeyError:
        raise HTTPException(status_code=404, detail="头实体或尾实体不存在") from None
    if not created:
        raise HTTPException(status_code=409, detail="该三元组已存在")
    return rel


@router.put("/graph/relations/{relation_id}")
def update_relation(relation_id: str, body: RelationPatch, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    rel = ctx.store.update_relation(relation_id, **body.model_dump())
    if rel is None:
        raise HTTPException(status_code=404, detail="关系不存在")
    return rel


@router.delete("/graph/relations/{relation_id}")
def delete_relation(relation_id: str, _: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    if not ctx.store.delete_relation(relation_id):
        raise HTTPException(status_code=404, detail="关系不存在")
    return {"ok": True}


@router.get("/graph/export")
def export_graph(format: str = Query("json", pattern="^(json|csv)$"), kind: str = Query("relations", pattern="^(entities|relations)$"),
                 _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    data = ctx.store.export()
    if format == "json":
        return data
    names = {e["id"]: e["name"] for e in data["entities"]}
    buf = io.StringIO()
    writer = csv.writer(buf)
    if kind == "entities":
        writer.writerow(["id", "name", "type", "aliases", "description"])
        for e in data["entities"]:
            writer.writerow([e["id"], e["name"], e["type"], "|".join(e["aliases"]), e["description"]])
    else:
        writer.writerow(["head", "predicate", "tail", "status", "confidence", "evidence"])
        for r in data["relations"]:
            writer.writerow([names.get(r["head_id"], ""), r["predicate"], names.get(r["tail_id"], ""), r["status"],
                             r.get("confidence") if r.get("confidence") is not None else "", r.get("evidence") or ""])
    return PlainTextResponse("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{kind}.csv"'})


# ===========================================================================
# 人工审核
# ===========================================================================
class ReviewIn(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")


@router.get("/review/pending")
def pending_reviews(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=200),
                    _: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    items, total = ctx.store.query_relations(status="pending", limit=size, offset=(page - 1) * size)
    return {"items": items, "total": total}


@router.post("/review/{relation_id}")
def decide_review(relation_id: str, body: ReviewIn, admin: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    rel = ctx.store.get_relation(relation_id)
    if rel is None or rel["status"] != "pending":
        raise HTTPException(status_code=404, detail="待复核条目不存在")
    if body.action == "approve":
        ctx.store.update_relation(relation_id, status="accepted", reason=f"人工复核通过（{admin['username']}）。" + (rel.get("reason") or ""))
        ctx.db.decide_audit_record(relation_id, "accepted", admin["username"])
    else:
        ctx.store.delete_relation(relation_id)
        ctx.db.decide_audit_record(relation_id, "rejected", admin["username"])
    return {"ok": True}


# ===========================================================================
# 系统
# ===========================================================================
@router.get("/system/info")
def system_info(_: dict = Depends(current_user), ctx: AppContext = Depends(get_ctx)):
    s = ctx.settings
    return {
        "llm_base_url": s.llm_base_url,
        "llm_model": s.llm_model,
        "llm_key_configured": bool(s.llm_api_key),
        "graph_backend": s.graph_backend,
        "max_text_chars": s.max_text_chars,
        "chunk_max_chars": s.chunk_max_chars,
        "llm_usage": ctx.llm.usage.as_dict(),
        "agent_labels": AGENT_LABELS,
    }


@router.post("/system/llm-test")
def llm_test(_: dict = Depends(admin_user), ctx: AppContext = Depends(get_ctx)):
    try:
        resp = ctx.llm.chat([{"role": "user", "content": "请只回复两个字：正常"}], json_mode=False, max_tokens=16,
                            cache_salt="llm-test")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": str(exc)[:300]}
    return {"ok": True, "reply": resp.content.strip()[:50], "model": resp.model}
