# 实验

所有结果都来自真实运行。运行环境 Apple M1 Pro / 16 GB / Python 3.12，单线程。

文件名和方案名沿用了生成时的叫法，与论文里的名称对应如下：

| 论文中的名称 | 文件名 / 方案名 |
| --- | --- |
| 测试集（方案定稿后生成，种子 20270901） | `final` |
| 碎片改写子集 | `final_fragrw` |
| 前期评估集一、二、三（种子 20261129、20270101、20270601） | `test`、`retest`、`confirm` |
| 完整系统 / 无大模型的完整系统 / 词典门控 | `full_plus` / `no_llm_plus` / `full_lexgate_plus` |
| 初版系统（碎片只靠提示语定位）及其无大模型、词典门控版本 | `full` / `no_llm` / `full_lexgate` |
| 基线一仅规则、基线二仅模型、不带历史的仅模型 | `rule_only`、`model_only`、`model_only_nohist` |
| 消融：规则 + 策略矩阵、规则 + 实体识别、规则 + 实体识别 + 策略矩阵 | `rule_policy`、`rule_ner`、`rule_ner_policy` |


## 脚本

| 文件 | 作用 |
| --- | --- |
| `../src/mas_dlp/eval/run.py` | 评测入口：在指定用例集上重放若干方案，写出逐用例结果与汇总 |
| `check_endpoint.py` | 更换接口时的一致性抽查 |
| `warm_model_only.py` | 以并发方式预先调用“仅模型”基线并缓存（正式评测时命中缓存，耗时取缓存中记录的真实调用耗时） |
| `../src/mas_dlp/sim/live.py` | 在线模式：大模型驱动的角色智能体 |
| `make_tables.py` | 从结果文件生成 `results/tables.md` |
| `make_figures.py` | 从结果文件生成结果图 `figures/fig6-*.png` 等 |
| `make_diagrams.py` | 生成不依赖结果的示意图（技术路线、推断实例、处置流程、用例生成流程、总线模式） |

## `results/`

| 文件 | 内容 |
| --- | --- |
| `<用例集>_summary.json` | 各方案的汇总指标，含按用例类型、拓扑、通道、场景、是否改写的分组结果，以及大模型用量。用例集取 `dev`、`final`、`final_fragrw`、`test`、`retest`、`confirm`、`dev_fragrw` |
| `<用例集>_<方案>.cases.jsonl` | 逐用例原始结果：每个事件的期望处置、实际处置、耗时、大模型调用次数；用例级的识别、误报、残留、任务完成判定 |
| `*_run.txt`、`*_warm.txt`、`*_gen.txt` | 评测运行、仅模型基线并发预热、用例集生成与改写的终端输出 |
| `tables.md` | 由 `make_tables.py` 汇总的全部方案、全部用例集的结果清单，供查阅和核对；论文第 5、6 章的数据表由 `scripts/sync_tables.py` 直接从结果文件写入 |
| `facts.txt` | 论文正文中引用的派生数字（由 `scripts/facts.py` 生成，便于逐条核对） |
| `endpoint_check.json`、`endpoint_check_official.json` | 更换接口时的一致性抽查：同一批 450 个请求分别重发到转发接口和官方接口，与原返回比较 |
| `ner_eval.json` | CRF 实体识别器的留出评测 |
| `live_<配置>.jsonl`、`live_summary.json`、`live_run.txt` | 在线模式的逐次运行记录（含每个事件的原始输出、处置、送达内容）与汇总 |

## `llm_cache/`

每个文件是一类大模型调用的全部原始记录（JSON Lines）：请求内容、原始返回、耗时、token 用量、调用时间。评测脚本以请求内容的哈希为键优先读取这里的记录，所以没有接口密钥也能重放出相同的结果；本地各层的耗时每次运行会有微小波动，大模型调用的耗时取记录中的实测值。

| 文件 | 调用数 | 用途 |
| --- | --- | --- |
| `pools.jsonl` | 76 | 生成敏感属性表述、中性句、干扰句、实体识别训练句式 |
| `paraphrase.jsonl` | 782 | 常规改写 603（测试集 166，前期集一、二、三依次为 158、133、146）；碎片事件改写 179（开发集 69、测试集 110） |
| `model_only.jsonl` | 6138 | 基线二（测试集 1499、碎片改写子集 142，前期集一、二、三依次为 1472、1489、1466，开发集抽样试跑 70） |
| `model_only_nohist.jsonl` | 2971 | 基线二不带历史轨迹的变体（测试集 1499、前期集一 1472） |
| `full.jsonl` | 1808 | 完整系统与初版（两者提示词相同，共用缓存）的灰区裁决与摘要改写。完整运行一遍：测试集 374，开发集 144，前期集一、二、三依次为 371、378、383；其余是在线模式中的检测调用和调参、修订过程中已作废的请求 |
| `full_lexgate.jsonl` | 1462 | 词典门控的版本。完整运行一遍：测试集 308，开发集 138，前期集一、二、三依次为 292、303、308；其余是已作废的请求 |
| `live_agents.jsonl` | 232 | 在线模式中的角色智能体 |
| `endpoint_check.jsonl`、`endpoint_check_official.jsonl` | 各 450 | 更换接口时一致性抽查的返回，不参与任何实验 |

每条记录的 `endpoint` 字段是实际调用的接口主机名（没有该字段的是早期经 DeepSeek 官方接口的调用），`model` 字段是接口返回的模型名。缓存中不包含接口密钥。

## 复现

```bash
cd ../src
python -m mas_dlp.eval.run --split final --methods no_guard rule_only model_only model_only_nohist rule_policy rule_ner rule_ner_policy no_llm no_llm_plus full_lexgate_plus full_plus full
python -m mas_dlp.eval.run --split final_fragrw --methods rule_only model_only no_llm no_llm_plus full full_plus
python -m mas_dlp.eval.run --split test --methods no_guard rule_only model_only model_only_nohist rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.eval.run --split retest --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.eval.run --split confirm --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.sim.live --runs 4 --guards no_guard no_llm full no_llm_plus full_plus
cd .. && python experiments/make_tables.py && python experiments/make_figures.py && python experiments/make_diagrams.py
```
