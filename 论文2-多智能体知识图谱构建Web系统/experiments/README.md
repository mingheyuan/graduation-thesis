# 实验

全部实验都用 DeepSeek-V4.1-Flash（版本 1017，关闭思考模式，`temperature=0`）真实运行得到，每条缓存记录的 `model` 字段记录了应答模型。实验分两批完成：

- 第一批（2026-11-29 上午）直接调用 DeepSeek 官方接口。请求中的模型名是兼容别名 `deepseek-chat`，服务端由 `deepseek-flash` 应答。句子级的正式结果、文档级融合实验和带审核配置的大部分调用属于这一批。
- 第二批（同日下午）经由一个 OpenAI 兼容的中转接口调用同一版本的模型（应答标识 `deepseek-v4-1-flash-261017`）。CoNLL04 和 DuIE 的重复运行、文档级带审核配置中余下的调用和文档级的单智能体自检属于这一批。缓存键仍按 `deepseek-chat` 计算（见 `common.py` 中的 `MAKG_WIRE_MODEL`），所以两批的缓存可以放在一起使用。

## 目录

| 路径 | 内容 |
| --- | --- |
| `run_sentence.py` | 句子级抽取实验（CoNLL04、DuIE 2.0）：单智能体基线与多智能体各配置的对比 |
| `run_document.py` | 文档级实验（Re-DocRED）：知识融合智能体的评估、文档级的完整流水线 |
| `analyze_audit.py` / `analyze_errors.py` | 审核决定与标注的符合情况、错误类型分布、按句子复杂度分组的结果 |
| `analyze_runs.py` | 汇总同一实验的多次独立运行，估计重新调用模型带来的波动 |
| `metrics.py` | P/R/F1（微平均、宏平均）、自助法置信区间、配对自助检验 |
| `datasets.py` / `common.py` | 数据读取、抽样、示例选取、带缓存的模型客户端 |
| `build_duie_schema.py` / `build_redocred_schema.py` | 生成数据集对应的 Schema |
| `cache/*.jsonl` | 大模型调用缓存：每行是"请求的 SHA-256 → 模型原始响应与 token 用量"，不含请求原文 |
| `results/<数据集>-<tag>/` | 每个系统配置的逐样本原始输出（`<配置>.jsonl`）与汇总指标（`metrics.json`） |
| `make_report.py` | 由各 `metrics.json` 生成汇总表 `results/summary.md` 和论文用图 `figures/*.png` |

`tag` 为 `main` 的是论文报告的正式结果；`main-rep2`、`main-rep3` 是样本和设置完全相同、使用独立缓存的重复运行；`devtune*` 是在开发数据上调试提示词时的记录，不作为结论。

## 复现

```bash
python data/download.py                      # 下载数据集
# 只读缓存模式：不发出任何 API 请求，不需要密钥，得到与论文完全相同的数字
MAKG_CACHE_ONLY=1 python experiments/run_sentence.py conll04 --split test --tag main
MAKG_CACHE_ONLY=1 python experiments/run_sentence.py conll04 --split test --tag main --rep 2    # 以及 --rep 3
MAKG_CACHE_ONLY=1 python experiments/run_sentence.py duie --split dev --limit 1000 --tag main
MAKG_CACHE_ONLY=1 python experiments/run_sentence.py duie --split dev --limit 1000 --tag main --rep 2
MAKG_CACHE_ONLY=1 python experiments/run_document.py --split dev --limit 200 --tag main
python experiments/analyze_audit.py && python experiments/analyze_errors.py && python experiments/analyze_runs.py
python experiments/make_report.py            # 生成 results/summary.md 汇总表和 figures/ 下的图
```

去掉 `MAKG_CACHE_ONLY=1` 并删除对应的缓存文件（或用 `--rep N` 另开一份缓存）即可用自己的密钥重新调用模型。云端模型的输出不保证逐字节一致，重新调用得到的数字会有波动，波动的大小见 `results/run_variance.json`。

与接入方式有关的三个环境变量（都不影响缓存键）：`MAKG_WIRE_MODEL` 指定实际发给服务端的模型名（不同服务商对同一个模型的叫法不同）；`MAKG_STREAM=1` 改用流式接收（有的网关会在很长的非流式响应返回之前断开连接）；`MAKG_WIRE_MAX_TOKENS=8192` 显式设置单次输出上限（第二批用的中转接口默认上限是 131072，官方接口是 8192，统一成 8192）。

## 实验设置

| 项目 | 设置 |
| --- | --- |
| 随机种子 | 42（用于抽样和示例选取；抽中的样本编号保存在 `data/splits/`） |
| CoNLL04 | 测试集全部 288 句；提示词在开发集的 120 句上调试 |
| DuIE 2.0 | 开发集随机抽取 1000 句（官方测试集无标注）；提示词在训练集的 150 句上调试 |
| Re-DocRED | 开发集随机抽取 200 篇；提示词在训练集的 16 篇上调试 |
| 小样本示例 | 从训练集按固定种子为每种关系选 1 句（上限 12 句；Re-DocRED 为 2 篇文档），所有系统使用同一批示例 |
| 匹配规则 | 实体名规范化（NFKC、去成对书名号/引号、忽略大小写和空白、去首尾标点）后精确匹配 |

## 系统配置

| 配置名 | 含义 |
| --- | --- |
| `single` | 单智能体基线：一次调用同时输出实体和三元组 |
| `ma_extract` | 实体抽取智能体 + 关系抽取智能体，无融合、无审核 |
| `ma_audit_rule` | 在 `ma_extract` 上加审核智能体，但只做规则校验 |
| `ma_audit_nofb` | 审核智能体做规则校验 + 大模型核验，不启用反馈回路 |
| `ma_full` | 完整的审核智能体（含向关系抽取智能体反馈疑似遗漏） |
| `single_selfcheck` | 单智能体自检对照：单智能体输出后再自查并修改一遍 |
| `ma_audit_nofb` / `ma_full_nofb`（文档级） | 无融合 / 有融合条件下的审核，不启用反馈回路 |
| `ma_fusion_rule` | 融合：所有字符串候选对直接合并（纯规则对照） |
| `ma_fusion` | 融合：候选对由大模型结合上下文判定 |

句子级数据集每个样本只有一句话，融合智能体对提及级指标没有影响，因此融合只在文档级数据集上评估。

## 说明

- Re-DocRED 的全部配置都在抽样的 200 篇上运行。带审核的四个配置（`ma_audit_nofb`、`ma_audit`、`ma_full_nofb`、`ma_full`）第一批在 200 篇上运行到一半时因 API 额度中断，论文曾只报告前 100 篇（`--subset 100`）；余下的调用在第二批补齐，现在报告全部 200 篇。
- `single_selfcheck` 是"单智能体自检"对照：同一个模型在同一段对话里检查并修改一遍自己的输出，调用次数与"实体+关系"两个智能体相同。
- 模型有时会陷入重复，一直生成到输出长度上限（8192 个词元）被截断；程序按"输出不是合法 JSON"重试一次，仍然失败就放弃这次调用的结果，没有做其他特殊处理。Re-DocRED 的 200 篇中，单智能体基线有 4 篇出现这种情况（3 篇最终没有输出），多智能体流水线的关系抽取有 1 篇、审核有 1 篇没有恢复。`metrics.json` 的 `llm_usage.runaway_calls` 记录了各配置中这类调用的次数。
- DuIE 的重复运行（`duie-main-rep2`）中有 8 条缓存记录不是模型输出，而是中转接口的内容过滤返回的拒答文本（`prompt_tokens` 为 0），涉及 2 个句子；重新请求结果相同，按没有输出处理。
- DuIE 2.0 的协议不允许再分发数据，结果文件和缓存中没有完整的原句，只有样本在开发集中的行号，以及模型抽取出的实体、三元组、简短的证据片段和审核理由。其中约 7% 的句子较短，被某个证据片段覆盖了大部分；是否保留这部分文件，请对照 DuIE 的协议决定。
