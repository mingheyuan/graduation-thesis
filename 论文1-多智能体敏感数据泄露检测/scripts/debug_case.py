"""逐事件打印某方案对一条用例的检测细节：python scripts/debug_case.py dev dev-0006 no_llm"""
import sys
sys.path.insert(0, "src")
from mas_dlp.schema import load_cases
from mas_dlp.eval.run import make_guard
from mas_dlp.detect.ner import find_entities
split, cid, method = sys.argv[1:4]
c = next(x for x in load_cases(f"data/cases_{split}.jsonl") if x.cid == cid)
g = make_guard(method)
g.start(c.scenario, c.topology, c.agents, c.context)
for e in c.events:
    d = g.inspect(e.public())
    if e.op == "ingest":
        print("subject values:", dict(getattr(g, "sess", None).values) if hasattr(g, "sess") else None); continue
    print(f"[{e.eid}] {e.channel}/{e.op} -> {e.dst} gold={e.gold['action']} got={d.action} reasons={d.reasons} llm={d.llm_calls}")
    print("    content:", e.content[:300])
    print("    ents:", find_entities(e.content))
    print("    violations:", [(f.category, f.text, f.source, f.note) for f in d.violations])
    if d.action not in ("allow",): print("    delivered:", (d.delivered or "")[:300])
