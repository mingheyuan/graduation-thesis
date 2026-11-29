"""实验脚本的公共部分：加载配置、构造带缓存的大模型客户端、选取小样本示例。"""
from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "backend"))
sys.path.insert(0, str(ROOT / "experiments"))

from app.config import get_settings  # noqa: E402
from app.kg.models import Example, ExampleEntity, ExampleTriple, KGSchema  # noqa: E402
from app.kg.schema_store import load_schema  # noqa: E402
from app.llm.client import LLMClient  # noqa: E402

from datasets import Sample  # noqa: E402

SEED = 42
# 实验请求中使用的模型名与解码相关参数固定写在这里（它们是缓存键的一部分），不随 .env 变化。
# "deepseek-chat" 是 DeepSeek 接口的兼容别名，实验期间服务端由 deepseek-flash
# （DeepSeek-V4.1-Flash）应答，见缓存记录中的 model 字段。
EXPERIMENT_MODEL = "deepseek-chat"
# 2026-11-29 起的补充实验经由一个 OpenAI 兼容的中转接口调用同一个模型，它在那里的名字不同；
# 用环境变量 MAKG_WIRE_MODEL 指定实际发送的模型名，缓存键仍按 EXPERIMENT_MODEL 计算。
WIRE_MODEL = os.environ.get("MAKG_WIRE_MODEL", "")
EXPERIMENT_EXTRA_BODY = {"thinking": {"type": "disabled"}}
CACHE_DIR = ROOT / "experiments" / "cache"
RESULTS_DIR = ROOT / "experiments" / "results"


def make_llm(cache_name: str) -> LLMClient:
    """每组实验一个缓存文件；缓存只含"请求哈希 → 响应"，可以公开。"""
    settings = get_settings()
    llm = LLMClient.from_settings(settings, cache_path=str(CACHE_DIR / f"{cache_name}.jsonl"))
    llm.model, llm.extra_body, llm.wire_model = EXPERIMENT_MODEL, EXPERIMENT_EXTRA_BODY, WIRE_MODEL
    llm.stream = os.environ.get("MAKG_STREAM") == "1"       # 流式接收，缓存键不变
    # 中转接口的单次输出上限（131072）远高于官方接口（8192），模型输出失控时会一直生成下去；
    # 经中转接口调用时用 MAKG_WIRE_MAX_TOKENS=8192 把上限设成与官方接口相同
    llm.wire_max_tokens = int(os.environ.get("MAKG_WIRE_MAX_TOKENS", "0"))
    # MAKG_CACHE_ONLY=1：只读缓存，不发出任何 API 请求（复现论文结果时使用，无需密钥）
    llm.cache_only = os.environ.get("MAKG_CACHE_ONLY") == "1"
    return llm


def schema_with_examples(
    name: str, train: list[Sample], k_per_relation: int = 1, seed: int = SEED, max_examples: int = 12
) -> KGSchema:
    """加载 Schema，并从训练集中为每种关系随机选 k 个示例句（固定种子，按贪心覆盖去重），
    总数不超过 max_examples（按 Schema 中关系的先后顺序选取）。

    示例对所有被比较的系统完全相同，只是按各智能体的输出格式分别渲染。
    """
    schema = load_schema(ROOT / "data" / "schemas" / f"{name}.json")
    rng = random.Random(seed)
    pool = [s for s in train if s.triples]
    rng.shuffle(pool)
    chosen: list[Sample] = []
    covered: dict[str, int] = {}
    for rel in schema.relation_types:
        if len(chosen) >= max_examples:
            break
        if covered.get(rel.name, 0) >= k_per_relation:
            continue
        for s in pool:
            if s in chosen or len(s.text) > 400:
                continue
            if any(r == rel.name for _, r, _ in s.triples):
                chosen.append(s)
                for _, r, _ in s.triples:
                    covered[r] = covered.get(r, 0) + 1
                break
    schema.examples = [to_example(s) for s in chosen]
    schema_ids = [s.id for s in chosen]
    (ROOT / "data" / "splits").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "splits" / f"{name}_fewshot.json").write_text(
        json.dumps({"seed": seed, "ids": schema_ids}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return schema


def to_example(s: Sample) -> Example:
    seen, ents = set(), []
    for n, t in s.entities:
        if (n, t) not in seen:
            seen.add((n, t))
            ents.append(ExampleEntity(name=n, type=t))
    seen_t, triples = set(), []
    for h, r, t in s.triples:
        if (h, r, t) not in seen_t:
            seen_t.add((h, r, t))
            triples.append(ExampleTriple(head=h, relation=r, tail=t))
    return Example(text=s.text, entities=ents, triples=triples)
