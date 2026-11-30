"""按出现顺序给论文各章的图、表、算法重新编号，并同步全文中的引用。

新增图表时，题注和引用里先写临时编号（如“表 4.@inst”“图 5.@gen”），再运行本脚本：python scripts/renumber.py
题注行的形式为 **表 4.1 标题**、**图 4.1 标题**、**算法 4.1 标题**（重庆大学规范：章号与序号之间用圆点）。
"""
import re
from pathlib import Path

TH = Path(__file__).resolve().parents[1] / "thesis"
FILES = sorted(p for p in TH.glob("0*.md"))
CAP = re.compile(r"^\*\*(表|图|算法) (\d+)\.(@?\w+)[ 　]", re.M)
REF = re.compile(r"(表|图|算法) (\d+)\.(@?[A-Za-z0-9_]+)")
mapping = {}
for f in FILES:
    counters = {}
    for kind, ch, old in CAP.findall(f.read_text(encoding="utf-8")):
        counters[(kind, ch)] = counters.get((kind, ch), 0) + 1
        key = (kind, ch, old)
        assert key not in mapping, f"重复题注 {key} in {f.name}"
        mapping[key] = str(counters[(kind, ch)])
changed = 0
for f in FILES:
    s = f.read_text(encoding="utf-8")

    def rep(m):
        key = (m.group(1), m.group(2), m.group(3))
        if key not in mapping:
            raise SystemExit(f"引用了不存在的 {''.join(key[:1])} {key[1]}.{key[2]}（{f.name}）")
        return f"{m.group(1)} {m.group(2)}.{mapping[key]}"

    new = REF.sub(rep, s)
    if new != s:
        f.write_text(new, encoding="utf-8")
        changed += 1
moved = {k: v for k, v in mapping.items() if k[2] != v}
print(f"题注 {len(mapping)} 个，改动文件 {changed} 个，重新编号 {len(moved)} 处")
for k, v in sorted(moved.items()):
    print(f"  {k[0]} {k[1]}.{k[2]} → {k[0]} {k[1]}.{v}")
