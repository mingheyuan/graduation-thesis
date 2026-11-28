import json
import re

import pytest

from app.kg.models import EntityType, KGSchema, RelationType
from app.llm.client import LLMClient


@pytest.fixture
def schema() -> KGSchema:
    return KGSchema(
        name="test",
        language="zh",
        entity_types=[EntityType(name="人物"), EntityType(name="机构"), EntityType(name="地点"), EntityType(name="日期")],
        relation_types=[
            RelationType(name="毕业院校", domain=["人物"], range=["机构"]),
            RelationType(name="出生地", domain=["人物"], range=["地点"], functional=True),
            RelationType(name="创始人", domain=["机构"], range=["人物"]),
            RelationType(name="配偶", domain=["人物"], range=["人物"], symmetric=True),
        ],
    )


class ScriptedLLM:
    """按提示词中的角色关键字返回预设 JSON 的假模型，并记录每次调用。"""

    def __init__(self, replies: dict):
        self.replies = replies  # 关键字 -> dict 或 callable(messages) -> dict
        self.calls: list[tuple[str, list[dict]]] = []

    def __call__(self, body: dict) -> dict:
        messages = body["messages"]
        system = messages[0]["content"]
        m = re.search(r'中的"(.+?)"', system[:60])
        role = m.group(1) if m else ("知识图谱构建助手" if "知识图谱构建助手" in system[:30] else "unknown")
        if role == "关系抽取智能体" and len(messages) > 2 and "可能被你遗漏" in messages[-1]["content"]:
            role = "supplement"
        self.calls.append((role, messages))
        reply = self.replies.get(role, {})
        if callable(reply):
            reply = reply(messages)
        return {
            "choices": [{"message": {"content": json.dumps(reply, ensure_ascii=False)}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            "model": "fake",
        }


@pytest.fixture
def make_llm():
    def _make(replies: dict, cache=None) -> tuple[LLMClient, ScriptedLLM]:
        script = ScriptedLLM(replies)
        return LLMClient("http://fake", "fake", transport=script, cache=cache), script

    return _make
