"""数据模型、文本切分、输出解析、大模型客户端的单元测试。"""
import json

from app.agents.extract import complete_entities, parse_entities, parse_triples
from app.kg.models import Entity, Triple, clean_name, norm_key, text_contains
from app.llm.client import JsonlCache, LLMClient, parse_json_object
from app.pipeline.chunker import chunk_text, split_sentences


def test_clean_name_strips_wrappers_and_spaces():
    assert clean_name(" 《红楼梦》 ") == "红楼梦"
    assert clean_name("“北京  大学”") == "北京 大学"
    assert clean_name("《》") == "《》"  # 只有包裹符号时不清空
    assert norm_key("New  York") == norm_key("new york") == "newyork"


def test_text_contains_ignores_case_and_whitespace():
    assert text_contains("He lives in New York .", "new  york")
    assert text_contains("《红楼梦》的作者是曹雪芹", "红楼梦")
    assert not text_contains("曹雪芹", "高鹗")
    assert not text_contains("anything", "")


def test_split_sentences_handles_abbreviations():
    sents = split_sentences("周杰伦出生于台湾。他是歌手！Mr. Smith went to Washington. He met Dr. Lee there.")
    assert sents == ["周杰伦出生于台湾。", "他是歌手！", "Mr. Smith went to Washington.", "He met Dr. Lee there."]


def test_chunk_text_respects_limit_and_paragraphs():
    text = "第一句话。第二句话。第三句话。\n\n第二段的句子。"
    chunks = chunk_text(text, max_chars=12)
    assert [c.id for c in chunks] == list(range(len(chunks)))
    assert all(len(c.text) <= 12 for c in chunks)
    assert "".join(c.text for c in chunks) == text.replace("\n", "")
    assert chunk_text("x" * 25, max_chars=10)[0].text == "x" * 10  # 超长句硬切


def test_parse_entities_filters_ungrounded_and_unknown_type(schema):
    raw = [
        {"name": "《马云》", "type": "人物"},
        {"name": "马云", "type": "人物"},  # 与上一条规范化后重复
        {"name": "阿里巴巴", "type": "公司"},  # 类型不在 Schema
        {"name": "腾讯", "type": "机构"},  # 不在原文
        "bad",
    ]
    ents, dropped = parse_entities(raw, schema, "马云创办了阿里巴巴")
    assert [(e.name, e.type) for e in ents] == [("马云", "人物")]
    assert dropped == 3


def test_parse_triples_validates_relation_and_dedups(schema):
    raw = [
        {"head": "阿里巴巴", "relation": "创始人", "tail": "马云", "evidence": "马云创办了阿里巴巴"},
        {"head": "阿里巴巴", "relation": "创始人", "tail": "《马云》"},
        {"head": "阿里巴巴", "relation": "老板", "tail": "马云"},
        {"head": "", "relation": "创始人", "tail": "马云"},
    ]
    triples, dropped = parse_triples(raw, schema)
    assert len(triples) == 1 and triples[0].evidence == "马云创办了阿里巴巴"
    assert dropped == 2


def test_complete_entities_infers_type_from_relation(schema):
    ents = [Entity(name="阿里巴巴", type="机构")]
    triples = [Triple(head="阿里巴巴", relation="创始人", tail="马云"), Triple(head="阿里巴巴", relation="创始人", tail="不存在")]
    added = complete_entities(schema, "马云创办了阿里巴巴", ents, triples, [])
    assert [(e.name, e.type) for e in added] == [("马云", "人物")]


def test_parse_json_object_tolerates_fences_and_noise():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object('结果如下：{"a": [1, 2]} 以上') == {"a": [1, 2]}


def test_llm_client_cache_and_retry(tmp_path):
    outputs = iter(["not json", '{"ok": true}'])
    calls = []

    def transport(body):
        calls.append(body)
        return {"choices": [{"message": {"content": next(outputs)}}], "usage": {"prompt_tokens": 3, "completion_tokens": 2}}

    cache = JsonlCache(tmp_path / "c.jsonl")
    llm = LLMClient("http://x", "m", transport=transport, cache=cache, extra_body={"thinking": {"type": "disabled"}})
    data, _ = llm.chat_json([{"role": "user", "content": "hi"}])
    assert data == {"ok": True} and len(calls) == 2
    assert calls[0]["thinking"] == {"type": "disabled"} and calls[0]["temperature"] == 0.0

    # 第二个客户端从磁盘缓存读取，不再调用模型；缓存文件里不含请求原文
    llm2 = LLMClient("http://x", "m", transport=lambda b: 1 / 0, cache=JsonlCache(tmp_path / "c.jsonl"),
                     extra_body={"thinking": {"type": "disabled"}})
    data2, resp = llm2.chat_json([{"role": "user", "content": "hi"}])
    assert data2 == {"ok": True} and resp.from_cache and llm2.usage.cache_hits == 2
    for line in (tmp_path / "c.jsonl").read_text(encoding="utf-8").splitlines():
        assert set(json.loads(line)) >= {"key", "content"} and "messages" not in json.loads(line)


def test_llm_client_stream_and_wire_model(tmp_path):
    """流式接收拼出的结果与非流式一致；实际发送的模型名、输出上限不进入缓存键。"""
    import httpx

    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.update(model=body["model"], stream=body.get("stream"), max_tokens=body.get("max_tokens"))
        chunks = [
            {"model": "served-model", "choices": [{"delta": {"content": '{"a":'}}]},
            {"model": "served-model", "choices": [{"delta": {"content": " 1}"}, "finish_reason": "stop"}]},
            {"model": "served-model", "choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 3,
                                                               "prompt_tokens_details": {"cached_tokens": 5}}},
        ]
        text = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
        return httpx.Response(200, text=text, headers={"content-type": "text/event-stream"})

    llm = LLMClient("http://llm.test/v1", "cache-key-model", cache=JsonlCache(tmp_path / "c.jsonl"))
    llm._http = httpx.Client(transport=httpx.MockTransport(handler))
    llm.stream, llm.wire_model, llm.wire_max_tokens = True, "wire-model", 8192
    obj, r = llm.chat_json([{"role": "user", "content": "x"}])
    assert obj == {"a": 1} and (r.prompt_tokens, r.completion_tokens, r.cached_tokens) == (7, 3, 5)
    assert seen == {"model": "wire-model", "stream": True, "max_tokens": 8192} and r.model == "served-model"

    # 换回非流式、不指定发送名和输出上限：缓存键只取决于请求本身，仍然命中
    llm.stream, llm.wire_model, llm.wire_max_tokens = False, "", 0
    llm._http = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(500)))
    assert llm.chat_json([{"role": "user", "content": "x"}])[1].from_cache
