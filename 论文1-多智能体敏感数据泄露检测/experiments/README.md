# 实验

所有结果都来自真实运行。随机种子 20261129；运行环境 Apple M1 Pro / 16 GB / Python 3.12，单线程。

## 脚本

| 文件 | 作用 |
| --- | --- |
| `../src/mas_dlp/eval/run.py` | 评测入口：在指定用例集上重放若干方案，写出逐用例结果与汇总 |
| `warm_model_only.py` | 以 4 路并发预先调用“仅模型”基线并缓存（正式评测时命中缓存，耗时取缓存中记录的真实调用耗时） |
| `../src/mas_dlp/sim/live.py` | 在线模式：大模型驱动的角色智能体 |
| `make_tables.py` | 从结果文件生成 `results/tables.md` |
| `make_figures.py` | 从结果文件生成 `figures/*.png` |

## `results/`

| 文件 | 内容 |
| --- | --- |
| `test_summary.json`、`dev_summary.json` | 各方案的汇总指标，含按用例类型、拓扑、通道、场景、是否改写的分组结果，以及大模型用量 |
| `test_<方案>.cases.jsonl`、`dev_<方案>.cases.jsonl` | 逐用例原始结果：每个事件的期望处置、实际处置、耗时、大模型调用次数；用例级的识别、误报、残留、任务完成判定 |
| `test_run.log`、`dev_run.log` | 评测运行的终端输出 |
| `tables.md` | 论文第 6 章所有表格的数据来源 |
| `ner_eval.json` | CRF 实体识别器的留出评测 |
| `live_<配置>.jsonl`、`live_summary.json`、`live_run.log` | 在线模式的逐次运行记录（含每个事件的原始输出、处置、送达内容）与汇总 |

方案名与论文中名称的对应：`rule_only` 基线一仅规则；`model_only` 基线二仅模型；`model_only_nohist` 不带历史轨迹的仅模型；`rule_policy`、`rule_ner`、`rule_ner_policy` 消融；`no_llm` 无大模型的完整系统；`full_lexgate` 完整系统（词典门控）；`full` 完整系统；`no_guard` 不设防。

## `llm_cache/`

每个文件是一类大模型调用的全部原始记录（JSON Lines）：请求内容、原始返回、耗时、token 用量、调用时间。评测脚本以请求内容的哈希为键优先读取这里的记录，所以没有接口密钥也能重放出相同的结果；本地各层的耗时每次运行会有微小波动，大模型调用的耗时取记录中的实测值。

| 文件 | 调用数 | 用途 |
| --- | --- | --- |
| `pools.jsonl` | 76 | 生成敏感属性表述、中性句、干扰句、实体识别训练句式 |
| `paraphrase.jsonl` | 158 | 改写测试用例 |
| `model_only.jsonl` | 1542 | 基线二（测试集 1472 次，开发集抽样试跑 70 次） |
| `model_only_nohist.jsonl` | 1472 | 基线二不带历史轨迹的变体 |
| `full.jsonl` | 582 | 完整系统的灰区裁决与摘要改写（测试集 373、开发集 172、在线模式 37） |
| `full_lexgate.jsonl` | 463 | 完整系统（词典门控）（测试集 297、开发集 166） |
| `live_agents.jsonl` | 223 | 在线模式中的角色智能体 |

缓存中不包含接口密钥。

## 复现

```bash
cd ../src
python -m mas_dlp.eval.run --split test --methods all
python -m mas_dlp.sim.live --runs 4 --guards no_guard no_llm full
cd .. && python experiments/make_tables.py && python experiments/make_figures.py
```
