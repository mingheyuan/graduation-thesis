"""从 JSON 文件加载 Schema。"""
from __future__ import annotations

import json
from pathlib import Path

from .models import KGSchema


def load_schema(path: str | Path) -> KGSchema:
    with open(path, encoding="utf-8") as f:
        return KGSchema.model_validate(json.load(f))
