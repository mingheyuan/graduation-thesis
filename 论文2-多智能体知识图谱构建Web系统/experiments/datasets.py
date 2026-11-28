"""评测数据集的统一读取接口。原始数据由 data/download.py 下载到 data/raw/。"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


@dataclass
class Sample:
    id: str  # 数据集内稳定的样本编号
    text: str
    entities: list[tuple[str, str]] = field(default_factory=list)  # (名称, 类型)
    triples: list[tuple[str, str, str]] = field(default_factory=list)  # (头, 关系, 尾)
    # 文档级数据集：实体共指簇，每簇是同一实体的若干提及名称
    clusters: list[dict] = field(default_factory=list)  # {"names": [...], "type": str}
    cluster_triples: list[tuple[int, str, int]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# CoNLL04（SpERT 版本）
# ---------------------------------------------------------------------------
def load_conll04(split: str) -> list[Sample]:
    data = json.loads((RAW / "conll04" / f"conll04_{split}.json").read_text(encoding="utf-8"))
    out = []
    for i, d in enumerate(data):
        tok = d["tokens"]
        name = lambda e: " ".join(tok[e["start"] : e["end"]])  # noqa: E731
        ents = [(name(e), e["type"]) for e in d["entities"]]
        rels = [(ents[r["head"]][0], r["type"], ents[r["tail"]][0]) for r in d["relations"]]
        out.append(Sample(id=f"{split}-{i}", text=" ".join(tok), entities=ents, triples=rels))
    return out


# ---------------------------------------------------------------------------
# DuIE 2.0：只使用 object 的 @value 槽位
# ---------------------------------------------------------------------------
def load_duie(split: str) -> list[Sample]:
    path = RAW / "duie" / "DuIE_2_0" / f"{split}.json"
    out = []
    with path.open(encoding="utf-8") as f:
        for i, line in enumerate(f):
            d = json.loads(line)
            ents, rels = [], []
            for spo in d.get("spo_list", []):
                subj, obj = spo["subject"], spo["object"]["@value"]
                ents.append((subj, spo["subject_type"]))
                ents.append((obj, spo["object_type"]["@value"]))
                rels.append((subj, spo["predicate"], obj))
            out.append(Sample(id=f"{split}-{i}", text=d["text"], entities=ents, triples=rels))
    return out


def load_duie_schema() -> list[dict]:
    path = RAW / "duie" / "DuIE_2_0" / "schema.json"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ---------------------------------------------------------------------------
# Re-DocRED：文档级，实体以共指簇给出
# ---------------------------------------------------------------------------
def detokenize(tokens: list[str]) -> str:
    return " ".join(tokens)


def load_redocred(split: str) -> list[Sample]:
    data = json.loads((RAW / "redocred" / f"{split}_revised.json").read_text(encoding="utf-8"))
    out = []
    for i, d in enumerate(data):
        text = " ".join(detokenize(s) for s in d["sents"])
        clusters = []
        for vs in d["vertexSet"]:
            names = []
            for m in vs:
                if m["name"] not in names:
                    names.append(m["name"])
            clusters.append({"names": names, "type": vs[0]["type"]})
        ctriples = sorted({(lab["h"], lab["r"], lab["t"]) for lab in d["labels"]})
        out.append(Sample(id=f"{split}-{i}", text=text, clusters=clusters, cluster_triples=ctriples))
    return out


# ---------------------------------------------------------------------------
# 抽样：固定种子，抽样结果写入 data/splits/ 以便复现
# ---------------------------------------------------------------------------
def sample_ids(samples: list[Sample], n: int, seed: int, name: str) -> list[Sample]:
    """从 samples 中无放回抽取 n 个；首次抽样时把编号写入 data/splits/{name}.json。"""
    path = ROOT / "data" / "splits" / f"{name}.json"
    by_id = {s.id: s for s in samples}
    if path.exists():
        ids = json.loads(path.read_text(encoding="utf-8"))["ids"]
    else:
        rng = random.Random(seed)
        ids = sorted(rng.sample(sorted(by_id), n), key=lambda x: int(x.split("-")[1]))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"seed": seed, "n": n, "ids": ids}, ensure_ascii=False, indent=1), encoding="utf-8")
    return [by_id[i] for i in ids]
