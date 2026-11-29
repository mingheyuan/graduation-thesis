"""大模型后端：OpenAI 兼容接口（默认 DeepSeek），带落盘缓存。

- 密钥只从环境变量 / .env 读取，不写入任何文件。
- 每次调用的请求摘要、原始返回、耗时、token 用量写入缓存文件（JSONL）；再次遇到相同请求时直接读缓存，
  因此没有密钥也能重放实验。
- 缓存键里的模型名是规范名（DEEPSEEK_MODEL，默认 deepseek-flash）。经转发接口调用同一模型时，接口要求的
  模型名可能不同，用 DEEPSEEK_API_MODEL 指定；它只出现在请求里，不影响缓存键。每条记录另存接口主机名和
  接口返回的模型名，便于追溯某次调用实际走的是哪个接口。
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "deepseek-flash"


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


class LLM:
    def __init__(self, cache_path: str | Path, model: str | None = None, offline: bool = False, timeout: int = 60):
        load_env()
        self.model = model or os.environ.get("DEEPSEEK_MODEL", DEFAULT_MODEL)
        self.api_model = os.environ.get("DEEPSEEK_API_MODEL", self.model)
        self.base = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
        self.endpoint = self.base.split("//")[-1].split("/")[0]
        self.key = os.environ.get("DEEPSEEK_API_KEY", "")
        self.offline = offline or not self.key
        self.timeout = timeout
        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._cache: dict[str, dict] = {}
        if self.cache_path.exists():
            for line in self.cache_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self._cache[rec["key"]] = rec
        # calls / prompt_tokens / completion_tokens 只统计本次真实发出的调用；all_* 把命中缓存的调用也计入，表示该方案的总用量
        self.stats = {"calls": 0, "cache_hits": 0, "prompt_tokens": 0, "completion_tokens": 0, "all_calls": 0, "all_prompt_tokens": 0, "all_completion_tokens": 0}

    def _key(self, messages: list[dict], max_tokens: int, json_mode: bool, tag: str) -> str:
        blob = json.dumps({"m": self.model, "msgs": messages, "mt": max_tokens, "j": json_mode, "tag": tag}, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def chat(self, messages: list[dict], max_tokens: int = 400, json_mode: bool = True, tag: str = "") -> dict:
        """返回 {"content": str, "latency_ms": float, "cached": bool, "usage": {...}}。"""
        key = self._key(messages, max_tokens, json_mode, tag)
        with self._lock:
            hit = self._cache.get(key)
        if hit is not None:
            self.stats["cache_hits"] += 1
            self._count(hit.get("usage", {}))
            return {"content": hit["content"], "latency_ms": hit["latency_ms"], "cached": True, "usage": hit.get("usage", {})}
        if self.offline:
            raise RuntimeError("LLM 缓存未命中且处于离线模式（未设置 DEEPSEEK_API_KEY）。")
        body = {"model": self.api_model, "messages": messages, "temperature": 0, "max_tokens": max_tokens,
                "thinking": {"type": "disabled"}, "stream": False}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        last_err = None
        for attempt in range(5):
            t0 = time.perf_counter()
            try:
                r = requests.post(f"{self.base}/chat/completions", json=body, timeout=self.timeout,
                                  headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
                dt = (time.perf_counter() - t0) * 1000
                if r.status_code == 200:
                    js = r.json()
                    content = js["choices"][0]["message"].get("content") or ""
                    usage = js.get("usage", {})
                    rec = {"key": key, "tag": tag, "model": js.get("model", self.model), "content": content, "latency_ms": round(dt, 1),
                           "usage": {k: usage.get(k) for k in ("prompt_tokens", "completion_tokens", "prompt_cache_hit_tokens")},
                           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "endpoint": self.endpoint, "request": {"messages": messages, "max_tokens": max_tokens}}
                    with self._lock:
                        self._cache[key] = rec
                        with open(self.cache_path, "a", encoding="utf-8") as f:
                            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                        self.stats["calls"] += 1
                        self.stats["prompt_tokens"] += usage.get("prompt_tokens") or 0
                        self.stats["completion_tokens"] += usage.get("completion_tokens") or 0
                        self._count(usage)
                    return {"content": content, "latency_ms": dt, "cached": False, "usage": rec["usage"]}
                last_err = f"HTTP {r.status_code}: {r.text[:200]}"
                if r.status_code in (400, 401, 402):
                    break
            except requests.RequestException as e:
                last_err = repr(e)
            time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"LLM 调用失败：{last_err}")

    def _count(self, usage: dict) -> None:
        self.stats["all_calls"] += 1
        self.stats["all_prompt_tokens"] += usage.get("prompt_tokens") or 0
        self.stats["all_completion_tokens"] += usage.get("completion_tokens") or 0

    def chat_json(self, messages: list[dict], max_tokens: int = 400, tag: str = "") -> tuple[dict, dict]:
        out = self.chat(messages, max_tokens=max_tokens, json_mode=True, tag=tag)
        return parse_json(out["content"]), out


def parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        i, j = text.find("{"), text.rfind("}")
        if i >= 0 and j > i:
            try:
                return json.loads(text[i:j + 1])
            except json.JSONDecodeError:
                pass
    return {}
