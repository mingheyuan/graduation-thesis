"""预先并发调用“仅模型”基线并把返回落盘缓存；正式评测时命中缓存，耗时取缓存中记录的真实调用耗时。
用法：python experiments/warm_model_only.py data/cases_test.jsonl [并发数] [最多用例数]
环境变量 NOHIST=1 时预热“不带历史轨迹”的变体。
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mas_dlp.guard.model_only import ModelOnlyGuard  # noqa: E402
from mas_dlp.llm import LLM  # noqa: E402
from mas_dlp.schema import load_cases  # noqa: E402

cases = load_cases(sys.argv[1])
workers = int(sys.argv[2]) if len(sys.argv) > 2 else 4
if len(sys.argv) > 3:
    cases = cases[:: max(1, len(cases) // int(sys.argv[3]))][: int(sys.argv[3])]
import os  # noqa: E402

NOHIST = os.environ.get("NOHIST") == "1"
llm = LLM(ROOT / "experiments" / "llm_cache" / ("model_only_nohist.jsonl" if NOHIST else "model_only.jsonl"))


def run(case):
    g = ModelOnlyGuard(llm, history=not NOHIST)
    g.start(case.scenario, case.topology, case.agents, case.context)
    out = []
    for e in case.events:
        d = g.inspect(e.public())
        if e.op != "ingest":
            out.append((case.cid, e.eid, e.gold["action"], d.action, d.reasons[:1]))
    return out


with ThreadPoolExecutor(workers) as ex:
    rows = [r for rs in ex.map(run, cases) for r in rs]
agree = sum(g == a for _, _, g, a, _ in rows)
print(f"events {len(rows)}  action==gold {agree} ({agree / len(rows):.3f})  parse_error {sum(r[4] == ['parse_error'] for r in rows)}")
print("llm stats", llm.stats)
if len(cases) <= 40:
    for r in rows:
        if r[2] != r[3]:
            print("  DIFF", r)
