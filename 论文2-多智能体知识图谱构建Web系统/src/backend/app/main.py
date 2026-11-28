"""FastAPI 应用入口。启动：uvicorn app.main:app --port 8000"""
from __future__ import annotations

import json
import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api.deps import AppContext
from .api.routes import router
from .config import PROJECT_ROOT, Settings, get_settings
from .db.database import Database
from .graph.base import GraphStore
from .graph.memory import MemoryGraphStore
from .kg.models import KGSchema
from .llm.client import LLMClient
from .security import hash_password
from .services.builder import BuildService

log = logging.getLogger("makg")
BUILTIN_DIR = Path(__file__).parent / "builtin_schemas"
FRONTEND_DIST = PROJECT_ROOT / "src" / "frontend" / "dist"


def make_store(settings: Settings) -> GraphStore:
    if settings.graph_backend == "neo4j":
        from .graph.neo4j_store import Neo4jGraphStore

        return Neo4jGraphStore(settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password)
    return MemoryGraphStore(Path(settings.data_dir) / "graph.json")


def seed(db: Database, settings: Settings) -> None:
    """首次启动：写入内置 Schema，创建管理员账号。"""
    for path in sorted(BUILTIN_DIR.glob("*.json")):
        # 经数据模型校验并补全默认字段后再入库
        content = KGSchema.model_validate(json.loads(path.read_text(encoding="utf-8"))).model_dump()
        if db.get_schema_by_name(content["name"]) is None:
            db.save_schema(content, builtin=True)
    if db.get_user(settings.admin_username) is None:
        password = settings.admin_password
        generated = not password
        if generated:
            password = secrets.token_urlsafe(9)
        digest, salt = hash_password(password)
        db.create_user(settings.admin_username, digest, salt, "admin")
        if generated:
            # 未在 .env 中设置 ADMIN_PASSWORD 时随机生成，只在首次启动时打印一次
            print(f"[makg] 已创建管理员账号 {settings.admin_username}，初始密码：{password}（请妥善保存）", flush=True)


def build_context(settings: Settings, store: GraphStore | None = None, llm: LLMClient | None = None,
                  db: Database | None = None) -> AppContext:
    data_dir = Path(settings.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    db = db or Database(data_dir / "app.db")
    db.mark_interrupted()
    seed(db, settings)
    store = store or make_store(settings)
    llm = llm or LLMClient.from_settings(settings, cache_path=settings.llm_cache_path or str(data_dir / "llm_cache.jsonl"))
    builder = BuildService(db, store, llm, max_chunk_chars=settings.chunk_max_chars)
    return AppContext(settings=settings, db=db, store=store, llm=llm, builder=builder,
                      jwt_secret=settings.jwt_secret or secrets.token_hex(32))


def create_app(ctx: AppContext | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.ctx = ctx or build_context(get_settings())
        yield
        app.state.ctx.builder.shutdown()
        app.state.ctx.store.close()

    app = FastAPI(title="多智能体知识图谱自动构建系统", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in get_settings().cors_origins.split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    # 若前端已构建（npm run build），由后端直接托管静态文件，单进程即可运行整个系统
    if FRONTEND_DIST.is_dir():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            target = (FRONTEND_DIST / path).resolve()
            if path and target.is_file() and FRONTEND_DIST.resolve() in target.parents:
                return FileResponse(target)
            return FileResponse(FRONTEND_DIST / "index.html")

    return app


app = create_app()
