"""接口层的公共依赖：应用上下文、当前用户、权限校验。"""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config import Settings
from ..db.database import Database
from ..graph.base import GraphStore
from ..llm.client import LLMClient
from ..security import decode_token
from ..services.builder import BuildService


@dataclass
class AppContext:
    settings: Settings
    db: Database
    store: GraphStore
    llm: LLMClient
    builder: BuildService
    jwt_secret: str


def get_ctx(request: Request) -> AppContext:
    return request.app.state.ctx


_bearer = HTTPBearer(auto_error=False)


def current_user(
    cred: HTTPAuthorizationCredentials | None = Depends(_bearer), ctx: AppContext = Depends(get_ctx)
) -> dict:
    payload = decode_token(cred.credentials, ctx.jwt_secret) if cred else None
    user = ctx.db.get_user_by_id(int(payload["sub"])) if payload else None
    if user is None:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    return {"id": user["id"], "username": user["username"], "role": user["role"]}


def admin_user(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user
