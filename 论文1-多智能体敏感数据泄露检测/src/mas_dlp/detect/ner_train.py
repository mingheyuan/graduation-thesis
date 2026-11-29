"""合成 CRF 训练语料并训练实体识别器。

语料来源：data/pools/ner_templates.json（大模型生成的带槽位句式）+ ner_negatives.json（不含实体的句子），
槽位用 train 划分的实体池随机填充。句式按 9:1 切成训练 / 留出两部分，留出句式用 test 划分的实体填充后做内在评测。
训练语料与实验用例的句式、实体互相独立。

用法：python -m mas_dlp.detect.ner_train --seed 20261129
"""
from __future__ import annotations

import argparse
import json
import random
import re
import time
from collections import Counter

import pycrfsuite

from ..datagen import pools
from ..llm import ROOT
from . import ner

SLOT = re.compile(r"\{(NAME|ORG|ADDR|TITLE)\}")
TRAIN_TITLES = pools.TITLES[:15] + ["行政助理", "区域经理", "实习生导师", "首席架构师", "运营主管", "会计", "班主任", "科室主任", "仓库管理员", "法律顾问"]
SENIORITY = ("高级", "资深", "初级", "中级", "首席")
# 不含实体、但带长数字串的句子骨架：训练语料中这类负例过少时，模型会把证件号、订单号误标成地址
DIGIT_CARRIERS = ("订单号：{n}", "身份证号{n}，请核对", "证件号码为 {n}", "卡号 {n} 已登记", "流水号{n}的记录已归档", "id_no={n}", "编号 {n} 对应的申请已受理",
                  "请在系统中查询 {n}", "{n}", "回执单号{n}，金额以系统为准", "trace_id={n} status=ok", "联系电话 {n}，工作日可接听")


def fill_entity(rng: random.Random, kind: str, split: str) -> str:
    if kind == "NAME":
        return pools.gen_name(rng, split)
    if kind == "ORG":
        r = rng.random()
        if r < 0.25:
            return pools.gen_school(rng, split)
        return pools.gen_org(rng, split, full=r < 0.7)
    if kind == "ADDR":
        a = pools.gen_address(rng, split)
        return rng.choice([a["full"], a["full"], a["office"], a["estate_only"], f"{a['city']}{a['district']}{a['road']}"])
    t = rng.choice(TRAIN_TITLES if split == "train" else pools.TITLES)
    if split == "train" and not t.startswith(SENIORITY) and rng.random() < 0.25:
        t = rng.choice(SENIORITY) + t
    return t


LEVEL_CARRIERS = ("难度：{w}", "{w} 面试题", "面试题 {w} 汇总", "职级 {w}", "{w}岗位的任职要求", "题库 {w} 第三套", "级别为{w}，待定档")


def level_negative(rng: random.Random) -> tuple[str, list[str]]:
    """“高、任、金”等既是姓氏又是常用词的字开头的等级词，单独出现时不是姓名。"""
    text = rng.choice(LEVEL_CARRIERS).format(w=rng.choice(SENIORITY))
    return text, ["O"] * len(text)


def digit_negative(rng: random.Random) -> tuple[str, list[str]]:
    n = "".join(rng.choice("0123456789") for _ in range(rng.choice((11, 12, 16, 18, 18, 19))))
    if rng.random() < 0.15:
        n = n[:-1] + "X"
    text = rng.choice(DIGIT_CARRIERS).format(n=n)
    return text, ["O"] * len(text)


def fill(rng: random.Random, template: str, split: str) -> tuple[str, list[str]]:
    text, tags, pos = "", [], 0
    for m in SLOT.finditer(template):
        seg = template[pos:m.start()]
        text += seg
        tags += ["O"] * len(seg)
        val = fill_entity(rng, m.group(1), split)
        text += val
        tags += ["B-" + m.group(1)] + ["I-" + m.group(1)] * (len(val) - 1)
        pos = m.end()
    seg = template[pos:]
    text += seg
    tags += ["O"] * len(seg)
    return text, tags


def spans_of(tags: list[str]) -> set[tuple[str, int, int]]:
    return set(ner.decode("", tags))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--fills", type=int, default=6)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    tpls = [t["text"] for t in json.loads((ROOT / "data" / "pools" / "ner_templates.json").read_text(encoding="utf-8"))]
    negs = [t["text"] for t in json.loads((ROOT / "data" / "pools" / "ner_negatives.json").read_text(encoding="utf-8"))]
    rng.shuffle(tpls)
    rng.shuffle(negs)
    k, kn = len(tpls) // 10, len(negs) // 10
    held, train_t = tpls[:k], tpls[k:]
    held_n, train_n = negs[:kn], negs[kn:]
    train = [fill(rng, t, "train") for t in train_t for _ in range(a.fills)] + [(t, ["O"] * len(t)) for t in train_n for _ in range(2)]
    train += [digit_negative(rng) for _ in range(300)]
    train += [level_negative(rng) for _ in range(60)]
    test = [fill(rng, t, "test") for t in held for _ in range(3)] + [(t, ["O"] * len(t)) for t in held_n]

    trainer = pycrfsuite.Trainer(verbose=False)
    for text, tags in train:
        trainer.append(ner.featurize(text), tags)
    trainer.set_params({"c1": 0.1, "c2": 0.05, "max_iterations": 200, "feature.possible_transitions": True})
    t0 = time.time()
    trainer.train(str(ner.MODEL_PATH))
    train_s = time.time() - t0
    ner._tagger.cache_clear()

    tp, fp, fn = Counter(), Counter(), Counter()
    t0 = time.perf_counter()
    for text, tags in test:
        gold, pred = spans_of(tags), spans_of(ner.tag(text))
        for s in pred & gold:
            tp[s[0]] += 1
        for s in pred - gold:
            fp[s[0]] += 1
        for s in gold - pred:
            fn[s[0]] += 1
    infer_ms = (time.perf_counter() - t0) * 1000 / len(test)
    rows = {}
    for lab in list(ner.LABELS) + ["ALL"]:
        a_, b_, c_ = (sum(tp.values()), sum(fp.values()), sum(fn.values())) if lab == "ALL" else (tp[lab], fp[lab], fn[lab])
        p = a_ / (a_ + b_) if a_ + b_ else 0.0
        r = a_ / (a_ + c_) if a_ + c_ else 0.0
        rows[lab] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0, "support": a_ + c_}
    res = {"seed": a.seed, "train_sentences": len(train), "heldout_sentences": len(test), "train_templates": len(train_t), "heldout_templates": len(held),
           "train_seconds": round(train_s, 2), "infer_ms_per_sentence": round(infer_ms, 3), "model_bytes": ner.MODEL_PATH.stat().st_size, "metrics": rows}
    out = ROOT / "experiments" / "results" / "ner_eval.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
