"""各智能体的提示词模板（中文 / 英文两套，由 Schema 的 language 字段决定）。

提示词结构：system 消息放角色说明、规则、Schema 和示例（对同一 Schema 是固定前缀，
可以命中服务端前缀缓存）；user 消息只放待处理的文本和上游智能体的结果。
"""
from __future__ import annotations

import json

from ..kg.models import Entity, Example, KGSchema, Triple


def _j(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Schema 渲染
# ---------------------------------------------------------------------------
def render_entity_types(schema: KGSchema) -> str:
    sep = "：" if schema.language == "zh" else ": "
    return "\n".join(f"- {t.name}{sep + t.description if t.description else ''}" for t in schema.entity_types)


def render_relation_types(schema: KGSchema) -> str:
    zh = schema.language == "zh"
    lines = []
    for r in schema.relation_types:
        dom = "/".join(r.domain) or ("任意" if zh else "any")
        rng = "/".join(r.range) or ("任意" if zh else "any")
        sig = f"（{dom} → {rng}）" if zh else f" ({dom} -> {rng})"
        desc = (("：" if zh else ": ") + r.description) if r.description else ""
        lines.append(f"- {r.name}{sig}{desc}")
    return "\n".join(lines)


def _guidelines(schema: KGSchema) -> str:
    if not schema.guidelines.strip():
        return ""
    head = "【本 Schema 的补充约定】" if schema.language == "zh" else "[Additional conventions for this schema]"
    return f"\n{head}\n{schema.guidelines.strip()}\n"


def _entities_out(ex: Example) -> dict:
    return {"entities": [{"name": e.name, "type": e.type} for e in ex.entities]}


def _triples_out(ex: Example) -> dict:
    return {"triples": [{"head": t.head, "relation": t.relation, "tail": t.tail} for t in ex.triples]}


def _examples_block(schema: KGSchema, kind: str) -> str:
    """kind: entity | relation | single"""
    if not schema.examples:
        return ""
    zh = schema.language == "zh"
    parts = ["\n【示例】" if zh else "\n[Examples]"]
    for i, ex in enumerate(schema.examples, 1):
        t_label, e_label, o_label = ("文本", "实体列表", "输出") if zh else ("Text", "Entities", "Output")
        block = [f"{'示例' if zh else 'Example'} {i}", f"{t_label}: {ex.text}"]
        if kind == "entity":
            block.append(f"{o_label}: {_j(_entities_out(ex))}")
        elif kind == "relation":
            block.append(f"{e_label}: {_j(_entities_out(ex)['entities'])}")
            block.append(f"{o_label}: {_j({**_triples_out(ex), 'new_entities': []})}")
        else:
            block.append(f"{o_label}: {_j({**_entities_out(ex), **_triples_out(ex)})}")
        parts.append("\n".join(block))
    return "\n\n".join(parts) + "\n"


# ---------------------------------------------------------------------------
# 实体抽取智能体
# ---------------------------------------------------------------------------
ENTITY_ZH = """你是知识图谱构建团队中的"实体抽取智能体"。你的任务是从文本中找出所有属于下列类型的实体，供后续的关系抽取智能体使用。

【实体类型表】
{entity_types}

【下游要抽取的关系】（供你判断哪些实体值得抽取）
{relation_types}

【规则】
1. 实体名必须是原文中连续出现的片段，原样摘录，不要改写、翻译、补全或加修饰语。
2. 每个实体必须标注类型，类型只能取自实体类型表。
3. 同一实体在文中有多种写法（全称、简称、别名）时，每种写法各输出一条。
4. 宁可多抽不要漏抽：凡是可能充当上述关系头实体或尾实体的片段都要抽取，包括日期、数量等值类型。
5. 只输出一个 JSON 对象：{{"entities": [{{"name": "实体名", "type": "实体类型"}}]}}；没有实体时输出 {{"entities": []}}。
{guidelines}{examples}"""

ENTITY_EN = """You are the "Entity Extraction Agent" in a knowledge-graph construction team. Find every entity in the text that belongs to one of the types below; a downstream Relation Extraction Agent will use your list.

[Entity types]
{entity_types}

[Relations to be extracted downstream] (to help you judge which entities matter)
{relation_types}

[Rules]
1. An entity name must be a contiguous span copied verbatim from the text. Do not rewrite, translate, complete or add modifiers.
2. Every entity must have a type taken from the entity type list.
3. If the same entity appears in several surface forms (full name, short name, alias), output each form as a separate item.
4. Prefer recall: extract every span that could serve as the head or tail of one of the relations above.
5. Output a single JSON object: {{"entities": [{{"name": "entity name", "type": "entity type"}}]}}; if there are none, output {{"entities": []}}.
{guidelines}{examples}"""


def entity_messages(schema: KGSchema, text: str) -> list[dict]:
    zh = schema.language == "zh"
    system = (ENTITY_ZH if zh else ENTITY_EN).format(
        entity_types=render_entity_types(schema),
        relation_types=render_relation_types(schema),
        guidelines=_guidelines(schema),
        examples=_examples_block(schema, "entity"),
    )
    user = f"文本: {text}" if zh else f"Text: {text}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ---------------------------------------------------------------------------
# 关系抽取智能体
# ---------------------------------------------------------------------------
RELATION_ZH = """你是知识图谱构建团队中的"关系抽取智能体"。上游的实体抽取智能体已经给出了文本中的实体列表，你的任务是抽取这些实体之间的关系三元组。

【实体类型表】
{entity_types}

【关系类型表】格式：关系名（头实体类型 → 尾实体类型）
{relation_types}

【规则】
1. 关系名只能取自关系类型表，并注意方向：head 是头实体，tail 是尾实体，类型要符合括号中的约束。
2. head 和 tail 优先使用实体列表中的名称。如果某个关系必需的实体被上游遗漏了，可以直接使用原文片段，并把它登记到 new_entities 中反馈给实体抽取智能体。
3. 只抽取文本明确表达的关系，不要依靠常识或背景知识推断。
4. 文本表达了多少个三元组就输出多少个，不要遗漏；同一个三元组不要重复输出。
5. 每个三元组的 evidence 填写支持它的原文片段（尽量简短）。
6. 只输出一个 JSON 对象：{{"triples": [{{"head": "…", "relation": "…", "tail": "…", "evidence": "…"}}], "new_entities": [{{"name": "…", "type": "…"}}]}}；没有关系时 triples 为空数组。
{guidelines}{examples}"""

RELATION_EN = """You are the "Relation Extraction Agent" in a knowledge-graph construction team. The upstream Entity Extraction Agent has listed the entities in the text; your job is to extract relation triples among them.

[Entity types]
{entity_types}

[Relation types] format: relation name (head entity type -> tail entity type)
{relation_types}

[Rules]
1. The relation name must come from the relation type list. Mind the direction: "head" and "tail" must satisfy the type constraint in parentheses.
2. Prefer names from the entity list for head and tail. If an entity required by a relation was missed upstream, you may use a verbatim span from the text and register it in "new_entities" as feedback to the Entity Extraction Agent.
3. Extract only relations explicitly expressed in the text. Do not infer from world knowledge.
4. Output every triple the text expresses, without omissions or duplicates.
5. For each triple, "evidence" is a short verbatim span supporting it.
6. Output a single JSON object: {{"triples": [{{"head": "...", "relation": "...", "tail": "...", "evidence": "..."}}], "new_entities": [{{"name": "...", "type": "..."}}]}}; use an empty list if there are no relations.
{guidelines}{examples}"""


def relation_messages(schema: KGSchema, text: str, entities: list[Entity]) -> list[dict]:
    zh = schema.language == "zh"
    system = (RELATION_ZH if zh else RELATION_EN).format(
        entity_types=render_entity_types(schema),
        relation_types=render_relation_types(schema),
        guidelines=_guidelines(schema),
        examples=_examples_block(schema, "relation"),
    )
    ents = _j([{"name": e.name, "type": e.type} for e in entities])
    user = f"文本: {text}\n实体列表: {ents}" if zh else f"Text: {text}\nEntities: {ents}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# 审核智能体反馈"可能遗漏"后，关系抽取智能体的补充抽取
SUPPLEMENT_ZH = """知识审核智能体复核后认为，下面这些三元组可能被你遗漏了：
{suggestions}

请对照原文逐条核对。只保留原文明确表达、且符合关系类型表（关系名、方向、头尾实体类型）的三元组；不成立的直接丢弃，不要为了凑数而保留。
只输出一个 JSON 对象：{{"triples": [{{"head": "…", "relation": "…", "tail": "…", "evidence": "…"}}], "new_entities": []}}。"""

SUPPLEMENT_EN = """After review, the Knowledge Audit Agent believes you may have missed the following triples:
{suggestions}

Check each one against the text. Keep only those that are explicitly expressed in the text and conform to the relation type list (name, direction, head/tail types); drop the rest. Do not keep a triple just to have more output.
Output a single JSON object: {{"triples": [{{"head": "...", "relation": "...", "tail": "...", "evidence": "..."}}], "new_entities": []}}."""


def supplement_messages(
    schema: KGSchema, text: str, entities: list[Entity], previous: list[Triple], suggestions: list[dict]
) -> list[dict]:
    zh = schema.language == "zh"
    msgs = relation_messages(schema, text, entities)
    prev = {"triples": [t.model_dump() for t in previous], "new_entities": []}
    msgs.append({"role": "assistant", "content": _j(prev)})
    sug = "\n".join(f"- {_j(s)}" for s in suggestions)
    msgs.append({"role": "user", "content": (SUPPLEMENT_ZH if zh else SUPPLEMENT_EN).format(suggestions=sug)})
    return msgs


# ---------------------------------------------------------------------------
# 单智能体基线：一次调用同时完成实体与关系抽取
# ---------------------------------------------------------------------------
SINGLE_ZH = """你是一个知识图谱构建助手。请从文本中抽取实体和实体之间的关系三元组。

【实体类型表】
{entity_types}

【关系类型表】格式：关系名（头实体类型 → 尾实体类型）
{relation_types}

【规则】
1. 实体名必须是原文中连续出现的片段，原样摘录；实体类型只能取自实体类型表。
2. 同一实体在文中有多种写法时，每种写法各输出一条。
3. 关系名只能取自关系类型表，注意方向和头尾实体类型约束；head 和 tail 必须是 entities 中的实体名。
4. 只抽取文本明确表达的关系，不要依靠常识推断；不要遗漏，也不要重复。
5. 只输出一个 JSON 对象：{{"entities": [{{"name": "…", "type": "…"}}], "triples": [{{"head": "…", "relation": "…", "tail": "…", "evidence": "…"}}]}}。
{guidelines}{examples}"""

SINGLE_EN = """You are a knowledge-graph construction assistant. Extract the entities in the text and the relation triples among them.

[Entity types]
{entity_types}

[Relation types] format: relation name (head entity type -> tail entity type)
{relation_types}

[Rules]
1. An entity name must be a contiguous span copied verbatim from the text; its type must come from the entity type list.
2. If the same entity appears in several surface forms, output each form as a separate item.
3. The relation name must come from the relation type list; mind the direction and the head/tail type constraint; head and tail must be names listed in "entities".
4. Extract only relations explicitly expressed in the text, without omissions or duplicates. Do not infer from world knowledge.
5. Output a single JSON object: {{"entities": [{{"name": "...", "type": "..."}}], "triples": [{{"head": "...", "relation": "...", "tail": "...", "evidence": "..."}}]}}.
{guidelines}{examples}"""


def single_messages(schema: KGSchema, text: str) -> list[dict]:
    zh = schema.language == "zh"
    system = (SINGLE_ZH if zh else SINGLE_EN).format(
        entity_types=render_entity_types(schema),
        relation_types=render_relation_types(schema),
        guidelines=_guidelines(schema),
        examples=_examples_block(schema, "single"),
    )
    user = f"文本: {text}" if zh else f"Text: {text}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# 单智能体自检：让同一个模型在同一段对话里检查并修改自己的输出（"多一次调用"的对照）
SELFCHECK_ZH = """请对照原文和类型表，逐条检查你上面的输出并加以修改：
1. 删除原文没有明确表达、仅凭常识推断，或不符合关系类型表（关系名、方向、头尾实体类型）的三元组；
2. 关系名选错、方向颠倒或实体边界不准确的，改正它；
3. 原文明确表达但被遗漏的实体和三元组，补上；
4. 不属于任何实体类型的条目删除，类型标错的改正。
只输出修改后的完整 JSON 对象，格式与上面相同；如果无需修改，原样输出。"""

SELFCHECK_EN = """Check your output above item by item against the text and the type lists, and revise it:
1. Remove triples that the text does not explicitly express, that rely on world knowledge only, or that violate the relation type list (name, direction, head/tail types).
2. Correct triples whose relation name is wrong, whose direction is reversed, or whose entity boundary is inaccurate.
3. Add entities and triples that the text explicitly expresses but you missed.
4. Remove items that belong to no entity type and correct wrongly typed entities.
Output only the complete revised JSON object in the same format as above; if nothing needs to change, output it unchanged."""


def single_selfcheck_messages(schema: KGSchema, text: str, first_output: str) -> list[dict]:
    msgs = single_messages(schema, text)
    msgs.append({"role": "assistant", "content": first_output})
    msgs.append({"role": "user", "content": SELFCHECK_ZH if schema.language == "zh" else SELFCHECK_EN})
    return msgs


# ---------------------------------------------------------------------------
# 知识融合智能体：候选实体对判定
# ---------------------------------------------------------------------------
FUSION_ZH = """你是知识图谱构建团队中的"知识融合智能体"。下面给出若干候选实体对，它们名称相近或存在包含、缩写关系。请结合上下文逐对判断：两个名称是否指向现实世界中的同一个实体。

【判断标准】
- 应合并：同一实体的全称与简称、别名、译名、带头衔或修饰语的称呼（如"北京大学"与"北大"、"奥巴马"与"贝拉克·奥巴马"）。
- 不应合并：只是名称相似或有包含关系、实际是不同实体（如"北京大学"与"北京大学出版社"、"华盛顿"（人）与"华盛顿州"、父子或同姓的不同人、作品与其改编作品）；上位概念与下位概念；无法从上下文确认时也不要合并。

只输出一个 JSON 对象：{"decisions": [{"id": 1, "same": true, "reason": "一句话理由"}]}，每个候选对一条，id 与输入对应。"""

FUSION_EN = """You are the "Knowledge Fusion Agent" in a knowledge-graph construction team. Below are candidate entity pairs whose names are similar, or where one contains or abbreviates the other. Using the context, decide for each pair whether the two names refer to the same real-world entity.

[Criteria]
- Merge: full name vs. short name, alias, abbreviation, transliteration, or a name with a title/modifier (e.g. "Barack Obama" vs "Obama"; "United States" vs "U.S.").
- Do not merge: names that merely look alike or contain one another but denote different entities (e.g. "Washington" the person vs "Washington State"; a university vs its press; different people sharing a surname; a work vs its adaptation); a general concept vs a specific instance; cases the context cannot confirm.

Output a single JSON object: {"decisions": [{"id": 1, "same": true, "reason": "one-sentence reason"}]}, one item per pair, with ids matching the input."""


def fusion_messages(lang: str, pairs: list[dict]) -> list[dict]:
    """pairs: [{"id", "a": {"name","type","context"}, "b": {...}}]"""
    zh = lang == "zh"
    lines = []
    for p in pairs:
        a, b = p["a"], p["b"]
        if zh:
            lines.append(
                f"候选对 {p['id']}:\n  A: {a['name']}（类型: {a.get('type') or '未知'}）上下文: {a.get('context') or '无'}\n"
                f"  B: {b['name']}（类型: {b.get('type') or '未知'}）上下文: {b.get('context') or '无'}"
            )
        else:
            lines.append(
                f"Pair {p['id']}:\n  A: {a['name']} (type: {a.get('type') or 'unknown'}) context: {a.get('context') or 'n/a'}\n"
                f"  B: {b['name']} (type: {b.get('type') or 'unknown'}) context: {b.get('context') or 'n/a'}"
            )
    return [
        {"role": "system", "content": FUSION_ZH if zh else FUSION_EN},
        {"role": "user", "content": "\n".join(lines)},
    ]


# ---------------------------------------------------------------------------
# 知识审核智能体
# ---------------------------------------------------------------------------
AUDIT_ZH = """你是知识图谱构建团队中的"知识审核智能体"，负责在知识入库前把关。其他智能体已经从文本中抽取了候选三元组，请你对照原文逐条审核。

【实体类型表】
{entity_types}

【关系类型表】格式：关系名（头实体类型 → 尾实体类型）
{relation_types}

【审核结论】对每条候选三元组给出 verdict：
- "accept"：原文明确表达了这条关系，头尾实体、关系类型和方向都正确。
- "revise"：原文确实表达了这两个实体之间的关系，但关系名选错、方向颠倒，或实体边界不准确。此时在 revised 中给出修正后的三元组（head、tail 必须是原文片段，relation 必须取自关系类型表）。
- "reject"：原文没有表达这条关系（无中生有、仅凭常识推断、张冠李戴），或者它不符合关系类型表的定义与类型约束且无法修正。

【规则】
1. 只依据给定原文判断，不使用外部知识。
2. confidence 是你对该结论的把握，取 0 到 1 之间的小数。
3. 候选条目后面若带有"[规则提示: …]"，是规则校验发现的疑点，请重点核对。
4. 审核完候选条目后，再检查一遍原文：如果有原文明确表达、符合关系类型表、但候选中遗漏的三元组，把它们列入 missing，反馈给关系抽取智能体；没有就给空数组。不要把候选中已有的或被你拒绝的条目写进 missing。
5. 同时审核实体列表，在 entity_fixes 中只列出需要改动的实体：不属于实体类型表中任何类型的条目（泛指的描述、普通名词、残缺片段等）写 {{"name": "…", "action": "drop"}}；类型标错的写 {{"name": "…", "action": "retype", "type": "正确类型"}}。没有问题的实体不要列出。
6. 只输出一个 JSON 对象：
{{"reviews": [{{"id": 1, "verdict": "accept", "confidence": 0.9, "reason": "一句话理由", "revised": null}}], "missing": [{{"head": "…", "relation": "…", "tail": "…", "evidence": "…"}}], "entity_fixes": [{{"name": "…", "action": "drop"}}]}}
{guidelines}"""

AUDIT_EN = """You are the "Knowledge Audit Agent" in a knowledge-graph construction team, the gatekeeper before knowledge enters the graph. Other agents have extracted candidate triples from the text; review each one against the text.

[Entity types]
{entity_types}

[Relation types] format: relation name (head entity type -> tail entity type)
{relation_types}

[Verdicts] Give each candidate triple a verdict:
- "accept": the text explicitly expresses this relation; head, tail, relation type and direction are all correct.
- "revise": the text does express a relation between these two entities, but the relation name is wrong, the direction is reversed, or an entity boundary is inaccurate. Put the corrected triple in "revised" (head and tail must be verbatim spans; the relation must come from the relation type list).
- "reject": the text does not express this relation (fabricated, inferred from world knowledge only, or mismatched arguments), or it violates the definition/type constraint of the relation type list and cannot be fixed.

[Rules]
1. Judge only from the given text; do not use outside knowledge.
2. "confidence" is how sure you are of the verdict, a number between 0 and 1.
3. A candidate followed by "[rule hint: ...]" was flagged by rule checks; examine it carefully.
4. After reviewing the candidates, re-read the text: if a triple is explicitly expressed, fits the relation type list, and is missing from the candidates, list it in "missing" as feedback to the Relation Extraction Agent; otherwise give an empty list. Do not repeat candidates or items you rejected.
5. Also review the entity list. In "entity_fixes" list only the entities that need a change: {{"name": "...", "action": "drop"}} for items that are not valid entities of any type in the entity type list (generic descriptions, common nouns, fragments), or {{"name": "...", "action": "retype", "type": "correct type"}} for entities with a wrong type. Do not list entities that are fine.
6. Output a single JSON object:
{{"reviews": [{{"id": 1, "verdict": "accept", "confidence": 0.9, "reason": "one-sentence reason", "revised": null}}], "missing": [{{"head": "...", "relation": "...", "tail": "...", "evidence": "..."}}], "entity_fixes": [{{"name": "...", "action": "drop"}}]}}
{guidelines}"""


def audit_messages(schema: KGSchema, text: str, entities: list[Entity], candidates: list[dict]) -> list[dict]:
    """candidates: [{"id", "head", "relation", "tail", "flags": [...]}]"""
    zh = schema.language == "zh"
    system = (AUDIT_ZH if zh else AUDIT_EN).format(
        entity_types=render_entity_types(schema),
        relation_types=render_relation_types(schema),
        guidelines=_guidelines(schema),
    )
    lines = []
    for c in candidates:
        hint = ""
        if c.get("flags"):
            hint = f" [规则提示: {'; '.join(c['flags'])}]" if zh else f" [rule hint: {'; '.join(c['flags'])}]"
        lines.append(f"{c['id']}. ({c['head']}, {c['relation']}, {c['tail']}){hint}")
    ents = _j([{"name": e.name, "type": e.type} for e in entities])
    if zh:
        user = f"原文: {text}\n实体列表: {ents}\n候选三元组:\n" + ("\n".join(lines) if lines else "（无）")
    else:
        user = f"Text: {text}\nEntities: {ents}\nCandidate triples:\n" + ("\n".join(lines) if lines else "(none)")
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
