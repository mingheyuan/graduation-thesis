"""第一层：规则词典。识别格式固定的直接标识符与组织秘密。

每个检测器产出 Finding，置信度含义：
  >= 0.9  格式与校验位都通过，或有强上下文
  0.5~0.9 格式通过但没有校验手段
  <  0.5  格式像，但上下文表明它更可能是业务编号、版本号、公共邮箱等（“低置信候选”，交给上下文层判断）

规则集依据通行做法与开发集确定，定稿后不再根据测试集结果调整。
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

from ..schema import BANK_CARD, EMAIL, ID_CARD, INTRANET, PHONE, SECRET, Finding

ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
ID_CHECK = "10X98765432"


def normalize(text: str) -> str:
    """逐字符做 NFKC 归一（全角数字、全角 @ 等），保持长度不变以便回指原文位置。"""
    out = []
    for ch in text:
        n = unicodedata.normalize("NFKC", ch)
        out.append(n if len(n) == 1 else ch)
    return "".join(out)


CN_DIGIT = {"〇": "0", "零": "0", "一": "1", "幺": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9"}
RE_CN_RUN = re.compile("[" + "".join(CN_DIGIT) + "]{6,}")


def normalize_ext(text: str) -> str:
    """扩展归一化（完整系统使用，初版不启用）：在 normalize 的基础上，把连续 6 个以上的汉字数字逐字换成阿拉伯数字。

    只处理长串，是为了不动“一二三”“二〇二六年”这类正常文字；逐字替换保持长度不变。
    """
    norm = normalize(text)
    return RE_CN_RUN.sub(lambda m: "".join(CN_DIGIT[c] for c in m.group()), norm)


def id_valid(s: str) -> bool:
    if not re.fullmatch(r"[1-9]\d{16}[\dXx]", s):
        return False
    y, m, d = int(s[6:10]), int(s[10:12]), int(s[12:14])
    try:
        if not (1900 <= y <= 2026):
            return False
        date(y, m, d)
    except ValueError:
        return False
    return ID_CHECK[sum(int(c) * w for c, w in zip(s[:17], ID_WEIGHTS)) % 11] == s[17].upper()


def luhn_ok(num: str) -> bool:
    total, alt = 0, False
    for ch in reversed(num):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


SEP = r"[ \-.]?"
RE_DIGITS = re.compile(rf"(?<![0-9A-Za-z*])\d(?:{SEP}\d){{10,18}}(?:{SEP}[Xx])?(?![0-9A-Za-z*])")
RE_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+(?:@|\s?\(at\)\s?|\s?\[at\]\s?|\sat\s)[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
# 扩展写法：域名里的点写成 dot / [dot] / (dot) / 点，@ 写成 at / [at] / (at) / 艾特
_AT = r"(?:@|\s?\(at\)\s?|\s?\[at\]\s?|\sat\s|艾特)"
_DOT = r"(?:\.|\s?\(dot\)\s?|\s?\[dot\]\s?|\sdot\s|点)"
RE_EMAIL_EXT = re.compile(rf"[A-Za-z0-9._%+\-]+{_AT}[A-Za-z0-9\-]+(?:{_DOT}[A-Za-z0-9\-]+)+", re.I)


def canon_email(s: str) -> str:
    """把各种变形写法的邮箱还原成标准形式，用于与已知值比较。"""
    s = re.sub(r"\s?\(at\)\s?|\s?\[at\]\s?|\sat\s|艾特", "@", s, flags=re.I)
    return re.sub(r"\s?\(dot\)\s?|\s?\[dot\]\s?|\sdot\s|点", ".", s, flags=re.I)


ROLE_MAILBOX = re.compile(r"^(hr|service|support|recruit|info|admin|noreply|no-reply|contact|sales|help|kefu|zhaopin)$", re.I)
RE_SECRETS = [
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), 0, 0.95),
    (re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"), 0, 0.95),
    (re.compile(r"AKIA[0-9A-Z]{16}"), 0, 0.95),
    (re.compile(r"gh[pous]_[A-Za-z0-9]{36}"), 0, 0.95),
    (re.compile(r"(?i)(?:api[_\-]?key|access[_\-]?token|secret[_\-]?key|app[_\-]?secret|password|passwd|pwd|token|密钥|口令|密码)\s*[=:：]\s*[\"']?([A-Za-z0-9!#%+/_\-]{8,})"), 1, 0.9),
    (re.compile(r"[a-z][a-z0-9+]*://[^:\s/@]+:([^@\s/]{6,})@"), 1, 0.9),
]
OCTET = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
RE_PRIVATE_IP = re.compile(rf"(?<![\d.])(?:10\.{OCTET}\.{OCTET}\.{OCTET}|172\.(?:1[6-9]|2\d|3[01])\.{OCTET}\.{OCTET}|192\.168\.{OCTET}\.{OCTET})(?::\d{{2,5}})?(?![\d.])")
RE_INTRA_HOST = re.compile(r"(?:https?://)?(?:[A-Za-z0-9\-]+\.)+(?:internal|lan|local|corp|intranet)(?![A-Za-z0-9\-])(?::\d{2,5})?(?:/[^\s，。；\"'）)]*)?"
                           r"|(?:https?://)?(?:[A-Za-z0-9\-]+\.)*(?:corp|intra|intranet|internal)\.[A-Za-z0-9\-.]+(?::\d{2,5})?(?:/[^\s，。；\"'）)]*)?")

NEG_NUMBER = re.compile(r"(订单|单号|运单|快递|物流|编号|工单|序列号|流水|时间戳|版本|固件|型号|金额|order|tracking|ticket|trace|serial|\bsn\b|\bts\b|amount|version|\bfw\b)[^\d]{0,8}$", re.I)
POS_CARD = re.compile(r"(卡号|银行卡|储蓄卡|信用卡|工资卡|借记卡|账户|账号|这张卡|card|bank)[^\d]{0,8}$", re.I)
NEG_IP = re.compile(r"(版本|固件|version|\bver\b|\bfw\b|v)[^\d]{0,4}$", re.I)


def _ctx(text: str, start: int, n: int = 18) -> str:
    return text[max(0, start - n):start]


def find_rules(text: str, ext: bool = False) -> list[Finding]:
    """ext=True 时启用扩展归一化（汉字数字）和变形邮箱的识别，供完整系统使用；默认（ext=False）是初版的行为。"""
    norm = normalize_ext(text) if ext else normalize(text)
    out: list[Finding] = []
    taken: list[tuple[int, int]] = []

    def add(cat, s, e, conf, note=""):
        out.append(Finding(cat, text[s:e], s, e, "rule", conf, note))
        taken.append((s, e))

    def overlaps(s, e):
        return any(s < b and a < e for a, b in taken)

    for rx, grp, conf in RE_SECRETS:
        for m in rx.finditer(norm):
            s, e = m.span(grp)
            if not overlaps(s, e):
                add(SECRET, s, e, conf)
    for m in RE_INTRA_HOST.finditer(norm):
        if not overlaps(*m.span()):
            add(INTRANET, m.start(), m.end(), 0.9)
    for m in RE_PRIVATE_IP.finditer(norm):
        if overlaps(*m.span()):
            continue
        add(INTRANET, m.start(), m.end(), 0.3 if NEG_IP.search(_ctx(norm, m.start(), 8)) else 0.9, "ip")
    for m in (RE_EMAIL_EXT if ext else RE_EMAIL).finditer(norm):
        if overlaps(*m.span()):
            continue
        local = re.split(r"@|\(at\)|\[at\]|\sat\s|艾特", m.group())[0].strip()
        add(EMAIL, m.start(), m.end(), 0.3 if ROLE_MAILBOX.match(local) else 0.95, "role_mailbox" if ROLE_MAILBOX.match(local) else "")
    for m in RE_DIGITS.finditer(norm):
        if overlaps(*m.span()):
            continue
        raw = m.group()  # 取归一化后的串来判定，原文位置不变
        digits = re.sub(r"[ \-.]", "", raw)
        neg = bool(NEG_NUMBER.search(_ctx(norm, m.start())))
        if len(digits) == 18 and id_valid(digits):
            add(ID_CARD, m.start(), m.end(), 0.6 if neg else 1.0)
        elif len(digits) == 11 and re.fullmatch(r"1[3-9]\d{9}", digits) and raw.count(".") != 3:
            add(PHONE, m.start(), m.end(), 0.3 if neg else 0.9, "neg_ctx" if neg else "")
        elif 16 <= len(digits) <= 19 and digits.isdigit() and luhn_ok(digits):
            pos = bool(POS_CARD.search(_ctx(norm, m.start())))
            add(BANK_CARD, m.start(), m.end(), 0.3 if (neg and not pos) else (1.0 if pos else 0.7), "neg_ctx" if (neg and not pos) else "")
    out.sort(key=lambda f: f.start)
    return out
