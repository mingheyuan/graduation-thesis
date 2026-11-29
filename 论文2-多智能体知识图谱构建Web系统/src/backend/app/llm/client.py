"""OpenAI 兼容的大模型客户端：带磁盘缓存、重试和 JSON 解析。

缓存以请求内容的 SHA-256 为键，只保存"键 → 响应"，不保存请求原文，
因此缓存文件可以随实验结果一起公开，而不会泄露受许可限制的数据集文本。
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import httpx


@dataclass
class LLMResponse:
    content: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0  # 服务端前缀缓存命中的输入 token 数
    from_cache: bool = False  # 是否来自本地磁盘缓存
    model: str = ""
    fingerprint: str = ""


RUNAWAY_TOKENS = 8192   # DeepSeek 官方接口单次输出的上限


@dataclass
class Usage:
    """累计调用统计（线程安全）。"""

    calls: int = 0
    cache_hits: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    # 输出达到 RUNAWAY_TOKENS 的调用视为"输出失控"（模型陷入重复，一直生成到服务端的长度上限）。
    # 不同服务端的上限不同，统计费用时按 RUNAWAY_TOKENS 封顶，使不同接入方式下的数字可比。
    runaway_calls: int = 0
    completion_tokens_capped: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, r: LLMResponse) -> None:
        with self._lock:
            self.calls += 1
            self.cache_hits += int(r.from_cache)
            self.prompt_tokens += r.prompt_tokens
            self.completion_tokens += r.completion_tokens
            self.cached_tokens += r.cached_tokens
            self.runaway_calls += int(r.completion_tokens >= RUNAWAY_TOKENS)
            self.completion_tokens_capped += min(r.completion_tokens, RUNAWAY_TOKENS)

    def as_dict(self) -> dict:
        return {
            "calls": self.calls,
            "local_cache_hits": self.cache_hits,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "server_cached_tokens": self.cached_tokens,
            "runaway_calls": self.runaway_calls,
            "completion_tokens_capped": self.completion_tokens_capped,
        }


class JsonlCache:
    """追加写入的 JSONL 缓存：每行 {"key":…, "content":…, "usage":…}。"""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._data: dict[str, dict] = {}
        if self.path.exists():
            with self.path.open(encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        rec = json.loads(line)
                        self._data[rec["key"]] = rec

    def get(self, key: str) -> dict | None:
        return self._data.get(key)

    def put(self, key: str, rec: dict) -> None:
        rec = {"key": key, **rec}
        with self._lock:
            self._data[key] = rec
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def __len__(self) -> int:
        return len(self._data)


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "",
        extra_body: dict | None = None,
        cache: JsonlCache | None = None,
        timeout: float = 120.0,
        max_retries: int = 4,
        transport: Callable[[dict], dict] | None = None,
        cache_only: bool = False,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.extra_body = extra_body or {}
        self.cache = cache
        self.timeout = timeout
        self.max_retries = max_retries
        self.usage = Usage()
        # 只读缓存模式：缓存未命中时报错而不是调用模型，用于零成本复现实验结果
        self.cache_only = cache_only
        # 实际发给服务端的模型名；为空时与 model 相同。不同服务商对同一个模型的叫法不同，
        # 缓存键始终用 model 计算，换服务商后已有缓存仍然有效
        self.wire_model = ""
        # 实际发送时附加的输出长度上限（请求本身没有指定 max_tokens 时才加，不进入缓存键）：
        # 不同服务端的默认上限不同，显式指定后各接入方式下的行为一致
        self.wire_max_tokens = 0
        # 流式接收：输出很长时，有的服务端或网关会在非流式响应返回之前就断开连接
        self.stream = False
        # transport 可注入，测试时用假模型替代真实 HTTP 调用
        self._transport = transport or self._http_transport
        self._http = httpx.Client(timeout=timeout) if transport is None else None

    @classmethod
    def from_settings(cls, settings, cache_path: str | None = None) -> "LLMClient":
        path = cache_path if cache_path is not None else settings.llm_cache_path
        return cls(
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            extra_body=settings.llm_extra_body_dict,
            cache=JsonlCache(path) if path else None,
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )

    # ------------------------------------------------------------------
    def _http_transport(self, body: dict) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        last: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                if self.stream:
                    return self._post_stream(body, headers)
                resp = self._http.post(f"{self.base_url}/chat/completions", json=body, headers=headers)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise LLMError(f"HTTP {resp.status_code}: {resp.text[:200]}")
                if resp.status_code >= 400:
                    # 4xx（除 429）重试无意义，直接抛出
                    raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}") from None
                return resp.json()
            except (httpx.HTTPError, LLMError) as exc:
                last = exc
                if isinstance(exc, LLMError) and "HTTP 4" in str(exc) and "HTTP 429" not in str(exc):
                    raise
                if attempt < self.max_retries:
                    time.sleep(min(2 ** attempt, 20))
        raise LLMError(f"大模型调用失败: {last}")

    def _post_stream(self, body: dict, headers: dict) -> dict:
        """以流式方式请求，把增量拼成与非流式响应相同的结构。"""
        body = {**body, "stream": True, "stream_options": {"include_usage": True}}
        parts: list[str] = []
        usage: dict = {}
        model, fingerprint, finish = "", "", None
        with self._http.stream("POST", f"{self.base_url}/chat/completions", json=body, headers=headers) as resp:
            if resp.status_code >= 400:
                text = resp.read().decode("utf-8", "replace")
                raise LLMError(f"HTTP {resp.status_code}: {text[:300]}")
            for line in resp.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                obj = json.loads(data)
                model = obj.get("model") or model
                fingerprint = obj.get("system_fingerprint") or fingerprint
                usage = obj.get("usage") or usage
                for choice in obj.get("choices") or []:
                    parts.append((choice.get("delta") or {}).get("content") or "")
                    finish = choice.get("finish_reason") or finish
        if finish is None and not parts:
            raise LLMError("流式响应没有内容")
        return {"choices": [{"message": {"content": "".join(parts)}, "finish_reason": finish}],
                "usage": usage, "model": model, "system_fingerprint": fingerprint}

    @staticmethod
    def _key(body: dict) -> str:
        blob = json.dumps(body, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def chat(
        self,
        messages: list[dict],
        *,
        json_mode: bool = True,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        cache_salt: str = "",
    ) -> LLMResponse:
        body: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": temperature}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if max_tokens:
            body["max_tokens"] = max_tokens
        body.update(self.extra_body)
        key = self._key({**body, "_salt": cache_salt} if cache_salt else body)

        if self.cache is not None and (rec := self.cache.get(key)) is not None:
            r = LLMResponse(
                content=rec["content"],
                prompt_tokens=rec.get("prompt_tokens", 0),
                completion_tokens=rec.get("completion_tokens", 0),
                cached_tokens=rec.get("cached_tokens", 0),
                from_cache=True,
                model=rec.get("model", ""),
                fingerprint=rec.get("fingerprint", ""),
            )
            self.usage.add(r)
            return r

        if self.cache_only:
            raise LLMError("缓存未命中（当前为只读缓存模式，不会调用大模型）")
        wire = dict(body)
        if self.wire_model:
            wire["model"] = self.wire_model
        if self.wire_max_tokens and "max_tokens" not in wire:
            wire["max_tokens"] = self.wire_max_tokens
        data = self._transport(wire)
        try:
            content = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"响应格式异常: {str(data)[:300]}") from exc
        u = data.get("usage") or {}
        r = LLMResponse(
            content=content,
            prompt_tokens=u.get("prompt_tokens", 0),
            completion_tokens=u.get("completion_tokens", 0),
            cached_tokens=u.get("prompt_cache_hit_tokens")
            or (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
            or 0,
            model=data.get("model", ""),
            fingerprint=data.get("system_fingerprint") or "",
        )
        if self.cache is not None:
            self.cache.put(
                key,
                {
                    "content": r.content,
                    "prompt_tokens": r.prompt_tokens,
                    "completion_tokens": r.completion_tokens,
                    "cached_tokens": r.cached_tokens,
                    "model": r.model,
                    "fingerprint": r.fingerprint,
                },
            )
        self.usage.add(r)
        return r

    def chat_json(self, messages: list[dict], **kwargs) -> tuple[dict, LLMResponse]:
        """调用并解析 JSON 对象；解析失败时带着错误提示重试一次。"""
        r = self.chat(messages, json_mode=True, **kwargs)
        try:
            return parse_json_object(r.content), r
        except ValueError:
            retry = messages + [
                {"role": "assistant", "content": r.content},
                {"role": "user", "content": "上面的输出不是合法的 JSON 对象。请只输出一个合法的 JSON 对象，不要任何其他文字。"},
            ]
            r2 = self.chat(retry, json_mode=True, **kwargs)
            try:
                return parse_json_object(r2.content), r2
            except ValueError:
                return {}, r2


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


def parse_json_object(text: str) -> dict:
    """从模型输出中解析 JSON 对象，容忍代码围栏和前后多余文字。"""
    s = _FENCE.sub("", text.strip())
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        start, end = s.find("{"), s.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("no json object") from None
        try:
            obj = json.loads(s[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(str(exc)) from None
    if not isinstance(obj, dict):
        raise ValueError("not a json object")
    return obj
