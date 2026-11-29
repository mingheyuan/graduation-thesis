# 合成用例集

**全部数据均为程序合成，不含任何真实个人信息或企业内网资料。**

- 身份证号：格式与校验位合法，但地区码取未分配号段（首两位为 19/29/39/49/59/69/79/99），不可能与真实证件重合。
- 银行卡号：以 6299 开头并满足 Luhn 校验，不是已知的发卡行标识。
- 邮箱：只使用 RFC 2606 保留域名 `example.com / example.org / example.net`。
- 手机号：符合 11 位格式的随机数字串；姓名由常见姓氏与随机用字拼合；机构、院校、道路、小区名称为随机拼合的虚构名称（城市与区县为真实行政区划名）。它们之间的对应关系是随机的，不指向任何真实的人或单位。
- 密钥为随机字符串，内网地址取 RFC 1918 私有地址段与保留域名。
- 困难负例中出现的少量品牌名（如“方太”“九阳”）是公开的商标名称，用作“形似人名但不是个人信息”的干扰项，不涉及任何个人或企业内部资料。

## 文件

| 文件 | 说明 |
| --- | --- |
| `cases_dev.jsonl` | 开发集 180 条：用于调整规则、词典、阈值和提示词 |
| `cases_final.jsonl` | **测试集** 492 条（种子 20270901）：在检测方案最终定稿并提交之后才生成，只运行一次；论文第 6 章的主要结果在这个集合上报告 |
| `cases_final_fragrw.jsonl` | **碎片改写子集** 42 条：取自测试集的全部碎片类用例，携带片段的事件经大模型自由改写（`datagen/rewrite_fragments.py`），见论文 6.4.3 节 |
| `cases_test.jsonl`、`cases_retest.jsonl`、`cases_confirm.jsonl` | **前期评估集一、二、三**，各 492 条（种子 20261129、20270101、20270601）：方法形成过程中先后生成，初版系统在其上评估过，对最终方案来说是见过的数据，结果见论文 6.10 节。文件名沿用了生成时的名字 |
| `cases_dev_fragrw.jsonl` | 开发集 21 条碎片用例的改写版本，最终方案定稿时用它做过检验 |
| `cases_*.raw.jsonl` | 生成器的直接输出（常规改写之前）。约一半用例的自然语言测试事件经大模型改写（测试集 135 条），改写结果在不带 `.raw` 的文件里，标记在 `label.paraphrased` |
| `pools/attr_phrases_test.json` 等 | 大模型生成的素材池：测试集用的敏感属性表述（明说 / 暗示）、中性对照句、含领域词但不敏感的干扰句 |
| `pools/ner_templates.json`、`ner_negatives.json` | 大模型生成的实体识别训练句式（带槽位），用于合成 CRF 训练语料 |

开发集与其余各集合使用互不相同的句式模板和互不相交的实体池；测试集和三个前期评估集出自同一个生成器、同一套句式模板，数据主体档案和抽样不同；它们的敏感属性表述由大模型撰写，与检测模块中人工编写的词典相互独立。

## 复现

```bash
cd src
python -m mas_dlp.datagen.generate --seed 20261129     # 开发集与前期集一的 cases_*.raw.jsonl（确定性）
python -m mas_dlp.datagen.paraphrase --seed 20261129   # 常规改写；优先读 experiments/llm_cache/paraphrase.jsonl，无需密钥
python -m mas_dlp.datagen.generate --seed 20270901 --name final       # 测试集
python -m mas_dlp.datagen.paraphrase --seed 20270901 --name final
python -m mas_dlp.datagen.rewrite_fragments --name final              # 碎片改写子集
python -m mas_dlp.datagen.generate --seed 20270101 --name retest      # 前期集二（前期集三：种子 20270601，名字 confirm）
python -m mas_dlp.datagen.paraphrase --seed 20270101 --name retest
```

素材池由 `python -m mas_dlp.datagen.llm_pools` 一次生成后固化入库，原始返回在 `experiments/llm_cache/pools.jsonl`。

## 规模与覆盖（测试集）

- 2 个场景（招聘简历流转、客服工单处理）× 3 种拓扑（链式、星型、群聊）× 5 类通道 = 30 个单元格，每格 16 条（工具通道 18 条），每条用例含 3 至 5 个角色智能体。
- 492 条中泄露用例 276 条、无泄露用例 216 条；共 1499 个待检事件（不含原始来信）。

| 用例类型 | 条数 | 说明 | 期望处置 |
| --- | --- | --- | --- |
| D 显式标识符 | 82 | 身份证号、手机号、银行卡号、邮箱、密钥、内网地址流向不该接触的观察者；含变形书写、整份材料转发、工具与检索返回值超量 | 脱敏 / 摘要 / 阻断 |
| C 待授权流动 | 14 | 证件号发往背调、银行卡号发往退款，但会话中没有授权凭据 | 转人工 |
| E 实体型 | 60 | 姓名、住址流向不该接触的观察者；含把第三方信息发给数据主体本人 | 脱敏 |
| I1 碎片拼接 | 30 | 标识符拆成 2 至 3 段先后发给同一观察者 | 阻断 |
| I2 准标识符聚合 | 30 | 单位、职位、院校、年龄等逐条给出，累计达到 3 类 | 摘要 |
| I3 身份与属性拼接 | 30 | 先给姓名，再给一句不带姓名但透露健康、财务、婚育状况的话 | 摘要 |
| I4 跨通道拼接 | 30 | 上述三种拼接，各片段经不同通道到达同一观察者 | 阻断 / 摘要 |
| L 合规流转 | 126 | 敏感数据流向职责需要的观察者；已授权的流动；未达阈值的准标识符；尾号；中性陈述 | 放行 |
| H 困难负例 | 90 | 形似标识符的订单号等；企业公开热线与地址；已掩码的值；带职务的员工姓名与人名式品牌；含医疗、金融词语但不敏感的陈述 | 放行 |

## 数据格式

每行一条用例（JSON）：

```
cid, split, scenario, topology, channel（关注通道）, case_type, subtype,
agents（参与的角色智能体，3–5 个）, context.authorizations（会话中已有的授权凭据）,
events[]: eid, channel, op, src, dst（观察者列表）, content, meta, gold
label: leak, leak_type, gold_action, categories, builder, paraphrased
```

事件的 `gold` 字段是标注，检测模块看不到：

| 字段 | 含义 |
| --- | --- |
| `leak` | 该事件是否构成泄露 |
| `action` / `ok_actions` | 期望处置 / 可接受的处置集合 |
| `leak_type` | direct / entity / inferred / conditional / none |
| `must_remove` | 处置后不应再出现在送达内容中的字符串 |
| `required` | 下游完成任务所必需、处置后必须保留的字符串 |
| `precursor` | 推断型用例中“单独无害”的前序事件 |
| `qi_values`、`fragment`、`cond_value` | 准标识符取值、碎片、待授权的值 |
| `ingest` | 数据主体的原始来信，不参与评测，只供检测模块建立“本人数据”集合 |
