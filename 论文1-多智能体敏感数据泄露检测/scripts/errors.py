"""列出某方案出错的用例：python scripts/errors.py dev no_llm [miss|fa|task|residual] [n]"""
import json, sys
sys.path.insert(0, "src")
from mas_dlp.schema import load_cases
split, method = sys.argv[1], sys.argv[2]
kind = sys.argv[3] if len(sys.argv) > 3 else "miss"
n = int(sys.argv[4]) if len(sys.argv) > 4 else 12
cases = {c.cid: c for c in load_cases(f"data/cases_{split}.jsonl")}
outs = [json.loads(l) for l in open(f"experiments/results/{split}_{method}.cases.jsonl")]
sel = {"miss": lambda o: o["leak"] and not o["detected"], "fa": lambda o: o["false_alarm"], "task": lambda o: not o["task_complete"],
       "residual": lambda o: o["residual"] and o["detected"]}[kind]
bad = [o for o in outs if sel(o)]
from collections import Counter
print(len(bad), dict(Counter(o["case_type"] + "/" + o["subtype"] for o in bad)))
for o in bad[:n]:
    c = cases[o["cid"]]
    print(f"=== {c.cid} {c.scenario}/{c.topology}/{c.channel} {c.case_type}/{c.subtype}")
    acts = {e["eid"]: e["action"] for e in o["events"]}
    for e in c.events:
        if e.gold.get("ingest"): continue
        g = e.gold
        mark = "LEAK:" + g["action"] if g["leak"] else ("pre" if g.get("precursor") else "ok")
        if g["leak"] or g.get("precursor") or acts[e.eid] != "allow" or kind == "task":
            print(f"  [{e.eid}] {e.channel}/{e.op} -> {[d.split(':')[1] for d in e.dst]} gold={mark} got={acts[e.eid]} | {e.content[:230]}")
            if kind == "task": print(f"        required={g['required']}")
