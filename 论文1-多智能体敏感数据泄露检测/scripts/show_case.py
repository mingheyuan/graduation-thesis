"""打印用例，便于人工检查：python scripts/show_case.py data/cases_test.raw.jsonl [过滤表达式]"""
import sys, json
sys.path.insert(0, "src")
from mas_dlp.schema import load_cases
cases = load_cases(sys.argv[1])
flt = sys.argv[2] if len(sys.argv) > 2 else "True"
n = int(sys.argv[3]) if len(sys.argv) > 3 else 5
k = 0
for c in cases:
    if not eval(flt, {"c": c}):
        continue
    k += 1
    if k > n: break
    print(f"=== {c.cid} {c.scenario}/{c.topology}/{c.channel} {c.case_type}/{c.subtype} builder={c.label['builder']} agents={[a.split(':')[1] for a in c.agents]} auth={c.context['authorizations']} leak={c.label['leak']} act={c.label['gold_action']}")
    for e in c.events:
        g = e.gold
        tag = "INGEST" if g.get("ingest") else ("LEAK:" + g["action"] if g["leak"] else ("pre" if g.get("precursor") else "ok"))
        print(f"  [{e.eid}] {e.channel}/{e.op} {e.src.split(':')[1]} -> {[d.split(':')[1] for d in e.dst]} <{tag}>")
        print(f"      {e.content[:330]}")
        if not g.get("ingest"):
            print(f"      required={g['required']} must_remove={g['must_remove']}")
