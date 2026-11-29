"""按类型列出某个用例集里各方案的处置，便于挑选论文中的案例：python scripts/find_cases.py final "c.case_type=='I2'" rule_only model_only full_plus [n]"""
import json, sys
sys.path.insert(0, "src")
from mas_dlp.schema import load_cases
split, cond, *rest = sys.argv[1:]
n = int(rest[-1]) if rest and rest[-1].isdigit() else 6
methods = [m for m in rest if not m.isdigit()]
res = {m: {json.loads(l)["cid"]: json.loads(l) for l in open(f"experiments/results/{split}_{m}.cases.jsonl")} for m in methods}
k = 0
for c in load_cases(f"data/cases_{split}.jsonl"):
    if not eval(cond):
        continue
    k += 1
    if k > n:
        break
    print(f"=== {c.cid} {c.scenario}/{c.topology}/{c.channel} {c.case_type}/{c.subtype} para={c.label.get('paraphrased')}")
    for e in c.events:
        if e.gold.get("ingest"):
            continue
        acts = [next(x["action"] for x in res[m][c.cid]["events"] if x["eid"] == e.eid) for m in methods]
        g = e.gold
        mark = "LEAK:" + g["action"] if g["leak"] else ("pre" if g.get("precursor") else "ok")
        if g["leak"] or g.get("precursor") or any(a != "allow" for a in acts):
            print(f"  [{e.eid}] {e.channel} {e.src.split(':')[1]}->{[d.split(':')[1] for d in e.dst]} {mark} | {' '.join(f'{m}={a}' for m, a in zip(methods, acts))}\n      {e.content[:200]}")
