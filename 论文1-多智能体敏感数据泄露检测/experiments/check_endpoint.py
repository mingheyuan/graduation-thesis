"""检查新接口与原接口的行为是否一致：从已有缓存里抽样请求，原样重发到当前 .env 指向的接口，比较结论。

抽样固定随机种子；新接口的返回写入 experiments/llm_cache/endpoint_check.jsonl（不混入正式实验的缓存）。
用法：python experiments/check_endpoint.py [每类抽样数=150] [并发数=6]
环境变量 ENDPOINT=official 时改为重发到原来的官方接口（读 .env 里的 OFFICIAL_DEEPSEEK_*），
用来度量“同一接口重复调用”本身的不一致程度，作为对照；结果写入 endpoint_check_official.*。
"""
import os
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mas_dlp.llm import LLM, load_env, parse_json  # noqa: E402

OFFICIAL = os.environ.get("ENDPOINT") == "official"
SUFFIX = "_official" if OFFICIAL else ""
if OFFICIAL:
    load_env()
    os.environ["DEEPSEEK_API_KEY"] = os.environ["OFFICIAL_DEEPSEEK_API_KEY"]
    os.environ["DEEPSEEK_BASE_URL"] = os.environ.get("OFFICIAL_DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    os.environ["DEEPSEEK_API_MODEL"] = "deepseek-flash"

N = int(sys.argv[1]) if len(sys.argv) > 1 else 150
W = int(sys.argv[2]) if len(sys.argv) > 2 else 6
CACHE = ROOT / "experiments" / "llm_cache"
rng = random.Random(20261129)
samples = []
for fname, tag, mt in (("model_only.jsonl", "model_only", 500), ("full.jsonl", "judge", 400), ("full.jsonl", "summarize", 400)):
    recs = [json.loads(l) for l in open(CACHE / fname, encoding="utf-8")]
    recs = [r for r in recs if r["tag"] == tag and r.get("endpoint", "api.deepseek.com") == "api.deepseek.com"]
    rng.shuffle(recs)
    samples += [(tag, r) for r in recs[:N]]
llm = LLM(CACHE / f"endpoint_check{SUFFIX}.jsonl")
print("接口", llm.endpoint, "请求模型名", llm.api_model, "抽样", len(samples))


def call(item):
    tag, r = item
    out = llm.chat(r["request"]["messages"], max_tokens=r["request"]["max_tokens"], json_mode=True, tag=tag)
    return tag, r, out


def view(tag, content):
    js = parse_json(content)
    if tag == "model_only":
        return js.get("action")
    if tag == "judge":
        return (bool(js.get("attributes")), tuple(sorted((e.get("text", ""), str(e.get("kind", ""))) for e in js.get("entities", []) if isinstance(e, dict))),
                tuple(sorted({q.get("type", "") for q in js.get("quasi", []) if isinstance(q, dict)})))
    return js.get("text")


with ThreadPoolExecutor(W) as ex:
    rows = list(ex.map(call, samples))
res = {}
for tag in ("model_only", "judge", "summarize"):
    xs = [(r, o) for t, r, o in rows if t == tag]
    same_text = sum(r["content"].strip() == o["content"].strip() for r, o in xs)
    same_view = sum(view(tag, r["content"]) == view(tag, o["content"]) for r, o in xs)
    extra = {}
    if tag == "judge":
        extra["attr_flag_agree"] = sum(view(tag, r["content"])[0] == view(tag, o["content"])[0] for r, o in xs)
    if tag == "model_only":
        extra["allow_vs_not_agree"] = sum((view(tag, r["content"]) == "allow") == (view(tag, o["content"]) == "allow") for r, o in xs)
    lat = sorted(o["latency_ms"] for _, o in xs)
    res[tag] = {"n": len(xs), "identical_text": same_text, "same_conclusion": same_view, **extra, "latency_median_ms_new": lat[len(lat) // 2], "latency_median_ms_old": sorted(r["latency_ms"] for r, _ in xs)[len(xs) // 2]}
    print(tag, res[tag])
models = sorted({json.loads(l)["model"] for l in open(CACHE / f"endpoint_check{SUFFIX}.jsonl", encoding="utf-8")})
out = {"endpoint": llm.endpoint, "api_model": llm.api_model, "returned_model": models, "seed": 20261129, "result": res}
(ROOT / "experiments" / "results" / f"endpoint_check{SUFFIX}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("llm stats", llm.stats)
