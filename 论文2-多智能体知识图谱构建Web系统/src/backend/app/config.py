"""系统配置：全部来自环境变量或项目根目录的 .env 文件，密钥不写入代码。"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录（论文2-…/），.env 放在这里
PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # —— 大模型（OpenAI 兼容接口）——
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-flash"
    llm_api_key: str = ""
    # 透传给接口的额外请求体字段（JSON 字符串），DeepSeek 用它关闭思考模式
    llm_extra_body: str = '{"thinking": {"type": "disabled"}}'
    llm_timeout: float = 120.0
    llm_max_retries: int = 4
    llm_cache_path: str = ""  # 为空则不缓存

    # —— 图数据库 ——
    graph_backend: str = "memory"  # memory | neo4j
    neo4j_uri: str = "bolt://127.0.0.1:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""

    # —— Web 服务 ——
    data_dir: str = str(BACKEND_ROOT / "var")
    jwt_secret: str = ""  # 为空时启动时随机生成（重启后令牌失效）
    jwt_expire_hours: int = 24
    admin_username: str = "admin"
    admin_password: str = ""  # 首次启动时用于创建管理员；为空则随机生成并打印一次
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_text_chars: int = 20000

    # —— 流水线 ——
    chunk_max_chars: int = Field(default=800, ge=100)
    pipeline_workers: int = Field(default=4, ge=1)

    @property
    def llm_extra_body_dict(self) -> dict:
        return json.loads(self.llm_extra_body) if self.llm_extra_body.strip() else {}


@lru_cache
def get_settings() -> Settings:
    return Settings()
