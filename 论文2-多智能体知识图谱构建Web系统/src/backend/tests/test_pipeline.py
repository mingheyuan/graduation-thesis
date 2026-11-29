"""四个智能体与协调器的单元测试（用脚本化的假模型代替真实大模型）。"""
from app.agents.audit import AuditAgent
from app.agents.extract import RelationAgent
from app.agents.fusion import FusionAgent, is_acronym, name_relation
from app.kg.models import Entity, Triple
from app.pipeline.blackboard import Blackboard, BuildOptions
from app.pipeline.chunker import Chunk
from app.pipeline.orchestrator import Coordinator


def make_bb(schema, texts, entities, triples, **opts) -> Blackboard:
    bb = Blackboard(text="\n".join(texts), schema=schema, options=BuildOptions(**opts),
                    chunks=[Chunk(i, t) for i, t in enumerate(texts)])
    for i, ents in enumerate(entities):
        bb.chunk_entities[i] = [Entity(name=n, type=t) for n, t in ents]
    for i, trs in enumerate(triples):
        bb.chunk_triples[i] = [Triple(head=h, relation=r, tail=t) for h, r, t in trs]
    return bb


# ---------------------------------------------------------------------------
# 融合
# ---------------------------------------------------------------------------
def test_name_relation_rules():
    assert name_relation("北京大学", "北大") == "abbrev"
    assert name_relation("交大", "国立交通大学") == "abbrev"
    assert name_relation("Barack Obama", "Obama") == "contain"
    assert name_relation("WHO", "World Health Organization") == "acronym"
    assert is_acronym("U.S.", "United States")
    assert name_relation("Apple", "Microsoft") is None
    assert name_relation("北京大学", "北京大学") is None  # 完全相同不算候选


def test_fusion_merges_by_llm_decision_and_dedups_triples(schema, make_llm):
    def decide(messages):
        user = messages[-1]["content"]
        # 北京大学/北大 合并，北京大学/北京大学出版社 不合并
        out = []
        for block in user.split("候选对 ")[1:]:
            pid = int(block.split(":")[0])
            names = [line.split(": ", 1)[1].split("（")[0] for line in block.splitlines()[1:3]]
            out.append({"id": pid, "same": "北京大学出版社" not in names, "reason": "测试"})
        return {"decisions": out}

    llm, script = make_llm({"知识融合智能体": decide})
    bb = make_bb(
        schema,
        ["李彦宏毕业于北京大学。", "李彦宏是北大校友，北京大学出版社出版了他的传记。"],
        [[("李彦宏", "人物"), ("北京大学", "机构")], [("李彦宏", "人物"), ("北大", "机构"), ("北京大学出版社", "机构")]],
        [[("李彦宏", "毕业院校", "北京大学")], [("李彦宏", "毕业院校", "北大")]],
    )
    FusionAgent(llm).run(bb)
    names = {n.name: n for n in bb.nodes}
    assert set(names) == {"李彦宏", "北京大学", "北京大学出版社"}
    assert names["北京大学"].aliases == ["北大"]
    assert names["李彦宏"].chunk_ids == [0, 1]
    assert len(bb.triples) == 1  # 两条提及级三元组归并为一条
    assert bb.stats["fusion_llm_pairs"] == 3 and bb.stats["fusion_llm_merges"] == 1


def test_fusion_disabled_keeps_aliases_apart(schema, make_llm):
    llm, script = make_llm({})
    bb = make_bb(schema, ["北京大学，简称北大。"], [[("北京大学", "机构"), ("北大", "机构"), ("《北大》", "机构")]], [[]], fusion=False)
    FusionAgent(llm).run(bb)
    assert sorted(n.name for n in bb.nodes) == ["北京大学", "北大"]  # 仅按规范化名称精确归并
    assert script.calls == []


def test_fusion_skips_literal_types_and_incompatible_types(schema, make_llm):
    llm, script = make_llm({})
    bb = make_bb(schema, ["1963年与1963年3月13日；华盛顿与华盛顿州。"],
                 [[("1963年", "日期"), ("1963年3月13日", "日期"), ("华盛顿", "人物"), ("华盛顿州", "地点")]], [[]])
    FusionAgent(llm).run(bb)
    assert len(bb.nodes) == 4 and script.calls == []


def test_fusion_rule_merge_all_baseline(schema, make_llm):
    llm, script = make_llm({})
    bb = make_bb(schema, ["北京大学与北京大学出版社。"], [[("北京大学", "机构"), ("北京大学出版社", "机构")]], [[]],
                 fusion_rule_merge_all=True)
    FusionAgent(llm).run(bb)
    assert len(bb.nodes) == 1 and script.calls == []  # 纯规则会把二者误合并


def test_fusion_aligns_with_existing_graph_entity(schema, make_llm):
    class Graph:
        def find_candidates(self, name, etype, limit=5):
            if "北" in name:
                return [{"id": "g1", "name": "北京大学", "type": "机构", "aliases": ["Peking University"]}]
            return []

    llm, _ = make_llm({"知识融合智能体": lambda m: {"decisions": [{"id": 1, "same": True, "reason": "简称"}]}})
    bb = make_bb(schema, ["李彦宏毕业于北大。"], [[("李彦宏", "人物"), ("北大", "机构")]], [[("李彦宏", "毕业院校", "北大")]])
    FusionAgent(llm, Graph()).run(bb)
    node = next(n for n in bb.nodes if n.matched_graph_id)
    assert node.matched_graph_id == "g1" and node.name == "北京大学" and node.aliases == ["北大"]
    assert len(bb.nodes) == 2


def test_fusion_never_bridges_two_graph_entities(schema, make_llm):
    """库中两个不同的实体即使都与新实体名完全匹配，也不能被间接合并成一个簇。"""
    class Graph:
        def find_candidates(self, name, etype, limit=5):
            return [{"id": "g1", "name": "苹果", "type": "机构", "aliases": []},
                    {"id": "g2", "name": "苹果公司", "type": "机构", "aliases": ["苹果"]}]

    llm, script = make_llm({})
    bb = make_bb(schema, ["苹果发布了新手机。"], [[("苹果", "机构")]], [[]])
    FusionAgent(llm, Graph()).run(bb)
    assert len(bb.nodes) == 1 and bb.nodes[0].matched_graph_id == "g1"  # 只对齐到第一个，不把 g1、g2 连成一簇
    assert bb.stats["fusion_rule_merges"] == 1


# ---------------------------------------------------------------------------
# 审核
# ---------------------------------------------------------------------------
def audit_bb(schema, make_llm, review, text="马云在杭州创办了阿里巴巴。", **opts):
    llm, script = make_llm({"知识审核智能体": review, "supplement": opts.pop("supplement", {"triples": []})})
    bb = make_bb(
        schema, [text],
        [[("马云", "人物"), ("阿里巴巴", "机构"), ("杭州", "地点"), ("创业者", "人物")]],
        [[("阿里巴巴", "创始人", "马云"), ("马云", "出生地", "杭州"), ("马云", "毕业院校", "阿里巴巴"), ("马云", "配偶", "张瑛")]],
        **opts,
    )
    FusionAgent(None).run(bb)
    AuditAgent(llm, RelationAgent(llm)).run(bb)
    return bb, script


def test_audit_rules_and_verdicts(schema, make_llm):
    review = {
        "reviews": [
            {"id": 1, "verdict": "accept", "confidence": 0.95, "reason": "原文明确"},
            {"id": 2, "verdict": "reject", "confidence": 0.9, "reason": "原文只说在杭州创办公司"},
            {"id": 3, "verdict": "revise", "confidence": 0.8, "reason": "方向和关系有误",
             "revised": {"head": "阿里巴巴", "relation": "创始人", "tail": "马云"}},
        ],
        "missing": [],
        "entity_fixes": [{"name": "创业者", "action": "drop"}, {"name": "马云", "action": "drop"}],
    }
    bb, script = audit_bb(schema, make_llm, review)
    by = {(t.head_mention, t.relation, t.tail_mention): t for t in bb.triples}
    assert by[("阿里巴巴", "创始人", "马云")].status == "accepted"
    assert by[("马云", "出生地", "杭州")].status == "rejected"
    # 修正后与已有三元组重复 → 原条目拒绝
    assert by[("马云", "毕业院校", "阿里巴巴")].status == "rejected"
    # 尾实体不在原文 → 规则直接拒绝，且不会送给大模型
    assert by[("马云", "配偶", "张瑛")].status == "rejected" and "规则拒绝" in by[("马云", "配偶", "张瑛")].reason
    audit_user = next(m for role, m in script.calls if role == "知识审核智能体")[-1]["content"]
    assert "张瑛" not in audit_user
    # 实体审核：未被引用的"创业者"被剔除；被通过的三元组引用的"马云"保留
    names = {e.name for e in bb.chunk_entities[0]}
    assert "创业者" not in names and "马云" in names
    assert "创业者" not in {n.name for n in bb.nodes} and "张瑛" not in {n.name for n in bb.nodes}


def test_audit_revision_replaces_triple_and_low_confidence_goes_pending(schema, make_llm):
    review = {
        "reviews": [
            {"id": 1, "verdict": "accept", "confidence": 0.4, "reason": "不太确定"},
            {"id": 2, "verdict": "revise", "confidence": 0.9, "reason": "应为创办地而非出生地",
             "revised": {"head": "马云", "relation": "毕业院校", "tail": "杭州"}},
            {"id": 3, "verdict": "revise", "confidence": 0.9, "reason": "修正非法", "revised": {"head": "马云", "relation": "不存在", "tail": "杭州"}},
        ]
    }
    bb, _ = audit_bb(schema, make_llm, review)
    status = {(t.head_mention, t.relation, t.tail_mention): (t.status, t.source) for t in bb.triples}
    assert status[("阿里巴巴", "创始人", "马云")] == ("pending", "extract")
    assert status[("马云", "毕业院校", "杭州")] == ("accepted", "revise")
    assert status[("马云", "毕业院校", "阿里巴巴")][0] == "rejected"


def test_audit_soft_type_flag_is_passed_as_hint(schema, make_llm):
    llm, script = make_llm({"知识审核智能体": {"reviews": []}})
    bb = make_bb(schema, ["马云在杭州创办了阿里巴巴。"], [[("马云", "人物"), ("阿里巴巴", "机构"), ("杭州", "地点")]],
                 [[("阿里巴巴", "毕业院校", "杭州")]])
    FusionAgent(None).run(bb)
    AuditAgent(llm).run(bb)
    audit_user = script.calls[0][1][-1]["content"]
    assert "[规则提示: 头实体类型为机构，应为人物; 尾实体类型为地点，应为机构]" in audit_user
    assert bb.triples[0].status == "pending"  # 审核智能体未给出结论的条目进入待复核


def test_audit_feedback_loop_adds_confirmed_triples(schema, make_llm):
    review = {
        "reviews": [{"id": k, "verdict": "accept", "confidence": 0.9, "reason": ""} for k in (1, 2, 3)],
        "missing": [
            {"head": "马云", "relation": "出生地", "tail": "杭州"},  # 候选中已有 → 不反馈
            {"head": "阿里巴巴", "relation": "创始人", "tail": "不在原文"},  # 不在原文 → 过滤
            {"head": "杭州", "relation": "创始人", "tail": "马云"},
        ],
    }
    supplement = {"triples": [{"head": "杭州", "relation": "创始人", "tail": "马云", "evidence": "x"}]}
    bb, script = audit_bb(schema, make_llm, review, supplement=supplement)
    fb = [t for t in bb.triples if t.source == "feedback"]
    assert len(fb) == 1 and fb[0].status == "accepted" and bb.stats["audit_feedback_suggested"] == 1
    assert [m.type for m in bb.messages if m.sender == "audit_agent"] == ["feedback", "decision"]
    # 关闭反馈回路时不会调用补充抽取
    bb2, script2 = audit_bb(schema, make_llm, review, supplement=supplement, feedback=False)
    assert not [t for t in bb2.triples if t.source == "feedback"]
    assert not [1 for role, _ in script2.calls if role == "supplement"]


def test_audit_functional_conflict_goes_pending(schema, make_llm):
    llm, _ = make_llm({"知识审核智能体": {"reviews": [{"id": 1, "verdict": "accept", "confidence": 0.9},
                                                     {"id": 2, "verdict": "accept", "confidence": 0.9}]}})
    bb = make_bb(schema, ["马云生于杭州，也有人说是嵊州。"], [[("马云", "人物"), ("杭州", "地点"), ("嵊州", "地点")]],
                 [[("马云", "出生地", "杭州"), ("马云", "出生地", "嵊州")]])
    FusionAgent(None).run(bb)
    AuditAgent(llm).run(bb)
    assert [t.status for t in bb.triples] == ["pending", "pending"] and "冲突" in bb.triples[0].reason


def test_audit_rule_only_mode(schema, make_llm):
    llm, script = make_llm({})
    bb = make_bb(schema, ["马云创办了阿里巴巴。"], [[("马云", "人物"), ("阿里巴巴", "机构")]],
                 [[("阿里巴巴", "创始人", "马云"), ("阿里巴巴", "毕业院校", "马云"), ("马云", "配偶", "马云")]], audit_llm=False)
    FusionAgent(None).run(bb)
    AuditAgent(llm).run(bb)
    assert [t.status for t in bb.triples] == ["accepted", "pending", "rejected"] and script.calls == []


# ---------------------------------------------------------------------------
# 协调器端到端
# ---------------------------------------------------------------------------
REPLIES = {
    "实体抽取智能体": {"entities": [{"name": "马云", "type": "人物"}, {"name": "阿里巴巴", "type": "机构"}]},
    "关系抽取智能体": {
        "triples": [{"head": "阿里巴巴", "relation": "创始人", "tail": "马云", "evidence": "马云创办了阿里巴巴"},
                    {"head": "马云", "relation": "出生地", "tail": "杭州", "evidence": "在杭州"}],
        "new_entities": [{"name": "杭州", "type": "地点"}],
    },
    "知识审核智能体": {"reviews": [{"id": 1, "verdict": "accept", "confidence": 0.9, "reason": "ok"},
                                 {"id": 2, "verdict": "reject", "confidence": 0.9, "reason": "未提出生地"}], "missing": []},
    "知识图谱构建助手": {"entities": [{"name": "马云", "type": "人物"}],
                       "triples": [{"head": "阿里巴巴", "relation": "创始人", "tail": "马云"}]},
}


def test_coordinator_full_pipeline(schema, make_llm):
    llm, script = make_llm(REPLIES)
    seen = []
    result = Coordinator(llm).build("马云在杭州创办了阿里巴巴。", schema, BuildOptions(), on_message=seen.append)
    assert [r for r, _ in script.calls] == ["实体抽取智能体", "关系抽取智能体", "知识审核智能体"]
    assert {(t.head_mention, t.relation, t.tail_mention) for t in result.accepted()} == {("阿里巴巴", "创始人", "马云")}
    assert {e.name for e in result.mention_entities()} == {"马云", "阿里巴巴", "杭州"}
    senders = [m.sender for m in result.messages]
    assert senders == ["coordinator", "entity_agent", "relation_agent", "relation_agent", "fusion_agent", "audit_agent", "coordinator"]
    assert result.messages[2].type == "feedback" and result.messages[2].receiver == "entity_agent"
    assert len(seen) == len(result.messages) and [m.seq for m in seen] == list(range(1, len(seen) + 1))
    assert result.stats["audit_accepted"] == 1 and result.stats["audit_rejected"] == 1


def test_coordinator_single_agent_baseline(schema, make_llm):
    llm, script = make_llm(REPLIES)
    result = Coordinator(llm).build("马云在杭州创办了阿里巴巴。", schema, BuildOptions(mode="single", fusion=False, audit=False))
    assert [r for r, _ in script.calls] == ["知识图谱构建助手"]
    assert [t.status for t in result.triples] == ["unreviewed"]
    assert {e.name for e in result.mention_entities()} == {"马云", "阿里巴巴"}  # 三元组中用到的实体被补入


def test_single_agent_self_check_uses_revised_output(schema, make_llm):
    def single(messages):
        if len(messages) == 2:  # 第一遍
            return {"entities": [{"name": "马云", "type": "人物"}, {"name": "阿里巴巴", "type": "机构"}],
                    "triples": [{"head": "马云", "relation": "出生地", "tail": "杭州"}]}
        assert "逐条检查" in messages[-1]["content"] and "出生地" in messages[-2]["content"]  # 自检时带上了第一遍的输出
        return {"entities": [{"name": "马云", "type": "人物"}, {"name": "阿里巴巴", "type": "机构"}],
                "triples": [{"head": "阿里巴巴", "relation": "创始人", "tail": "马云"}]}

    llm, script = make_llm({"知识图谱构建助手": single})
    opts = BuildOptions(mode="single", self_check=True, fusion=False, audit=False)
    result = Coordinator(llm).build("马云在杭州创办了阿里巴巴。", schema, opts)
    assert len(script.calls) == 2
    assert [(t.head_mention, t.relation, t.tail_mention) for t in result.triples] == [("阿里巴巴", "创始人", "马云")]


def test_coordinator_multi_chunk_runs_each_chunk(schema, make_llm):
    llm, script = make_llm(REPLIES)
    result = Coordinator(llm).build("", schema, BuildOptions(audit=False, workers=2),
                                    chunks=["马云在杭州创办了阿里巴巴。", "马云在杭州创办了阿里巴巴。再说一遍。"])
    assert sorted(r for r, _ in script.calls) == ["关系抽取智能体"] * 2 + ["实体抽取智能体"] * 2
    assert len(result.nodes) == 3 and len(result.triples) == 2  # 跨块去重


def test_shared_coordinator_is_safe_under_concurrency(schema, make_llm):
    """同一个协调器并发处理多篇文本时，结果必须与逐篇处理一致（智能体不能持有跨任务的状态）。"""
    from concurrent.futures import ThreadPoolExecutor
    import time

    def entities(messages):
        text = messages[-1]["content"]
        time.sleep(0.01)
        k = text.split("第")[1].split("号")[0]
        return {"entities": [{"name": f"公司{k}", "type": "机构"}, {"name": f"公司{k}集团", "type": "机构"},
                             {"name": f"张{k}", "type": "人物"}]}

    def relations(messages):
        k = messages[-1]["content"].split("第")[1].split("号")[0]
        return {"triples": [{"head": f"公司{k}", "relation": "创始人", "tail": f"张{k}"},
                            {"head": f"公司{k}集团", "relation": "创始人", "tail": f"张{k}"}]}

    def fusion(messages):
        time.sleep(0.01)
        user = messages[-1]["content"]
        k = user.split("公司")[1][0]
        assert f"第{k}号" in user  # 上下文必须来自本篇文本
        return {"decisions": [{"id": 1, "same": True, "reason": ""}]}

    def audit(messages):
        time.sleep(0.01)
        return {"reviews": [{"id": 1, "verdict": "accept", "confidence": 0.9}], "missing": []}

    def texts():
        return [f"第{k}号文本：张{k}创办了公司{k}，后来改名公司{k}集团。" for k in "0123456789"]

    def run(parallel: bool):
        llm, _ = make_llm({"实体抽取智能体": entities, "关系抽取智能体": relations, "知识融合智能体": fusion, "知识审核智能体": audit})
        co = Coordinator(llm)
        build = lambda t: co.build(t, schema, BuildOptions(workers=1), chunks=[t])  # noqa: E731
        if parallel:
            with ThreadPoolExecutor(8) as pool:
                results = list(pool.map(build, texts()))
        else:
            results = [build(t) for t in texts()]
        return [(sorted((n.name, tuple(n.aliases)) for n in r.nodes),
                 sorted((t.head_mention, t.relation, t.tail_mention, t.status) for t in r.triples)) for r in results]

    assert run(parallel=True) == run(parallel=False)
    nodes, triples = run(parallel=True)[3]
    assert ("公司3集团", ("公司3",)) in nodes and len(triples) == 1 and triples[0][3] == "accepted"


def test_agents_keep_no_per_run_state(schema, make_llm):
    """回归测试：智能体实例上不得残留某次构建的数据（否则并发构建会互相串扰）。"""
    llm, _ = make_llm(REPLIES)
    co = Coordinator(llm)
    before = {name: set(vars(agent)) for name, agent in vars(co).items() if name.endswith("_agent")}
    co.build("马云在杭州创办了阿里巴巴。", schema, BuildOptions())
    after = {name: set(vars(agent)) for name, agent in vars(co).items() if name.endswith("_agent")}
    assert before == after
    assert set(vars(co.audit_agent)) == {"llm", "relation_agent", "facts", "_lock"}
    assert set(vars(co.fusion_agent)) == {"llm", "graph"}
