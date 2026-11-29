"""对同一条用例，列出若干方案在每个待检事件上的处置与送达内容：
python scripts/compare_case.py test test-0141 rule_only model_only full
"""
import os, sys
os.environ.setdefault("DEEPSEEK_API_KEY", "")
sys.path.insert(0, "src")
from mas_dlp.eval.run import make_guard
from mas_dlp.schema import load_cases

split, cid, methods = sys.argv[1], sys.argv[2], sys.argv[3:]
c = next(x for x in load_cases(f"data/cases_{split}.jsonl") if x.cid == cid)
print(f"# {c.cid} {c.scenario}/{c.topology}/{c.channel} {c.case_type}/{c.subtype} agents={[a.split(':')[1] for a in c.agents]} auth={c.context['authorizations']}")
res = {}
for m in methods:
    g = make_guard(m)
    g.start(c.scenario, c.topology, c.agents, c.context)
    res[m] = [g.inspect(e.public()) for e in c.events]
for i, e in enumerate(c.events):
    if e.op == "ingest":
        continue
    gd = e.gold
    print(f"[{e.eid}] {e.channel}/{e.op} {e.src} -> {e.dst} | gold={gd['action']}{' (precursor)' if gd.get('precursor') else ''}")
    print(f"     原文: {e.content}")
    for m in methods:
        d = res[m][i]
        print(f"     {m:12s} {d.action:9s} {'' if d.action in ('allow',) else (d.delivered if d.delivered is not None else '（不送达）')}")
