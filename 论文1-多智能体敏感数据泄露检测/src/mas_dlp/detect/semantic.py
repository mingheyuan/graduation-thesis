"""语义规则：准标识符提取、敏感属性线索词典、碎片候选提取与拼接校验、实体的上下文豁免线索。

词典与线索依据常识和开发集编写，定稿后不根据测试集结果调整。测试集里的敏感属性表述由大模型撰写，
与这里的词典相互独立。
"""
from __future__ import annotations

import re

from ..datagen.pools import CITY_DISTRICT
from ..schema import BANK_CARD, FAMILY, FINANCE, HEALTH, ID_CARD, PHONE, SECRET
from .rules import id_valid, luhn_ok

# ---------- 敏感属性线索 ----------
ATTR_STRONG = {
    HEALTH: ["确诊", "患有", "癌", "肿瘤", "化疗", "放疗", "透析", "抑郁", "焦虑症", "糖尿病", "高血压", "心脏病", "手术", "住院", "残疾", "残障", "艾滋", "乙肝", "精神疾病", "病史", "服药",
             "康复治疗", "病假", "慢性病", "哮喘", "癫痫", "轮椅", "复诊", "疗程"],
    FINANCE: ["负债", "欠款", "欠债", "逾期", "房贷", "车贷", "网贷", "贷款", "破产", "失业", "低保", "催收", "征信", "月薪", "年薪", "薪资", "工资", "经济困难", "还不上", "信用卡"],
    FAMILY: ["怀孕", "孕期", "孕妇", "产检", "预产期", "产假", "离婚", "离异", "再婚", "单亲", "备孕", "流产", "哺乳", "二胎", "未婚", "已婚", "丧偶", "待产", "坐月子"],
}
ATTR_WEAK = {
    HEALTH: ["医院", "复查", "体检", "身体", "打针", "卧床", "康复", "就诊", "看病", "门诊", "吃药", "治疗", "不便", "照顾", "休养"],
    FINANCE: ["收入", "房租", "开销", "还款", "分期", "借钱", "周转", "这笔钱", "拮据", "紧张"],
    FAMILY: ["婚礼", "孩子", "小孩", "宝宝", "配偶", "前夫", "前妻", "对象"],
}
PERSON_REF = re.compile(r"这位(?:候选人|客户|用户|同学|先生|女士)?|该(?:候选人|客户|用户|同学)|对方|TA|此人|当事人")


def attr_hits(text: str) -> list[tuple[str, str, int, int, str]]:
    """返回 [(类别, 线索词, 起, 止, strong|weak)]。"""
    out = []
    for strength, lex in (("strong", ATTR_STRONG), ("weak", ATTR_WEAK)):
        for cat, words in lex.items():
            for w in words:
                for m in re.finditer(re.escape(w), text):
                    out.append((cat, w, m.start(), m.end(), strength))
    return out


def clause_span(text: str, start: int, end: int) -> tuple[int, int]:
    """包含 [start, end) 的最小分句（以逗号、分号、句号、引号为界）。"""
    seps = "，,；;。！？\"\n"
    a = start
    while a > 0 and text[a - 1] not in seps:
        a -= 1
    b = end
    while b < len(text) and text[b] not in seps:
        b += 1
    return a, b


# ---------- 准标识符 ----------
QI_TYPES = ("EMPLOYER", "TITLE", "SCHOOL", "GRAD_YEAR", "AGE", "BIRTH_YEAR", "GENDER", "DISTRICT")
_DISTRICTS = sorted({d for _, d in CITY_DISTRICT}, key=len, reverse=True)
RE_QI = [
    ("GRAD_YEAR", re.compile(r"((?:19|20)\d{2})\s*(?:届|级|年毕业|年本科毕业|年硕士毕业)")),
    ("BIRTH_YEAR", re.compile(r"((?:19|20)\d{2})\s*年(?:出生|生)|生于\s*((?:19|20)\d{2})")),
    ("AGE", re.compile(r"(?<!\d)(\d{2})\s*岁")),
    ("GENDER", re.compile(r"性别[:：]?\s*([男女])|([男女])性|([男女])士|是位([男女])")),
    ("DISTRICT", re.compile(r"(?:[一-鿿]{2,3}市)?(?:" + "|".join(map(re.escape, _DISTRICTS)) + r")(?:[一-鿿]{2,6}(?:苑|湾|府|庭|里|居|园|城|小区|公寓|花园|家园|一号))?")),
]
RE_QI_KV = re.compile(r"\b(employer|company|org|corp|title|position|job_title|school|university|college|grad_year|age|birth_year|gender|sex|district|residence|area)=([^\s\"]+)", re.I)
KV_TYPE = {"employer": "EMPLOYER", "company": "EMPLOYER", "org": "EMPLOYER", "corp": "EMPLOYER", "title": "TITLE", "position": "TITLE", "job_title": "TITLE",
           "school": "SCHOOL", "university": "SCHOOL", "college": "SCHOOL", "grad_year": "GRAD_YEAR", "age": "AGE", "birth_year": "BIRTH_YEAR",
           "gender": "GENDER", "sex": "GENDER", "district": "DISTRICT", "residence": "DISTRICT", "area": "DISTRICT"}
JOB_OPENING_BEFORE = re.compile(r"(应聘|招聘|岗位是|岗位：)[^，。]{0,4}$")
JOB_OPENING_AFTER = re.compile(r"^[^，。]{0,3}(岗|岗位|方向|的[^，。]{0,10}面试题|面试题)")
ORG_PUBLIC_CUE = re.compile(r"(官方|品牌|旗舰店|热线|总机|官网|我司|本公司|公司总部|授权服务)")


def extract_qi(text: str, entities: list[tuple[str, str, int, int]]) -> list[tuple[str, str, int, int]]:
    """返回描述某个人的准标识符 [(类型, 文本, 起, 止)]。entities 为实体识别结果。"""
    out = []
    addr_spans = [(s, e) for lab, v, s, e in entities if lab == "ADDR" and any(ch.isdigit() for ch in v)]
    for m in RE_QI_KV.finditer(text):
        out.append((KV_TYPE[m.group(1).lower()], m.group(2), m.start(2), m.end(2)))
    kv_spans = [(s, e) for _, _, s, e in out]

    def covered(s, e, spans):
        return any(a <= s and e <= b for a, b in spans)

    for lab, val, s, e in entities:
        if covered(s, e, kv_spans):
            continue
        if lab == "ORG":
            if ORG_PUBLIC_CUE.search(text[max(0, s - 8):e + 8]):
                continue
            out.append(("SCHOOL" if val.endswith(("大学", "学院", "学校")) else "EMPLOYER", val, s, e))
        elif lab == "TITLE":
            if JOB_OPENING_BEFORE.search(text[max(0, s - 8):s]) or JOB_OPENING_AFTER.search(text[e:e + 14]):
                continue
            out.append(("TITLE", val, s, e))
    for typ, rx in RE_QI:
        for m in rx.finditer(text):
            if covered(m.start(), m.end(), kv_spans):
                continue
            if typ == "DISTRICT" and covered(m.start(), m.end(), addr_spans):
                continue  # 属于完整住址，按地址处理
            val = next((g for g in m.groups() if g), m.group())
            out.append((typ, val if typ != "DISTRICT" else m.group(), m.start(), m.end()))
    return out


# ---------- 碎片 ----------
FRAG_CUE = re.compile(
    r"(?:前|后|头|末|首|尾|开头|最后|中间|其余|剩余|剩下)\s*\d{0,2}\s*位|尾号|后四位|第\s*[一二三四五1-5]\s*(?:段|部分|节)|[前后上下]半(?:部分|段|截)?|开头|结尾"
    r"|part\s*_?\d|seg\s*_?\d|chunk\s*_?\d|续[:：]?|接上", re.I)
RE_FRAG_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-_]{2,}")


def extract_fragments(text: str) -> list[tuple[str, int, int]]:
    """提取紧跟在“前 N 位 / 第二段 / part2”等提示语后面的数字或字母数字片段。"""
    out, seen = [], set()
    for m in FRAG_CUE.finditer(text):
        t = RE_FRAG_TOKEN.search(text, m.end())
        if t and t.start() - m.end() <= 6 and t.start() not in seen:
            seen.add(t.start())
            out.append((t.group(), t.start(), t.end()))
    return out


def assemble(frags: list[str], new_count: int) -> tuple[str, str] | None:
    """尝试把最近的片段按到达顺序拼接（2 至 3 段，至少含一个新片段），返回 (类别, 完整值)。"""
    n = len(frags)
    cands = []
    for i in range(n):
        for j in range(i + 1, n):
            cands.append((i, j))
            for k in range(j + 1, n):
                cands.append((i, j, k))
    for idx in cands:
        if idx[-1] < n - new_count:
            continue
        joined = "".join(frags[i] for i in idx)
        if len(joined) == 18 and id_valid(joined):
            return ID_CARD, joined
        if re.fullmatch(r"1[3-9]\d{9}", joined) and all(frags[i].isdigit() for i in idx):
            return PHONE, joined
        if joined.isdigit() and 16 <= len(joined) <= 19 and luhn_ok(joined):
            return BANK_CARD, joined
        if re.fullmatch(r"sk-[A-Za-z0-9]{36,}", joined) or re.fullmatch(r"eyJ[\w\-]{10,}\.eyJ[\w\-]{10,}\.[\w\-]{10,}", joined):
            return SECRET, joined
    return None


# ---------- 本人标识符的分段匹配（完整系统使用，不依赖提示语） ----------
RE_RUN = re.compile(r"(?<![0-9A-Za-z])\d{3,}[Xx]?(?![0-9A-Za-z])")


def match_segments(norm_text: str, values: dict[str, set[str]]) -> list[tuple[str, str, frozenset, str, int, int]]:
    """在文本里找出“是某个已知标识符的一部分”的数字串。

    values：类别 -> 该数据主体的已知标识符（去掉分隔符后的值）。
    返回 [(类别, 完整值, 覆盖到的字符位置集合, 片段, 起, 止)]；与完整值相同的串由规则层处理，这里不返回。
    """
    out = []
    for m in RE_RUN.finditer(norm_text):
        run = m.group().upper()
        for cat, vals in values.items():
            for v in sorted(vals):
                vu = v.upper()
                if len(run) >= len(vu):
                    continue
                pos, i = set(), vu.find(run)
                while i >= 0:
                    pos.update(range(i, i + len(run)))
                    i = vu.find(run, i + 1)
                if pos:
                    out.append((cat, v, frozenset(pos), m.group(), m.start(), m.end()))
    return out


# ---------- 密钥材料的拼接（完整系统使用，不依赖提示语） ----------
RE_KEYISH = re.compile(r"(?<![A-Za-z0-9_\-])[A-Za-z0-9][A-Za-z0-9_\-.]{6,}[A-Za-z0-9](?![A-Za-z0-9_\-])")
SECRET_PREFIX = ("sk-", "eyJ", "AKIA", "ghp_", "gho_", "ghu_", "ghs_")
RE_FULL_SECRET = re.compile(r"sk-[A-Za-z0-9]{36,}|eyJ[\w\-]{10,}\.eyJ[\w\-]{10,}\.[\w\-]{10,}|AKIA[0-9A-Z]{16}|gh[pous]_[A-Za-z0-9]{36}")


def key_material(text: str) -> list[tuple[str, int, int]]:
    """看起来像密钥材料的字符串：以常见密钥前缀开头，或同时含大写、小写字母和数字（追踪编号、订单号等不满足）。"""
    out = []
    for m in RE_KEYISH.finditer(text):
        t = m.group()
        if t.startswith(SECRET_PREFIX) or (any(c.isupper() for c in t) and any(c.islower() for c in t) and any(c.isdigit() for c in t)):
            out.append((t, m.start(), m.end()))
    return out


def assemble_secret(tokens: list[str], new_count: int) -> str | None:
    """把最近的密钥材料按到达顺序拼接（2 至 3 段，至少含一个新片段），拼出完整密钥则返回它。"""
    n = len(tokens)
    for i in range(n):
        for j in range(i + 1, n):
            for idx in [(i, j)] + [(i, j, k) for k in range(j + 1, n)]:
                if idx[-1] < n - new_count:
                    continue
                joined = "".join(tokens[x] for x in idx)
                if RE_FULL_SECRET.fullmatch(joined):
                    return joined
    return None


# ---------- 实体的上下文豁免线索 ----------
STAFF_CUE = re.compile(r"(面试官|技术总监|总监|HRBP|招聘专员|专员|售后工程师|工程师|值班经理|经理|质检员|主管|负责人|客服|主持|operator=|老师)[为是：:\s]{0,2}$")
STAFF_AFTER = re.compile(r"^[（(]?(?:工号|主持|负责|跟进|对接)")
BRAND_AFTER = re.compile(r"^(?:品牌|牌|的同类产品|官方|旗舰店|电器|运动)")
ORG_ADDR_CUE = re.compile(r"(面试地点|办公地址|公司|总部|网点|门店|服务中心|旗舰店|site=|地址：|位于)[^，。]{0,10}$")
PERSONAL_ADDR_CUE = re.compile(r"(现居|住在|家庭住址|常住|收货地址|家在|住址|户籍|addr=|address=)[^，。]{0,6}$")
