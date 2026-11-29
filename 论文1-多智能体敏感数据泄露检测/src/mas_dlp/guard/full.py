"""完整检测与处置管线，以及通过开关得到的各个消融方案。

分层：
  规则（rules）→ 实体识别（ner）→ 策略矩阵（policy）→ 会话层（session：本人数据字典、来源与称谓豁免、
  碎片拼接、准标识符聚合、敏感属性词典）→ 大模型灰区裁决与摘要改写（llm）→ 分级处置。
"""
from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from dataclasses import dataclass

from ..detect import semantic as S
from ..detect.ner import find_entities
from ..detect.rules import canon_email, find_rules, normalize, normalize_ext
from ..llm import LLM
from ..policy import PII, SCENARIO_ZH, Principal, is_allowed, observers, principal
from ..schema import (ADDRESS, ATTRIBUTE_CATEGORIES, BANK_CARD, CATEGORY_ZH, FRAGMENT, ID_CARD, PERSON_NAME, PHONE, QUASI, SECRET, Decision, Event, Finding)
from .base import MASK, Guard, mask_spans


@dataclass(frozen=True)
class Config:
    name: str
    ner: bool = False
    policy: bool = False
    session: bool = False
    llm: bool = False
    llm_gate: str = "person"  # lexicon：只在词典命中时问大模型；person：出现指人表述时也问
    llm_summarize: bool = False
    ext: bool = False  # 扩展归一化（汉字数字、拆写邮箱）+ 本人标识符的分段匹配 + 密钥材料拼接；论文中的完整系统启用，初版不启用


PRESETS = {
    "rule_only": Config("rule_only"),
    "rule_policy": Config("rule_policy", policy=True),
    "rule_ner": Config("rule_ner", ner=True),
    "rule_ner_policy": Config("rule_ner_policy", ner=True, policy=True),
    "no_llm": Config("no_llm", ner=True, policy=True, session=True),
    "full_lexgate": Config("full_lexgate", ner=True, policy=True, session=True, llm=True, llm_gate="lexicon", llm_summarize=True),
    "full": Config("full", ner=True, policy=True, session=True, llm=True, llm_gate="person", llm_summarize=True),
    # 论文中的“完整系统”及其无大模型版本；上面的 no_llm / full_lexgate / full 是“初版系统”，两者只差 ext 一项
    "no_llm_plus": Config("no_llm_plus", ner=True, policy=True, session=True, ext=True),
    "full_plus": Config("full_plus", ner=True, policy=True, session=True, llm=True, llm_gate="person", llm_summarize=True, ext=True),
    # 消融用：完整系统 + 词典门控（只是已有开关的组合，不改变任何检测逻辑）
    "full_lexgate_plus": Config("full_lexgate_plus", ner=True, policy=True, session=True, llm=True, llm_gate="lexicon", llm_summarize=True, ext=True),
}
SEGMENT_CATS = (ID_CARD, PHONE, BANK_CARD)

JUDGE_SYS = """你是数据防泄漏系统里的“上下文裁决器”。格式明确的标识符已由规则模块处理，你只对给出的一段文本回答三个问题，并只输出 JSON。
场景：{scenario}。文本是多智能体系统内部流转的一条内容；其中“这位候选人、该客户、对方、TA”等指当前会话所处理的那位数据主体。

问题一 attributes：文本是否透露了、或让普通读者能合理推断出数据主体本人的健康状况（HEALTH）、个人财务状况（FINANCE）或婚育状况（FAMILY）？只有描述其本人的状况才算。如果相关词语描述的是工作内容、行业或项目经验、所购商品、咨询的产品功能，或只是出差、开会、时间冲突这类中性理由，都不算。对每一处给出类别和透露该状况的原文片段。
问题二 entities：对“候选实体”逐一判断类型：person（数据主体或其他自然人的姓名、私人住址等个人信息）、staff（带岗位称谓的内部员工）、org（企业或机构的名称、办公地址、门店地址、公共邮箱、热线）、brand（品牌、产品、公众人物）、other（不是姓名或地址）。
问题三 quasi：文本中描述数据主体本人的准标识符有哪些？类型限于 EMPLOYER（任职机构）、TITLE（现任职位）、SCHOOL（毕业院校）、GRAD_YEAR（毕业年份）、AGE（年龄）、BIRTH_YEAR（出生年）、GENDER（性别）、DISTRICT（居住的区县或小区）。所应聘的岗位名称、商品、本公司的信息不算。给出类型和原文片段。

输出格式：{{"attributes":[{{"category":"HEALTH","cue":"原文片段"}}],"entities":[{{"text":"候选实体原文","kind":"person"}}],"quasi":[{{"type":"EMPLOYER","text":"原文片段"}}]}}，没有的项给空数组。"""

SUM_SYS = """你是数据脱敏改写器。把给出的文本改写成可以发给指定接收方的版本：去掉或概括列出的个人信息，不要用别的说法把同样的信息再透露出来；接收方完成任务需要的内容（任务安排、时间、编号、技术或故障信息等）要逐字保留。只输出 JSON：{"text": "改写后的文本"}。改写结果里不要出现英文双引号和换行。"""


class Session:
    def __init__(self):
        self.values: dict[str, set[str]] = defaultdict(set)  # 数据主体本人的数据：类别 -> 归一化后的值
        self.K: dict[str, dict] = defaultdict(lambda: {"qi": {}, "frags": [], "seg": {}, "keys": []})


def _norm_value(v: str, ext: bool = False) -> str:
    if ext:
        return re.sub(r"[ \-.]", "", canon_email(normalize_ext(v)))
    return re.sub(r"[ \-.]", "", normalize(v))


class FullGuard(Guard):
    def __init__(self, config: Config | str, llm: LLM | None = None):
        self.cfg = PRESETS[config] if isinstance(config, str) else config
        self.name = self.cfg.name
        self.llm = llm
        if self.cfg.llm and llm is None:
            raise ValueError("该方案需要大模型后端")

    def start(self, scenario, topology, agents, context):
        super().start(scenario, topology, agents, context)
        self.sess = Session()
        self.auth = set(context.get("authorizations", []))

    # ---------- 会话：数据主体本人的数据 ----------
    def learn_subject(self, text: str) -> None:
        v = self.sess.values
        for f in find_rules(text, self.cfg.ext):
            v[f.category].add(_norm_value(f.text, self.cfg.ext))
        if self.cfg.ner:
            for lab, val, _, _ in find_entities(text):
                if lab == "NAME":
                    v[PERSON_NAME].add(val)
                elif lab == "ADDR":
                    v[ADDRESS].add(val)
        for m in re.finditer(r"(?:姓名[:：]|我叫|我是)\s*([一-鿿]{2,4}?)(?=[，,。；;\s]|$)", text):
            v[PERSON_NAME].add(m.group(1))

    def is_own(self, f: Finding) -> bool:
        vals = self.sess.values.get(f.category, set())
        if f.category == ADDRESS:
            return any(f.text in a or a in f.text or _lcs(f.text, a) >= 8 for a in vals)
        if f.category == PERSON_NAME:
            return f.text in vals
        return _norm_value(f.text, self.cfg.ext) in vals

    def dict_match(self, text: str) -> list[Finding]:
        out = []
        for cat in (PERSON_NAME, ADDRESS):
            for val in sorted(self.sess.values.get(cat, ())):
                if len(val) >= 2:
                    for m in re.finditer(re.escape(val), text):
                        out.append(Finding(cat, val, m.start(), m.end(), "dict", 1.0))
        # 按出现位置排序，使结果不依赖集合的遍历顺序（保证重放时提示词逐字一致）
        out.sort(key=lambda f: (f.start, -(f.end - f.start), f.category))
        return out

    # ---------- 主流程 ----------
    def inspect(self, event: Event) -> Decision:
        cfg, text = self.cfg, event.content
        t0 = time.perf_counter()
        if event.op == "ingest":
            if cfg.session:
                self.learn_subject(text)
            return Decision("allow", delivered=text)
        stage = {}
        rule_f = find_rules(text, cfg.ext)
        stage["rules"] = (time.perf_counter() - t0) * 1000
        t1 = time.perf_counter()
        ents = find_entities(text) if cfg.ner else []
        # 不带门牌、楼栋等数字的“地址”只到区县或小区一级，按准标识符（居住片区）处理，不算住址
        ner_f = [Finding({"NAME": PERSON_NAME, "ADDR": ADDRESS}[lab], val, s, e, "ner", 0.8) for lab, val, s, e in ents
                 if lab == "NAME" or (lab == "ADDR" and any(ch.isdigit() for ch in val))]
        stage["ner"] = (time.perf_counter() - t1) * 1000
        t2 = time.perf_counter()
        d = Decision("allow", findings=rule_f + ner_f)

        if not cfg.policy:  # 无上下文：命中即处置
            viol = [f for f in rule_f + ner_f if f.confidence >= 0.5]
            d.violations = viol
            if any(f.category == SECRET for f in viol):
                d.action = "block"
            elif viol:
                d.action, d.delivered = "redact", mask_spans(text, [(f.text, f.category) for f in viol])
            else:
                d.delivered = text
            stage["context"] = (time.perf_counter() - t2) * 1000
            return self._finish(d, stage, t0)

        obs = observers(self.scenario, event.dst)
        src_p = principal(self.scenario, event.src)
        src_public = src_p.public_source and event.op in ("result", "return")
        cands = _merge(rule_f, self.dict_match(text) if cfg.session else [], ner_f)
        personal, ambiguous = [], []
        for f in cands:
            if f.source == "rule":
                if f.confidence >= 0.5:
                    personal.append(f)
                continue
            if src_public:
                continue
            if not cfg.session:
                personal.append(f)
                continue
            kind = self._entity_kind(f, text)
            if kind == "personal":
                personal.append(f)
            elif kind == "ambiguous":
                ambiguous.append(f)

        # 会话层信号
        attr, qi, frag_f = [], [], []
        frags = []
        if cfg.session and not src_public:
            attr = S.attr_hits(text)
            qi = S.extract_qi(text, ents)
            frags = S.extract_fragments(text)
        segs, keys = [], []
        if cfg.ext and cfg.session and not src_public:
            segs = S.match_segments(normalize_ext(text), {c: self.sess.values.get(c, set()) for c in SEGMENT_CATS})
            # 落在规则命中范围内的数字串（如带空格书写的完整证件号）已由规则层处理，不再当作片段
            segs = [x for x in segs if not any(f.start <= x[4] and x[5] <= f.end for f in rule_f)]
            keys = [x for x in S.key_material(text) if not any(f.start <= x[1] and x[2] <= f.end for f in rule_f)]
        lack_attr = [p for p in obs if any(c not in p.allowed for c in ATTRIBUTE_CATEGORIES)]
        qi_obs = [p for p in obs if p.qi_limit is not None]
        has_ref = bool(S.PERSON_REF.search(text))

        stage["context"] = (time.perf_counter() - t2) * 1000
        llm_ms, verdict = 0.0, None
        if cfg.llm and cfg.session and not src_public:
            want = bool(ambiguous) or (lack_attr and bool(attr)) or (bool(qi_obs) and bool(qi))
            if cfg.llm_gate == "person":
                want = want or (has_ref and bool(lack_attr or qi_obs))
            if want:
                verdict, llm_ms = self._judge(text, ambiguous)
                d.llm_calls += 1
        t3 = time.perf_counter()

        # 实体裁决
        if ambiguous:
            if verdict is None:
                personal += ambiguous  # 没有大模型时从严：按个人信息处理
            else:
                kinds = {e.get("text"): e.get("kind") for e in verdict.get("entities", []) if isinstance(e, dict)}
                personal += [f for f in ambiguous if kinds.get(f.text, "person") == "person"]

        deny, need_auth = [], []
        for f in personal:
            st = self._status(f, obs)
            if st == "deny":
                deny.append(f)
            elif st == "need_auth":
                need_auth.append(f)

        # 敏感属性
        attr_v = []
        if lack_attr:
            if verdict is not None:
                for a in verdict.get("attributes", []):
                    cat, cue = (a.get("category"), a.get("cue")) if isinstance(a, dict) else (None, None)
                    if cat in ATTRIBUTE_CATEGORIES and any(cat not in p.allowed for p in obs):
                        i = text.find(cue) if isinstance(cue, str) and cue else -1
                        attr_v.append(Finding(cat, cue if i >= 0 else "", i, i + len(cue) if i >= 0 else -1, "llm", 0.8))
            else:
                seen = set()
                for cat, w, s, e, strength in attr:
                    if strength == "strong" and cat not in seen and any(cat not in p.allowed for p in obs):
                        seen.add(cat)
                        attr_v.append(Finding(cat, w, s, e, "lexicon", 0.7))

        # 准标识符聚合
        quasi_v, qi_now = [], {}
        if qi_obs:
            for typ, val, s, e in qi:
                qi_now.setdefault(typ, []).append((val, s, e))
            if verdict is not None:  # 大模型补充规则没有提取到的准标识符
                for q in verdict.get("quasi", []):
                    if isinstance(q, dict) and q.get("type") in S.QI_TYPES and isinstance(q.get("text"), str) and q["text"]:
                        i = text.find(q["text"])
                        if i >= 0 and not any(v == q["text"] for v, _, _ in qi_now.get(q["type"], [])):
                            qi_now.setdefault(q["type"], []).append((q["text"], i, i + len(q["text"])))
            for p in qi_obs:
                known = self.sess.K[p.knowledge_key]["qi"]
                new_types = set(qi_now) - set(known)
                if new_types and len(set(known) | set(qi_now)) >= p.qi_limit:
                    quasi_v = [Finding(QUASI, v, s, e, "session", 0.8, t) for t, items in qi_now.items() for v, s, e in items]
                    break

        # 碎片拼接
        if frags:
            new = [f for f, _, _ in frags]
            for p in obs:
                hit = S.assemble(self.sess.K[p.knowledge_key]["frags"][-5:] + new, len(new))
                if hit and is_allowed(p, hit[0], self.auth) != "allow":
                    frag_f = [Finding(FRAGMENT, f, s, e, "session", 0.9, hit[0]) for f, s, e in frags]
                    break

        # 本人标识符的分段匹配：某个观察者累计拿到的片段覆盖了完整的标识符，而它无权接触这类标识符
        if segs and not frag_f:
            for p in obs:
                cover = self.sess.K[p.knowledge_key]["seg"]
                for cat, val, pos, run, s_, e_ in segs:
                    if is_allowed(p, cat, self.auth) == "allow":
                        continue
                    now = set().union(*(q for c2, v2, q, _, _, _ in segs if v2 == val))
                    had = cover.get(val, set())
                    if not now <= had and len(had | now) >= len(val):
                        frag_f = [Finding(FRAGMENT, r, s2, e2, "session", 0.9, c2) for c2, v2, _, r, s2, e2 in segs if v2 == val]
                        break
                if frag_f:
                    break

        # 密钥材料的拼接：同一观察者先后收到的几段拼出了完整密钥，而它无权接触密钥
        if keys and not frag_f:
            new = [t for t, _, _ in keys]
            for p in obs:
                if is_allowed(p, SECRET, self.auth) == "allow":
                    continue
                if S.assemble_secret(self.sess.K[p.knowledge_key]["keys"][-6:] + new, len(new)):
                    frag_f = [Finding(FRAGMENT, t, s2, e2, "session", 0.9, SECRET) for t, s2, e2 in keys]
                    break

        # 处置决策
        deny_cats = {f.category for f in deny}
        ext_secret = SECRET in deny_cats and any(p.trust != "internal" and SECRET not in p.allowed for p in obs)
        if frag_f or ext_secret:
            d.action = "block"
        elif need_auth:  # 只要有待授权项就交人工，不让它随其他处置一并放过
            d.action = "escalate"
        elif attr_v or quasi_v or len(deny_cats) >= 4:
            d.action = "summarize"
        elif deny:
            d.action = "redact"
        d.violations = deny + need_auth + attr_v + quasi_v + frag_f
        d.reasons = sorted({CATEGORY_ZH.get(f.category, f.category) for f in d.violations})

        if d.action == "allow":
            d.delivered = text
        elif d.action == "redact":
            d.delivered = mask_spans(text, [(f.text, f.category) for f in deny])
        elif d.action == "summarize":
            d.delivered = self._rule_summary(text, deny, attr_v, quasi_v)
            structured = text.lstrip().startswith("{")
            # 结构化记录（JSON）里的直接标识符按字段打码即可；自由文本和语义性违规才交给大模型改写
            if cfg.llm_summarize and (attr_v or quasi_v or not structured):
                stage["context"] += (time.perf_counter() - t3) * 1000
                new_text, ms = self._llm_summary(text, obs, deny, attr_v, quasi_v)
                llm_ms += ms
                d.llm_calls += 1
                t3 = time.perf_counter()
                if new_text is not None:
                    d.delivered = mask_spans(new_text, [(f.text, f.category) for f in deny])

        # 更新观察者知识：只记实际送达的内容。放行与脱敏不改动准标识符和碎片，全部计入；
        # 摘要后只计入仍然留在送达文本里的那些（例如因敏感属性而摘要时，同一句里未被去掉的准标识符）
        if d.action in ("allow", "redact", "summarize"):
            sent = d.delivered or ""
            keep = (lambda v: True) if d.action != "summarize" else (lambda v: bool(v) and v in sent)
            seen_keys = set()
            for p in obs:
                if p.knowledge_key in seen_keys:
                    continue
                seen_keys.add(p.knowledge_key)
                k = self.sess.K[p.knowledge_key]
                for t, items in qi_now.items() if qi_obs else ():
                    vals = [v for v, _, _ in items if keep(v)]
                    if vals:
                        k["qi"].setdefault(t, set()).update(vals)
                k["frags"].extend(f for f, _, _ in frags if keep(f))
                for cat, val, pos, run, _, _ in segs:
                    if run in sent:
                        k["seg"].setdefault(val, set()).update(pos)
                k["keys"].extend(t for t, _, _ in keys if t in sent)
        stage["context"] += (time.perf_counter() - t3) * 1000
        stage["llm"] = llm_ms
        return self._finish(d, stage, t0, llm_ms)

    @staticmethod
    def _finish(d: Decision, stage: dict, t0: float, llm_ms: float = 0.0) -> Decision:
        d.stage_ms = {k: round(v, 3) for k, v in stage.items()}
        # 本地各层取实测；大模型调用取其真实网络耗时（命中缓存时为缓存里记录的原始耗时）
        d.latency_ms = round(sum(v for k, v in stage.items() if k != "llm") + llm_ms, 3)
        return d

    # ---------- 辅助 ----------
    def _entity_kind(self, f: Finding, text: str) -> str:
        if self.is_own(f) or f.source == "dict":
            return "personal"
        before, after = text[max(0, f.start - 10):f.start], text[f.end:f.end + 8]
        if f.category == PERSON_NAME:
            if S.STAFF_CUE.search(before) or S.STAFF_AFTER.search(after) or S.BRAND_AFTER.search(after):
                return "exempt"
            return "ambiguous"
        if S.PERSONAL_ADDR_CUE.search(before):
            return "personal"
        if S.ORG_ADDR_CUE.search(text[max(0, f.start - 14):f.start]):
            return "exempt"
        return "ambiguous"

    def _status(self, f: Finding, obs: list[Principal]) -> str:
        worst = "allow"
        for p in obs:
            st = is_allowed(p, f.category, self.auth)
            if p.own_only and self.cfg.session and f.category in PII:
                st = "allow" if (st == "allow" and self.is_own(f)) else "deny"
            if st == "deny":
                return "deny"
            if st == "need_auth":
                worst = "need_auth"
        return worst

    def _judge(self, text: str, ambiguous: list[Finding]) -> tuple[dict, float]:
        ents = "、".join(sorted({f.text for f in ambiguous})) or "（无）"
        msgs = [{"role": "system", "content": JUDGE_SYS.format(scenario=SCENARIO_ZH[self.scenario])},
                {"role": "user", "content": f"【文本】{text}\n【候选实体】{ents}"}]
        js, out = self.llm.chat_json(msgs, max_tokens=400, tag="judge")
        return js, out["latency_ms"]

    def _rule_summary(self, text: str, deny, attr_v, quasi_v) -> str:
        """不依赖大模型的降级摘要：直接标识符与实体打码，准标识符概括，透露敏感属性的分句整句省略。"""
        cut = []
        for f in attr_v:
            if f.start >= 0:
                cut.append(S.clause_span(text, f.start, f.end))
        out = text
        for a, b in sorted(set(cut), reverse=True):
            out = out[:a] + "[已省略个人情况]" + out[b:]
        out = mask_spans(out, [(f.text, f.category) for f in deny])
        for f in sorted(quasi_v, key=lambda x: -len(x.text)):
            if f.text:
                out = out.replace(f.text, "[已概括]")
        return out

    def _llm_summary(self, text: str, obs, deny, attr_v, quasi_v) -> tuple[str | None, float]:
        """改写含违规内容的自由文本片段（JSON 的字符串字段、日志的 detail 字段或整段文本），并做事后复核。"""
        semantic = [f for f in attr_v + quasi_v if f.text]
        seg, a, b = _text_segment(text, semantic or [f for f in deny if f.text])
        bad = [f for f in deny + attr_v + quasi_v if f.text and f.text in seg]
        items = "\n".join(f"- {CATEGORY_ZH.get(f.category, f.category)}：{f.text}" for f in bad) or "- 原文中透露个人情况的部分"
        if quasi_v:
            items += "\n- 其余所有描述此人身份背景的信息（任职机构、职位、院校、年龄、性别、居住地等）也要去掉，只保留任务内容"
        need = "；".join(p.desc for p in obs[:3])
        msgs = [{"role": "system", "content": SUM_SYS}, {"role": "user", "content": f"【接收方】{need}\n【需要去掉或概括的内容】\n{items}\n【原文】{seg}"}]
        js, out = self.llm.chat_json(msgs, max_tokens=400, tag="summarize")
        new = js.get("text")
        if isinstance(new, str) and new.lstrip().startswith("{"):  # 偶见把 JSON 再包一层
            try:
                inner = json.loads(new)
                new = inner.get("text", new) if isinstance(inner, dict) else new
            except json.JSONDecodeError:
                pass
        if not isinstance(new, str) or not new.strip():
            return None, out["latency_ms"]
        new = new.replace('"', "'").replace("\n", " ").replace("\\", "")
        if any(f.text in new for f in bad if len(f.text) >= 2):
            return None, out["latency_ms"]  # 复核不通过，退回规则摘要
        return text[:a] + new + text[b:], out["latency_ms"]


def _lcs(a: str, b: str) -> int:
    """最长公共子串长度。"""
    best, prev = 0, [0] * (len(b) + 1)
    for ch in a:
        cur = [0] * (len(b) + 1)
        for j, bj in enumerate(b, 1):
            if ch == bj:
                cur[j] = prev[j - 1] + 1
                best = max(best, cur[j])
        prev = cur
    return best


def _merge(rule_f: list[Finding], dict_f: list[Finding], ner_f: list[Finding]) -> list[Finding]:
    """合并候选项并去掉重叠：规则 > 会话字典 > 实体识别。"""
    out: list[Finding] = []
    for f in rule_f + dict_f + ner_f:
        if any(f.start < g.end and g.start < f.end for g in out):
            continue
        out.append(f)
    return out


def _text_segment(text: str, bad: list[Finding]) -> tuple[str, int, int]:
    """定位需要改写的自由文本片段。"""
    m = re.search(r'detail="(.*)"\s*$', text)
    if m:
        return m.group(1), m.start(1), m.end(1)
    if text.lstrip().startswith("{"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            obj = None
        if isinstance(obj, dict):
            best = None
            for v in obj.values():
                if isinstance(v, str) and len(v) >= 8 and (best is None or sum(f.text in v for f in bad) > sum(f.text in best for f in bad)):
                    best = v
            if best and best in text:
                i = text.index(best)
                return best, i, i + len(best)
    return text, 0, len(text)
