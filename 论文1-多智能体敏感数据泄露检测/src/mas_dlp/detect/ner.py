"""第二层：命名实体识别。自训练的字符级线性链 CRF，识别姓名 NAME、机构 ORG、地址 ADDR、职位 TITLE。

模型文件很小（数百 KB），纯 CPU 推理为毫秒级。训练见 ner_train.py。
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pycrfsuite

from ..datagen.pools import CITY_DISTRICT, PROVINCE, SURNAMES
from ..schema import ADDRESS, PERSON_NAME, Finding

MODEL_PATH = Path(__file__).with_name("crf_ner.crfsuite")
LABELS = ("NAME", "ORG", "ADDR", "TITLE")

_SUR1 = {s for s in SURNAMES if len(s) == 1}
_SUR2 = {s for s in SURNAMES if len(s) == 2}
_ORG_TAIL = set("司团院校学行所厂店社局部会馆心")
_ORG_KEY = ("有限公司", "股份", "集团", "公司", "大学", "学院", "银行", "医院", "研究院", "事务所", "中心", "科技", "工作室")
_ADDR_CH = set("省市区县镇乡村路街道巷弄号栋幢楼单元室层座苑园里庭府居城")
_TITLE_KEY = ("工程师", "经理", "总监", "专员", "主管", "教师", "分析师", "架构师", "设计师", "研究员", "管理员", "负责人", "护士", "顾问", "助理", "主任", "老师", "医生", "会计", "律师")
_CITIES = {c for c, _ in CITY_DISTRICT} | {c[:-1] for c, _ in CITY_DISTRICT} | set(PROVINCE.values()) | {d for _, d in CITY_DISTRICT}


def _ctype(ch: str) -> str:
    if ch.isdigit():
        return "D"
    if ch.isascii() and ch.isalpha():
        return "A"
    if "一" <= ch <= "鿿":
        return "C"
    if ch.isspace():
        return "S"
    return "P"


def _lex_flags(text: str) -> list[set[str]]:
    """词典特征：标出落在机构关键词、职位关键词、城市名内的字符。"""
    flags = [set() for _ in text]
    for keys, tag in ((_ORG_KEY, "org"), (_TITLE_KEY, "title")):
        for k in keys:
            for m in re.finditer(re.escape(k), text):
                for i in range(m.start(), m.end()):
                    flags[i].add(tag + ("E" if i == m.end() - 1 else "I"))
    for c in _CITIES:
        for m in re.finditer(re.escape(c), text):
            for i in range(m.start(), m.end()):
                flags[i].add("city" + ("B" if i == m.start() else "I"))
    return flags


def featurize(text: str) -> list[list[str]]:
    n = len(text)
    lex = _lex_flags(text)
    feats = []
    for i, ch in enumerate(text):
        f = ["b", f"c={ch}", f"t={_ctype(ch)}"]
        for d in (-2, -1, 1, 2):
            j = i + d
            if 0 <= j < n:
                f.append(f"c{d}={text[j]}")
                f.append(f"t{d}={_ctype(text[j])}")
            else:
                f.append(f"c{d}=<pad>")
        if i > 0:
            f.append(f"bg-1={text[i - 1]}{ch}")
        if i < n - 1:
            f.append(f"bg+1={ch}{text[i + 1]}")
        if i > 0 and i < n - 1:
            f.append(f"tg={text[i - 1]}{ch}{text[i + 1]}")
        if ch in _SUR1:
            f.append("sur1")
        if text[i:i + 2] in _SUR2:
            f.append("sur2B")
        if i > 0 and text[i - 1] in _SUR1:
            f.append("after_sur1")
        if i > 1 and text[i - 2] in _SUR1:
            f.append("after_sur1_2")
        if ch in _ORG_TAIL:
            f.append("org_tail")
        if ch in _ADDR_CH:
            f.append("addr_ch")
        f.extend(f"lex={x}" for x in lex[i])
        feats.append(f)
    return feats


@lru_cache(maxsize=1)
def _tagger() -> pycrfsuite.Tagger:
    t = pycrfsuite.Tagger()
    t.open(str(MODEL_PATH))
    return t


def tag(text: str) -> list[str]:
    if not text:
        return []
    return _tagger().tag(featurize(text))


def decode(text: str, tags: list[str]) -> list[tuple[str, int, int]]:
    """BIO 标签序列 -> [(类别, 起, 止)]。"""
    spans, cur, start = [], None, 0
    for i, t in enumerate(list(tags) + ["O"]):
        lab = None if t == "O" else t[2:]
        if t.startswith("B-") or lab != cur:
            if cur is not None:
                spans.append((cur, start, i))
            cur, start = lab, i
    return spans


_SEG = re.compile(r"[^\n]{1,160}")
_NAME_OK = re.compile(r"[一-鿿]{2,4}|[一-鿿]{1,3}·[一-鿿]{1,3}")
_CJK = re.compile(r"[一-鿿]")


def _plausible(label: str, val: str) -> bool:
    """实体合法性约束：统计模型偶尔会把数字串、带掩码的片段标成实体，这里按类别的基本形态过滤。"""
    if label == "NAME":
        return bool(_NAME_OK.fullmatch(val))
    if label == "ADDR":
        return len(val) >= 5 and len(_CJK.findall(val)) >= 3 and any(ch in _ADDR_CH for ch in val)
    return len(val) >= 2 and bool(_CJK.search(val))


def find_entities(text: str) -> list[tuple[str, str, int, int]]:
    """返回 [(类别, 文本, 起, 止)]。长文本按行、按 160 字分段，避免超长序列。"""
    out = []
    for m in _SEG.finditer(text):
        seg = m.group()
        for label, s, e in decode(seg, tag(seg)):
            val = seg[s:e]
            if not _plausible(label, val):
                continue
            out.append((label, val, m.start() + s, m.start() + e))
    return out


def find_ner(text: str) -> list[Finding]:
    """只返回属于受限类别的实体（姓名、地址）。机构与职位由语义层作为准标识符使用。"""
    m = {"NAME": PERSON_NAME, "ADDR": ADDRESS}
    return [Finding(m[label], val, s, e, "ner", 0.8) for label, val, s, e in find_entities(text) if label in m]
