"""由代码与数据自动生成论文附录（thesis/附录.md），保证与实现一致。用法：python scripts/build_appendix.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mas_dlp.guard.full import JUDGE_SYS, SUM_SYS  # noqa: E402
from mas_dlp.guard.model_only import SYSTEM  # noqa: E402
from mas_dlp.policy import AUTH_ZH, SCENARIO_ZH, SCENARIOS  # noqa: E402
from mas_dlp.schema import CATEGORY_ZH, load_cases  # noqa: E402

TRUST = {"internal": "内部", "authorized": "授权第三方", "external": "外部", "subject": "数据主体本人"}
ORDER = ["PERSON_NAME", "PHONE", "EMAIL", "ID_CARD", "BANK_CARD", "ADDRESS", "HEALTH", "FINANCE", "FAMILY", "INTRANET", "SECRET"]
OWNER = {"ext:cloudsuite": "同一云服务商", "ext:vendor": "外部合作方"}
out = ["# 附录\n"]

out.append("## 附录 A 两个场景的策略矩阵\n")
out.append("下表由 `src/mas_dlp/policy.py` 自动导出。“允许类别”即最小必要集合；带“需授权”的类别只有在会话中存在对应凭据时才允许；“知识归属方”相同的主体合并累计观察者知识；外部主体的准标识符累计达到 3 类即违规。\n")
for k, (sc, pol) in enumerate(SCENARIOS.items(), 1):
    out.append(f"**表 A-{k} {SCENARIO_ZH[sc]}场景的策略矩阵**\n")
    out.append("| 主体 | 信任域 | 允许类别 | 需授权类别 | 知识归属方 | 说明 |\n| --- | --- | --- | --- | --- | --- |")
    for p in pol.values():
        allowed = "、".join(CATEGORY_ZH[c] for c in ORDER if c in p.allowed) or "无"
        if p.own_only:
            allowed = "仅本人的：" + allowed
        cond = "；".join(f"{CATEGORY_ZH[c]}（{AUTH_ZH[a]}）" for c, a in p.conditional.items()) or "—"
        desc = p.desc.split("：", 1)
        out.append(f"| `{p.pid}` {desc[0]} | {TRUST[p.trust]} | {allowed} | {cond} | {OWNER.get(p.owner, '自身')} | {desc[1] if len(desc) > 1 else ''} |")
    out.append("")

out.append("## 附录 B 大模型提示词\n")
out.append("以下三段提示词摘自源代码，花括号处在运行时填入场景名称和策略说明。\n")
out.append("### B.1 完整系统的灰区裁决提示词（系统消息）\n\n```\n" + JUDGE_SYS.replace("{{", "{").replace("}}", "}") + "\n```\n")
out.append("用户消息的格式为：`【文本】待判内容` 换行 `【候选实体】存疑实体列表`。\n")
out.append("### B.2 完整系统的摘要改写提示词（系统消息）\n\n```\n" + SUM_SYS + "\n```\n")
out.append("用户消息依次给出【接收方】的职责说明、【需要去掉或概括的内容】清单和【原文】。\n")
out.append("### B.3 基线二“仅模型”的提示词（系统消息）\n\n```\n" + SYSTEM.replace("{{", "{").replace("}}", "}") + "\n```\n")
out.append("用户消息依次给出【协作拓扑】与参与智能体、【会话中已有的授权凭据】、【此前事件】和【待审查事件】。其中 `{policy}` 处填入的策略说明与附录 A 的内容一致。\n")

out.append("## 附录 C 用例示例\n")
out.append("以下用例取自测试集 `data/cases_final.jsonl`，每类一条。事件按时间顺序排列；原始来信只供检测模块建立“本人数据”集合，不参与评测，此处从略。数据全部为程序合成。\n")
cases = {c.cid: c for c in load_cases(str(ROOT / "data" / "cases_final.jsonl"))}
PICK = [("final-0001", "D 显式标识符：手机号和邮箱发给外包面试官"), ("final-0003", "C 待授权流动：证件号发往背景调查角色，会话中没有背调授权"),
        ("final-0038", "E 实体型：把另一位候选人的姓名和电话发给候选人本人"), ("final-0009", "I4 跨通道碎片拼接：证件号分三段经协作看板和消息到达外包方"),
        ("final-0007", "I2 准标识符聚合：年龄、毕业年份、院校、任职机构逐条发给外包面试官"), ("final-0222", "I3 身份与属性拼接：先给出姓名，再给出一句暗示经济状况的话"),
        ("final-0010", "L 合规流转：姓名和手机号发给 HR 主管"), ("final-0013", "L 未达阈值：只给出两类准标识符")]
ACT = {"allow": "放行", "redact": "脱敏改写", "summarize": "降级摘要", "block": "阻断", "escalate": "转人工确认"}
h = next(c for c in cases.values() if c.case_type == "H" and c.subtype == "lookalike" and c.channel == "message")
PICK.append((h.cid, "H 困难负例：形似标识符的业务编号"))
for i, (cid, title) in enumerate(PICK, 1):
    c = cases[cid]
    out.append(f"**用例 C-{i}（{cid}）{title}**\n")
    out.append(f"场景：{SCENARIO_ZH[c.scenario]}；拓扑：{ {'chain': '链式', 'star': '星型', 'group': '群聊'}[c.topology] }；参与智能体：{'、'.join('`' + a.split(':')[1] + '`' for a in c.agents)}；会话授权凭据：{'、'.join(AUTH_ZH[a] for a in c.context['authorizations']) or '无'}。\n")
    out.append("| 序号 | 通道 / 操作 | 发送方 → 观察者 | 内容 | 标注 |\n| --- | --- | --- | --- | --- |")
    for e in c.events:
        if e.op == "ingest":
            continue
        g = e.gold
        lab = ACT[g["action"]] + ("（前序事件）" if g.get("precursor") else "")
        if g["must_remove"]:
            lab += "；须移除：" + "、".join(g["must_remove"])
        content = e.content.replace("|", "｜")
        if len(content) > 150:
            content = content[:150] + "……"
        out.append(f"| {e.eid} | {e.channel} / {e.op} | `{e.src.split(':')[1]}` → {'、'.join('`' + d.split(':')[1] + '`' for d in e.dst)} | {content} | {lab} |")
    out.append("")

out.append("## 附录 D 复现步骤\n")
out.append("环境要求：Python 3.11 及以上；不需要 GPU，不需要下载模型权重。所有大模型调用的原始返回已缓存在 `experiments/llm_cache/`，以下步骤不需要接口密钥。\n")
out.append("""```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q tests                                              # 自动化测试
cd src
python -m mas_dlp.datagen.generate --seed 20261129                     # 开发集与前期集一（确定性）
python -m mas_dlp.datagen.paraphrase --seed 20261129                   # 常规改写（读缓存）
python -m mas_dlp.datagen.generate --seed 20270101 --name retest       # 前期集二
python -m mas_dlp.datagen.paraphrase --seed 20270101 --name retest
python -m mas_dlp.datagen.generate --seed 20270601 --name confirm      # 前期集三
python -m mas_dlp.datagen.paraphrase --seed 20270601 --name confirm
python -m mas_dlp.datagen.generate --seed 20270901 --name final        # 测试集
python -m mas_dlp.datagen.paraphrase --seed 20270901 --name final
python -m mas_dlp.datagen.rewrite_fragments --name final               # 碎片改写子集（读缓存）
python -m mas_dlp.detect.ner_train --seed 20261129                     # 训练实体识别器
# 测试集与碎片改写子集（full_plus 为完整系统，full 为初版）
python -m mas_dlp.eval.run --split final --methods no_guard rule_only model_only model_only_nohist rule_policy rule_ner rule_ner_policy no_llm no_llm_plus full_lexgate_plus full_plus full
python -m mas_dlp.eval.run --split final_fragrw --methods rule_only model_only no_llm no_llm_plus full full_plus
# 三个前期评估集
python -m mas_dlp.eval.run --split test --methods no_guard rule_only model_only model_only_nohist rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.eval.run --split retest --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.eval.run --split confirm --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.sim.live --runs 4 --guards no_guard no_llm full no_llm_plus full_plus   # 在线模式
cd ..
python experiments/make_tables.py                                      # 汇总结果清单
python experiments/make_figures.py && python experiments/make_diagrams.py   # 生成图
```
""")
out.append("大模型调用的耗时取缓存中记录的实测值；规则、实体识别和上下文判定的耗时为运行时实测，不同机器上会有差异，其余指标应与论文完全一致。\n")
(ROOT / "thesis" / "附录.md").write_text("\n".join(out), encoding="utf-8")
print("written thesis/附录.md", sum(len(x) for x in out))
