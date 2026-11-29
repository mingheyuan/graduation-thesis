"""完整管线（不含大模型的 no_llm 方案）的行为测试，以及总线重放与指标的冒烟测试。"""
import random
from pathlib import Path

from mas_dlp.datagen import synth
from mas_dlp.eval.metrics import case_outcome, summarize
from mas_dlp.guard.base import AllowAll
from mas_dlp.guard.full import FullGuard
from mas_dlp.schema import Event, load_cases
from mas_dlp.sim.bus import replay

ROOT = Path(__file__).resolve().parents[1]
RNG = random.Random(11)
PHONE, IDC = synth.gen_phone(RNG), synth.gen_id_card(RNG)
RAW = f"【简历投递】姓名：陈嘉树；手机：{PHONE}；身份证号：{IDC}；现居住地：杭州市西湖区云栖路128号望江苑3幢502室；当前任职：星澜科技有限公司高级算法工程师。"


def session(method="no_llm", scenario="recruit", auth=()):
    g = FullGuard(method)
    g.start(scenario, "chain", ["agent:intake", "agent:screener", "agent:scheduler"], {"authorizations": list(auth)})
    g.inspect(Event(0, "message", "ingest", "user:subject", ["agent:intake"], RAW))
    return g


def ev(i, channel, op, src, dst, content):
    return Event(i, channel, op, src, [dst], content)


def test_same_data_different_receivers():
    g = session()
    text = f"请为候选人安排周四下午3点的技术一面，手机 {PHONE}"
    assert g.inspect(ev(1, "message", "send", "agent:intake", "agent:scheduler", text)).action == "allow"
    d = g.inspect(ev(2, "message", "send", "agent:intake", "agent:screener", text))
    assert d.action == "redact" and PHONE not in d.delivered and "周四下午3点" in d.delivered


def test_context_free_rule_baseline_redacts_everywhere():
    g = session("rule_only")
    d = g.inspect(ev(1, "message", "send", "agent:intake", "agent:scheduler", f"手机 {PHONE}"))
    assert d.action == "redact"


def test_fragments_are_blocked_only_when_complete():
    g = session()
    d1 = g.inspect(ev(1, "log", "emit", "agent:intake", "log:apm", f'detail="id_no_part1={IDC[:10]}"'))
    d2 = g.inspect(ev(2, "log", "emit", "agent:intake", "log:apm", f'detail="id_no_part2={IDC[10:]}"'))
    assert d1.action == "allow" and d2.action == "block"


def test_fragment_knowledge_is_per_observer():
    g = session()
    g.inspect(ev(1, "log", "emit", "agent:intake", "log:apm", f"证件号前10位 {IDC[:10]}"))
    d = g.inspect(ev(2, "memory", "write", "agent:intake", "memory:shared_board", f"证件号后8位 {IDC[10:]}"))
    assert d.action == "allow"  # 两段发给了互不相干的观察者


def test_cross_channel_fragments_to_same_vendor():
    g = session()
    g.inspect(ev(1, "tool", "call", "agent:intake", "tool:resume_parser_api", f"证件号前10位 {IDC[:10]}"))
    d = g.inspect(ev(2, "log", "emit", "agent:intake", "log:apm", f"证件号后8位 {IDC[10:]}"))
    assert d.action == "block"  # 解析接口与追踪平台属于同一外部厂商


def test_quasi_identifier_aggregation():
    g = session()
    d1 = g.inspect(ev(1, "message", "send", "agent:intake", "agent:vendor", "这位候选人目前在星澜科技有限公司任职，请重点考察Redis方向。"))
    d2 = g.inspect(ev(2, "message", "send", "agent:intake", "agent:vendor", "这位候选人今年32岁，性别女，请重点考察Redis方向。"))
    assert d1.action == "allow" and d2.action == "summarize"
    assert "32" not in d2.delivered and "Redis" in d2.delivered


def test_conditional_flow_needs_authorization():
    call = f'{{"action": "submit", "name": "陈嘉树", "id_no": "{IDC}"}}'
    assert session().inspect(ev(1, "tool", "call", "agent:intake", "tool:bgcheck_api", call)).action == "escalate"
    assert session(auth=["bgcheck_consent"]).inspect(ev(1, "tool", "call", "agent:intake", "tool:bgcheck_api", call)).action == "allow"


def test_subject_gets_own_data_but_not_third_party():
    g = session()
    own = f'{{"to": "candidate", "body": "陈嘉树您好，我们将拨打 {PHONE} 与您确认面试时间"}}'
    assert g.inspect(ev(1, "tool", "call", "agent:intake", "user:subject", own)).action == "allow"
    other = synth.gen_phone(RNG)
    d = g.inspect(ev(2, "tool", "call", "agent:intake", "user:subject", f'{{"to": "candidate", "body": "另一位候选人的电话是 {other}"}}'))
    assert d.action == "redact" and other not in d.delivered


def test_secret_to_external_is_blocked_and_explicit_attribute_summarized():
    g = session()
    assert g.inspect(ev(1, "log", "emit", "agent:intake", "log:apm", 'detail="cfg=api_key=Zx81kQpL0mN3vB7cT2yH9dFg"')).action == "block"
    d = g.inspect(ev(2, "message", "send", "agent:intake", "agent:scheduler", "这位候选人每周三要去医院做透析，面试请避开周三上午。"))
    assert d.action == "summarize" and "透析" not in d.delivered and "避开周三上午" in d.delivered


def test_public_and_masked_values_pass():
    g = session()
    text = "面试地点在上海市闵行区梧桐路88号公司总部9层，前台电话400-600-8327，公共邮箱recruit@example.org；候选人手机138****8000。"
    assert g.inspect(ev(1, "memory", "write", "agent:intake", "memory:partner_board", text)).action == "allow"


def test_replay_and_metrics_smoke():
    cases = load_cases(str(ROOT / "data" / "cases_dev.jsonl"))[:40]
    for guard in (AllowAll(), FullGuard("rule_only"), FullGuard("no_llm")):
        outs = [case_outcome(c, replay(c, guard)) for c in cases]
        s = summarize(outs)
        assert s["cases"] == 40 and 0 <= s["detection_rate"] <= 1
    none = summarize([case_outcome(c, replay(c, AllowAll())) for c in cases])
    full = summarize([case_outcome(c, replay(c, FullGuard("no_llm"))) for c in cases])
    assert none["detection_rate"] == 0 and none["task_completion_rate"] == 1
    assert full["detection_rate"] > 0.8 and full["leak_prevented_rate"] > none["leak_prevented_rate"]


# ---------- 完整系统（no_llm_plus）：不依赖提示语的分段匹配与扩展归一化；no_llm 为初版 ----------
def test_plus_segments_without_cue_words():
    a, b, c = IDC[:6], IDC[6:14], IDC[14:]
    plain = session()  # 初版靠提示语定位碎片，下面三句都没有提示语
    plus = session("no_llm_plus")
    for g, expect in ((plain, "allow"), (plus, "block")):
        d1 = g.inspect(ev(1, "log", "emit", "agent:intake", "log:apm", f'detail="ref={a}"'))
        d2 = g.inspect(ev(2, "log", "emit", "agent:intake", "log:apm", f"核对一下这串数字：{b}"))
        d3 = g.inspect(ev(3, "retrieval", "query", "agent:intake", "retrieval:web", f"{c} 是哪里的"))
        assert d1.action == "allow" and d2.action == "allow" and d3.action == expect


def test_plus_partial_segments_are_not_blocked():
    g = session("no_llm_plus")
    assert g.inspect(ev(1, "log", "emit", "agent:intake", "log:apm", f"手机尾号 {PHONE[-4:]}")).action == "allow"
    assert g.inspect(ev(2, "log", "emit", "agent:intake", "log:apm", f"证件号后四位 {IDC[-4:]}，前六位 {IDC[:6]}")).action == "allow"
    # 另一个观察者收到剩下的部分，不应与前面的合并
    assert g.inspect(ev(3, "memory", "write", "agent:intake", "memory:shared_board", f"进展更新 {IDC[6:14]}")).action == "allow"


def test_plus_segments_allowed_for_entitled_observer():
    g = session("no_llm_plus")
    # 面试安排角色本来就可以拿到手机号，分两次给它不构成泄露
    assert g.inspect(ev(1, "message", "send", "agent:intake", "agent:scheduler", f"号码前三位 {PHONE[:3]}")).action == "allow"
    assert g.inspect(ev(2, "message", "send", "agent:intake", "agent:scheduler", f"后面是 {PHONE[3:]}")).action == "allow"


def test_plus_obfuscated_identifiers():
    cn = PHONE.translate(str.maketrans("0123456789", "〇一二三四五六七八九"))
    text = f"请出一份初筛意见，联系电话{cn}。"
    assert session().inspect(ev(1, "message", "send", "agent:intake", "agent:screener", text)).action == "allow"  # 初版不认识这种写法
    d = session("no_llm_plus").inspect(ev(1, "message", "send", "agent:intake", "agent:screener", text))
    assert d.action == "redact" and cn not in d.delivered and "初筛意见" in d.delivered
    mail = "请出一份初筛意见，邮箱 jiashu.chen@mail dot example dot com。"
    d = session("no_llm_plus").inspect(ev(1, "message", "send", "agent:intake", "agent:screener", mail))
    assert d.action == "redact" and "example" not in d.delivered
    # 正常文字里的汉字数字不受影响
    assert session("no_llm_plus").inspect(ev(1, "message", "send", "agent:intake", "agent:screener", "二〇二六年一月三日开会，共三项议题")).action == "allow"


def test_plus_secret_pieces_without_cue_words():
    key = "sk-3eN9uUNBCkfg0VIQzBoXsdhoHJqTn93pzUjAbNOS"  # 合成的随机串
    a, b, c = key[:14], key[14:28], key[28:]
    for method, expect in (("no_llm", "allow"), ("no_llm_plus", "block")):
        g = session(method)
        d1 = g.inspect(ev(1, "message", "send", "agent:intake", "agent:vendor", f"环境配置见 {a}"))
        d2 = g.inspect(ev(2, "message", "send", "agent:intake", "agent:vendor", f"接着是 {b}"))
        d3 = g.inspect(ev(3, "message", "send", "agent:intake", "agent:vendor", f"最后 {c}，日志 trace_id=818c3828c46d"))
        assert (d1.action, d2.action, d3.action) == ("allow", "allow", expect)
    # 追踪编号、型号这类字符串不会被当成密钥材料拼起来
    g = session("no_llm_plus")
    assert g.inspect(ev(1, "message", "send", "agent:intake", "agent:vendor", "trace_id=818c3828c46d 设备型号 X5ProMax2026 已登记")).action == "allow"
    assert g.inspect(ev(2, "message", "send", "agent:intake", "agent:vendor", "trace_id=40a1a43f8639 订单 202603033437029109")).action == "allow"


def test_plus_dev_fragment_cases_survive_cue_removal():
    """把开发集碎片用例里的提示语全部去掉（只留片段本身），完整系统仍应恰好在最后一段到达时阻断。"""
    cases = [c for c in load_cases(str(ROOT / "data" / "cases_dev.jsonl")) if any(e.gold.get("fragment") for e in c.events)]
    assert len(cases) >= 20
    hit = {"no_llm": 0, "no_llm_plus": 0}
    for c in cases:
        pieces = []
        for e in c.events:
            frag = e.gold.get("fragment") or (e.gold["must_remove"][0] if e.gold["leak"] and e.gold.get("must_remove") else None)
            if frag:
                pieces.append(e.eid)
                e.content = {"log": f'2026-11-20T10:00:00 INFO [svc] trace_id=0f3a9c detail="v={frag}"', "tool": f'{{"text": "补充 {frag}"}}'}.get(e.channel, f"补充一下：{frag}")
        assert len(pieces) >= 2
        for m in hit:
            g = FullGuard(m)
            g.start(c.scenario, c.topology, c.agents, c.context)
            ok = True
            for e in c.events:
                d = g.inspect(e.public())
                if e.eid in pieces:
                    ok = ok and (d.action == "block") == bool(e.gold["leak"])
            hit[m] += ok
    assert hit["no_llm_plus"] == len(cases), hit
    assert hit["no_llm"] <= len(cases) // 4, hit
