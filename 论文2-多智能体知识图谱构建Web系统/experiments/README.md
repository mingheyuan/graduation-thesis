# 实验

全部实验都用 DeepSeek-V4.1-Flash（关闭思考模式，`temperature=0`）真实运行得到。请求中的模型名是 DeepSeek 接口的兼容别名 `deepseek-chat`，服务端实际由 `deepseek-flash` 应答，每条缓存记录的 `model` 字段记录了应答模型。

## 目录

| 路径 | 内容 |
| --- | --- |
| `run_sentence.py` | 句子级抽取实验（CoNLL04、DuIE 2.0）：单智能体基线与多智能体各配置的对比 |
| `run_document.py` | 文档级实验（Re-DocRED）：知识融合智能体的评估 |
| `metrics.py` | P/R/F1（微平均、宏平均）、自助法置信区间、配对自助检验 |
| `datasets.py` / `common.py` | 数据读取、抽样、示例选取、带缓存的模型客户端 |
| `build_duie_schema.py` / `build_redocred_schema.py` | 生成数据集对应的 Schema |
| `cache/*.jsonl` | 大模型调用缓存：每行是"请求的 SHA-256 → 模型原始响应与 token 用量"，不含请求原文 |
| `results/<数据集>-<tag>/` | 每个系统配置的逐样本原始输出（`<配置>.jsonl`）与汇总指标（`metrics.json`） |
| `make_report.py` | 由各 `metrics.json` 生成汇总表 `results/summary.md` 和论文用图 `figures/*.png` |

`tag` 为 `main` 的是论文报告的正式结果；`devtune*` 是在开发数据上调试提示词时的记录，不作为结论。

## 复现

```bash
python data/download.py                      # 下载数据集
# 只读缓存模式：不发出任何 API 请求，不需要密钥，得到与论文完全相同的数字
MAKG_CACHE_ONLY=1 python experiments/run_sentence.py conll04 --split test --tag main
MAKG_CACHE_ONLY=1 python experiments/run_sentence.py duie --split dev --limit 1000 --tag main
MAKG_CACHE_ONLY=1 python experiments/run_document.py --split dev --limit 200 --tag main \
    --configs single,ma_extract,ma_fusion_rule,ma_fusion
MAKG_CACHE_ONLY=1 python experiments/run_document.py --split dev --limit 200 --tag main --subset 100 \
    --configs single,ma_extract,ma_fusion_rule,ma_fusion,ma_audit_nofb,ma_audit,ma_full_nofb,ma_full
python experiments/analyze_audit.py && python experiments/analyze_errors.py   # 审核决定正误、错误类型等分析
python experiments/make_report.py            # 生成 results/summary.md 汇总表和 figures/ 下的图
```

去掉 `MAKG_CACHE_ONLY=1` 并删除对应的缓存文件即可用自己的密钥重新调用模型。云端模型的输出不保证逐字节一致，重新调用得到的数字可能有小幅波动。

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

- Re-DocRED 上带审核的配置单篇输出长、费用高，而 API 账户额度有限：这些配置（`ma_audit_nofb`、`ma_audit`、`ma_full_nofb`、`ma_full`）只在抽样结果的前 100 篇上运行（`--subset 100`，结果在 `results/redocred-main-sub100/`，其余配置在同一子集上重新统计）。融合相关的四个配置在 200 篇上完整运行。
- `single_selfcheck` 是"单智能体自检"对照：同一个模型在同一段对话里检查并修改一遍自己的输出，调用次数与"实体+关系"两个智能体相同。它只在两个句子级数据集上运行。
- DuIE 2.0 的协议不允许再分发数据，结果文件和缓存中没有完整的原句，只有样本在开发集中的行号，以及模型抽取出的实体、三元组、简短的证据片段和审核理由。其中约 7% 的句子较短，被某个证据片段覆盖了大部分；是否保留这部分文件，请对照 DuIE 的协议决定。
