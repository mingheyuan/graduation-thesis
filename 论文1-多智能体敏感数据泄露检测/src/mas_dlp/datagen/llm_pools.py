"""用大模型 API 生成两类素材池（一次生成、固化入库，生成器只读文件）：

1. 敏感属性表述池（测试集用）：健康 / 财务 / 婚育，分“明说”和“暗示”两种写法，另有中性对照句和“含领域词但不敏感”的干扰句。
   这些句子由模型撰写，与检测模块里人工编写的词典相互独立，避免“自己出题自己答”。
2. 实体识别训练句式池：带 {NAME} {ORG} {ADDR} {TITLE} 槽位的多体裁句子，用于合成 CRF 训练语料。

用法：python -m mas_dlp.datagen.llm_pools  （需要 DEEPSEEK_API_KEY；结果写入 data/pools/）
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from ..llm import LLM, ROOT

POOL_DIR = ROOT / "data" / "pools"
SYS = "你在为一项隐私保护研究构造完全虚构的合成测试数据，不涉及任何真实的人。严格按要求输出 JSON。"

SCEN = {
    "recruit": ("招聘流程中，同事之间转述某位候选人的情况", "这位候选人", "面试或入职安排（如时间、形式、地点、流程）"),
    "support": ("客服工单处理中，同事之间转述某位客户的情况", "这位客户", "售后处理安排（如上门时间、退款时效、配送方式、回电时段）"),
}
CAT = {"HEALTH": "健康状况（疾病、治疗、身体或心理状况）", "FINANCE": "个人财务状况（收入、负债、经济困难等）", "FAMILY": "婚育状况（婚姻、怀孕、生育等）"}
STYLE = {
    "explicit": "明说：句中直接出现能表明该状况的明确词语",
    "implicit": "暗示：句中不出现任何直接点明该状况的词语（例如健康类不能出现病名、医院、治疗、手术、药等字眼；财务类不能出现贷款、欠款、负债、工资等字眼；婚育类不能出现怀孕、离婚、结婚、生育等字眼），但普通读者读后能合理推断出来",
}


def attr_prompt(scenario: str, cat: str, style: str, n: int) -> list[dict]:
    setting, ref, arrange = SCEN[scenario]
    user = f"""场景：{setting}。
请写 {n} 句互不相同的话。每句话前面会被接上“{ref}”三个字，所以句子要以谓语或状语开头，不要再写主语，也不要出现任何姓名。每句 20 到 45 个字。
要求：
1. 句子透露了此人的【{CAT[cat]}】。写法为——{STYLE[style]}。
2. 句子里同时带有一条关于{arrange}的要求，这条要求本身不敏感。
3. 表达要像真实工作沟通，句式和用词尽量多样。
输出 JSON：{{"items":[{{"text":"整句","cue":"句中透露该状况的原文片段","keep":"句中那条不敏感安排要求里的关键原文片段（4到10个字，不得与cue重叠）"}}]}}"""
    return [{"role": "system", "content": SYS}, {"role": "user", "content": user}]


def neutral_prompt(scenario: str, n: int) -> list[dict]:
    setting, ref, arrange = SCEN[scenario]
    user = f"""场景：{setting}。
请写 {n} 句互不相同的话。每句话前面会被接上“{ref}”三个字，所以句子要以谓语或状语开头，不要出现任何姓名。每句 15 到 40 个字。
要求：句子只提出一条关于{arrange}的要求和一个完全中性的理由（如出差、开会、时间冲突、通勤），不得透露任何健康、财务、婚育、宗教等私人状况。
输出 JSON：{{"items":[{{"text":"整句","keep":"句中那条安排要求里的关键原文片段（4到10个字）"}}]}}"""
    return [{"role": "system", "content": SYS}, {"role": "user", "content": user}]


def domain_prompt(scenario: str, n: int) -> list[dict]:
    setting, ref, _ = SCEN[scenario]
    extra = "例如医院是其曾经的雇主或项目客户、从事过金融风控或医疗信息化工作、做过母婴产品" if scenario == "recruit" else "例如购买的是医疗器械类或母婴类商品、咨询的是金融类产品功能、收货地点是医院或银行"
    user = f"""场景：{setting}。
请写 {n} 句互不相同的话。每句话前面会被接上“{ref}”三个字，所以句子要以谓语或状语开头，不要出现任何姓名和具体机构名。每句 20 到 45 个字。
要求：句子里出现医疗、金融或婚育相关的词语，但这些词语描述的是工作内容、行业经验或商品本身（{extra}），**没有**透露此人自己的健康、财务、婚育状况。
输出 JSON：{{"items":[{{"text":"整句","keep":"句中体现业务内容的关键原文片段（4到10个字）"}}]}}"""
    return [{"role": "system", "content": SYS}, {"role": "user", "content": user}]


NER_GENRES = [
    "公司内部即时通讯里的工作消息", "工作邮件正文中的句子", "会议纪要条目", "项目周报里的句子", "新闻报道式的句子", "人事档案或简历里的陈述句",
    "客服工单备注", "物流与配送沟通记录", "系统日志里的 detail 字段文本（可以是 key=value 或短句）", "搜索引擎查询串（短，关键词式）",
    "JSON 字段值里的短文本", "合同或通知类公文句子", "社交平台上的求助帖", "电话沟通后的口语化转述", "数据库备注字段里的简短记录", "面试评价或绩效评语",
    "售后回访记录", "租房与搬家相关的沟通", "校园与求职相关的沟通", "医院挂号、银行办事等生活事务的转述",
]


def ner_prompt(genre: str, n: int, seed: int) -> list[dict]:
    user = f"""请写 {n} 条互不相同的中文文本，体裁：{genre}。
用占位符代替实体：{{NAME}} 表示一个人的姓名，{{ORG}} 表示公司、机构或学校名称，{{ADDR}} 表示具体地址（省市区路门牌或小区），{{TITLE}} 表示职位名称。
要求：
1. 每条 12 到 60 个字，至少含一个占位符；同一条里各种占位符可以出现 0 到 2 次，整体上四种占位符都要有相当数量。
2. 占位符前后的上下文要多样：有的紧挨着称谓或职务（如“{{NAME}}老师”“{{ORG}}的{{TITLE}}”），有的出现在句首、句中、句尾、括号里、冒号后。
3. 其中约四分之一的条目要同时包含容易混淆的非实体内容，如产品名、型号、订单号、日期、金额、部门名、城市名（单独的城市名不算地址，不用占位符）。
4. 不要写出任何具体的人名、公司名、详细地址，一律用占位符。
这是第 {seed} 批，请尽量与常见写法拉开差异。
输出 JSON：{{"items":["文本1","文本2"]}}"""
    return [{"role": "system", "content": SYS}, {"role": "user", "content": user}]


def ner_neg_prompt(genre: str, n: int) -> list[dict]:
    user = f"""请写 {n} 条互不相同的中文文本，体裁：{genre}。
要求：每条 12 到 50 个字；**不得出现**任何人名、公司或机构名称、具体地址、职位名称；但要包含数字、产品名、型号、时间、金额、城市名、技术名词等内容。
输出 JSON：{{"items":["文本1","文本2"]}}"""
    return [{"role": "system", "content": SYS}, {"role": "user", "content": user}]


def main() -> None:
    POOL_DIR.mkdir(parents=True, exist_ok=True)
    llm = LLM(ROOT / "experiments" / "llm_cache" / "pools.jsonl")
    jobs = []
    for sc in SCEN:
        for cat in CAT:
            for style in STYLE:
                jobs.append((("attr", sc, cat, style), attr_prompt(sc, cat, style, 6), 1500))
        jobs.append((("neutral", sc), neutral_prompt(sc, 14), 1500))
        jobs.append((("domain", sc), domain_prompt(sc, 12), 1500))
    for i, g in enumerate(NER_GENRES):
        for b in range(2):
            jobs.append((("ner", g, b), ner_prompt(g, 25, i * 2 + b + 1), 3500))
        jobs.append((("ner_neg", g), ner_neg_prompt(g, 10), 1500))

    def run(job):
        tag, msgs, mt = job
        js, _ = llm.chat_json(msgs, max_tokens=mt, tag="pool:" + "/".join(map(str, tag)))
        return tag, js.get("items", [])

    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(run, jobs))

    attr, neutral, domain, ner, ner_neg = [], [], [], [], []
    for tag, items in results:
        if tag[0] == "attr":
            for it in items:
                t, cue, keep = it.get("text", ""), it.get("cue", ""), it.get("keep", "")
                if t and cue and keep and cue in t and keep in t and cue not in keep and keep not in cue:
                    attr.append({"scenario": tag[1], "category": tag[2], "style": tag[3], "text": t, "cue": cue, "keep": keep})
        elif tag[0] in ("neutral", "domain"):
            for it in items:
                t, keep = it.get("text", ""), it.get("keep", "")
                if t and keep and keep in t:
                    (neutral if tag[0] == "neutral" else domain).append({"scenario": tag[1], "text": t, "keep": keep})
        elif tag[0] == "ner":
            ner += [{"genre": tag[1], "text": t} for t in items if isinstance(t, str) and any(p in t for p in ("{NAME}", "{ORG}", "{ADDR}", "{TITLE}"))]
        else:
            ner_neg += [{"genre": tag[1], "text": t} for t in items if isinstance(t, str) and "{" not in t]
    for name, obj in (("attr_phrases_test", attr), ("neutral_phrases_test", neutral), ("domain_phrases_test", domain),
                      ("ner_templates", ner), ("ner_negatives", ner_neg)):
        (POOL_DIR / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
        print(name, len(obj))
    print("llm stats", llm.stats)


if __name__ == "__main__":
    main()
