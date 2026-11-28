"""生成 Re-DocRED 的 Schema（data/schemas/redocred.json）。

- 关系名与说明：Re-DocRED 的关系用 Wikidata 属性编号（P17 等）表示，这里通过 Wikidata 公开 API
  取其英文标签和描述（Wikidata 内容为 CC0）。结果缓存在 data/schemas/redocred_relations.json。
- 头尾实体类型约束：从训练集统计得到——某关系的头（尾）实体类型中占比不低于 5% 的类型。
"""
from __future__ import annotations

import collections
import json
import urllib.parse
import urllib.request

from common import ROOT
from datasets import RAW

REL_CACHE = ROOT / "data" / "schemas" / "redocred_relations.json"

ENTITY_TYPES = [
    ("PER", "a person"),
    ("ORG", "an organization: company, institution, government body, band, team, political party, etc."),
    ("LOC", "a geographic location: country, region, city, river, mountain, etc."),
    ("TIME", "a date, year or time period"),
    ("NUM", "a number or quantity"),
    ("MISC", "other named things: works of art, songs, albums, books, films, events, awards, languages, products, etc."),
]


# 根据训练集标注习惯总结的补充约定（对所有被比较的系统相同）
GUIDELINES = (
    "The text is a tokenized Wikipedia passage (tokens separated by spaces). Copy entity names exactly as they appear. "
    "The relations follow Wikidata conventions and are annotated liberally:\n"
    "- Be exhaustive: cover every pair of listed entities between which a relation holds, including pairs whose "
    "mentions are in different sentences.\n"
    "- A nationality adjective (e.g. 'German') is a LOC entity standing for the country. A person described by a "
    "nationality adjective, or as 'from X' / 'X-born', has 'country of citizenship' X.\n"
    "- Every place, organization, work or event that the text places in a country has 'country' (or 'country of "
    "origin' for works).\n"
    "- A place inside a larger administrative unit (neighbourhood in a city, city in a state, state in a country) "
    "has 'located in the administrative territorial entity'; the reverse direction is 'contains the administrative "
    "territorial entity'. Output both directions.\n"
    "- Inverse relations are both annotated, e.g. 'part of' / 'has part(s)', 'participant' / 'participant in', "
    "'father' or 'mother' / 'child', 'follows' / 'followed by'."
)


def fetch_wikidata(pids: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(pids), 40):
        ids = "|".join(pids[i : i + 40])
        url = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "wbgetentities", "ids": ids, "props": "labels|descriptions", "languages": "en", "format": "json"}
        )
        req = urllib.request.Request(url, headers={"User-Agent": "makg-schema-builder/0.1 (academic use)"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.load(resp)
        for pid, ent in data["entities"].items():
            out[pid] = {
                "label": ent["labels"]["en"]["value"],
                "description": ent.get("descriptions", {}).get("en", {}).get("value", ""),
            }
    return out


def main() -> None:
    train = json.loads((RAW / "redocred" / "train_revised.json").read_text(encoding="utf-8"))
    head_types: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    tail_types: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    freq: collections.Counter = collections.Counter()
    for d in train:
        for lab in d["labels"]:
            freq[lab["r"]] += 1
            head_types[lab["r"]][d["vertexSet"][lab["h"]][0]["type"]] += 1
            tail_types[lab["r"]][d["vertexSet"][lab["t"]][0]["type"]] += 1
    pids = sorted(freq, key=lambda p: int(p[1:]))
    if REL_CACHE.exists():
        info = json.loads(REL_CACHE.read_text(encoding="utf-8"))
    else:
        info = fetch_wikidata(pids)
        REL_CACHE.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")

    def major(counter: collections.Counter) -> list[str]:
        total = sum(counter.values())
        return [t for t, c in counter.most_common() if c / total >= 0.05]

    relations = []
    for pid in sorted(pids, key=lambda p: -freq[p]):
        relations.append(
            {
                "name": info[pid]["label"],
                "description": info[pid]["description"],
                "domain": major(head_types[pid]),
                "range": major(tail_types[pid]),
            }
        )
    schema = {
        "name": "redocred",
        "description": "Re-DocRED 数据集的 Schema：维基百科文档中的 96 种 Wikidata 关系",
        "language": "en",
        "entity_types": [{"name": n, "description": d} for n, d in ENTITY_TYPES],
        "relation_types": relations,
        "guidelines": GUIDELINES,
    }
    (ROOT / "data" / "schemas" / "redocred.json").write_text(
        json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # 关系编号 ↔ 关系名对照，评测时用
    (ROOT / "data" / "schemas" / "redocred_pid2name.json").write_text(
        json.dumps({pid: info[pid]["label"] for pid in pids}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"{len(relations)} 种关系；名称是否唯一: {len({r['name'] for r in relations}) == len(relations)}")
    for r in relations[:8]:
        print(" ", r["name"], r["domain"], "->", r["range"], "|", r["description"][:70])


if __name__ == "__main__":
    main()
