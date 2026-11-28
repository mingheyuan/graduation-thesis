"""评测指标：精确率、召回率、F1（微平均与宏平均），以及自助法置信区间与配对显著性检验。

匹配规则：实体名先经过规范化（NFKC、去掉成对书名号/引号、忽略大小写与空白、去掉首尾标点）
后做精确匹配。预测和标注在每个样本内都先去重（集合）。
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "backend"))
from app.kg.models import norm_key as _norm_key  # noqa: E402

_EDGE_PUNCT = ".,;:!?'\"`-，。；：！？、"


def norm_key(name: str) -> str:
    """评测用的名称规范化：在系统的 norm_key 基础上再去掉首尾标点。

    CoNLL04 等数据集的分词会把句末标点粘在实体上（如 "Ethiopia."），不去掉会把
    边界正确的预测误判为错误。该规范化对标注和所有系统的预测一视同仁。
    """
    return _norm_key(name).strip(_EDGE_PUNCT)


def prf(tp: int, n_pred: int, n_gold: int) -> dict:
    p = tp / n_pred if n_pred else 0.0
    r = tp / n_gold if n_gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"p": p, "r": r, "f1": f, "tp": tp, "pred": n_pred, "gold": n_gold}


def entity_set(entities, typed: bool = True) -> set:
    return {(norm_key(n), t) if typed else norm_key(n) for n, t in entities if norm_key(n)}


def triple_set(triples) -> set:
    return {(norm_key(h), r, norm_key(t)) for h, r, t in triples if norm_key(h) and norm_key(t)}


def counts(pred_sets: list[set], gold_sets: list[set]) -> list[tuple[int, int, int]]:
    """逐样本的 (tp, 预测数, 标注数)。"""
    return [(len(p & g), len(p), len(g)) for p, g in zip(pred_sets, gold_sets)]


def micro(cs: list[tuple[int, int, int]]) -> dict:
    return prf(sum(c[0] for c in cs), sum(c[1] for c in cs), sum(c[2] for c in cs))


def macro_by_label(pred_sets: list[set], gold_sets: list[set], label_of) -> dict:
    """按标签（关系类型或实体类型）分别计算 P/R/F1，再取算术平均。只统计标注中出现过的标签。"""
    per: dict[str, list[int]] = {}
    for p, g in zip(pred_sets, gold_sets):
        for item in g:
            per.setdefault(label_of(item), [0, 0, 0])[2] += 1
        for item in p:
            c = per.setdefault(label_of(item), [0, 0, 0])
            c[1] += 1
            c[0] += int(item in g)
    rows = {k: prf(*v) for k, v in per.items() if v[2] > 0}
    n = len(rows) or 1
    return {
        "p": sum(r["p"] for r in rows.values()) / n,
        "r": sum(r["r"] for r in rows.values()) / n,
        "f1": sum(r["f1"] for r in rows.values()) / n,
        "per_label": rows,
    }


def bootstrap_ci(cs: list[tuple[int, int, int]], n_boot: int = 2000, seed: int = 42) -> dict:
    """对样本做有放回重采样，给出微平均 P/R/F1 的 95% 置信区间。"""
    rng = random.Random(seed)
    n = len(cs)
    stats = {"p": [], "r": [], "f1": []}
    for _ in range(n_boot):
        m = micro([cs[rng.randrange(n)] for _ in range(n)])
        for k in stats:
            stats[k].append(m[k])
    out = {}
    for k, v in stats.items():
        v.sort()
        out[k] = (v[int(0.025 * n_boot)], v[int(0.975 * n_boot) - 1])
    return out


def paired_bootstrap(cs_a: list[tuple[int, int, int]], cs_b: list[tuple[int, int, int]],
                     n_boot: int = 5000, seed: int = 42) -> dict:
    """配对自助检验：系统 B 的微平均 F1 是否高于系统 A。

    返回 F1 差值（B−A）、其 95% 置信区间，以及重采样中 B 不优于 A 的比例（单侧 p 值）。
    """
    assert len(cs_a) == len(cs_b)
    rng = random.Random(seed)
    n = len(cs_a)
    diffs = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        diffs.append(micro([cs_b[i] for i in idx])["f1"] - micro([cs_a[i] for i in idx])["f1"])
    diffs.sort()
    return {
        "delta_f1": micro(cs_b)["f1"] - micro(cs_a)["f1"],
        "ci95": (diffs[int(0.025 * n_boot)], diffs[int(0.975 * n_boot) - 1]),
        "p_value": sum(1 for d in diffs if d <= 0) / n_boot,
    }
