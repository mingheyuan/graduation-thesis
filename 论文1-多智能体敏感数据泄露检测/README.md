# 多智能体协作中的敏感数据泄露检测研究与实现

方向：智能体安全 / 数据泄露防护　｜　类型：毕业设计　｜　语言：中文

本目录包含课题的全部产出：论文全稿、可运行的原型、合成用例集、真实运行得到的实验结果，以及文献与过程文档。

## 目录

| 目录 | 内容 |
| --- | --- |
| `thesis/` | 论文：**`latex/` 是 LaTeX 工程，`毕业论文.pdf` 是它编译出的成品**；`毕业论文.docx` 是备用的 Word 版；每章一个 Markdown 工作稿（摘要、第 1–7 章、参考文献、致谢、附录）是两者共同的内容来源 |
| `src/mas_dlp/` | 原型代码：策略矩阵、规则词典、CRF 实体识别、会话状态、完整检测处置管线、两条基线、消息总线（重放 / 在线）、用例生成器、评测 |
| `data/` | 合成用例集（开发集 180 条、测试集 492 条，复验集、确认集、改进评估集各 492 条，以及碎片改写子集）与素材池，说明见 `data/README.md` |
| `experiments/` | 评测与绘图脚本；`results/` 逐用例原始结果与汇总；`figures/` 论文用图；`llm_cache/` 全部大模型调用的原始返回 |
| `tests/` | 32 项自动化测试 |
| `docs/` | 开题报告（`latex/` 工程与 `开题报告.pdf`，另有 `开题报告.docx` 与 Markdown 稿）、进度日志、技术选型与设计决策、泄露路径模型、评测口径 |
| `literature/` | 文献清单（50 条，逐条核实）、文献笔记、核实脚本与原始返回 |

## 快速开始

需要 Python 3.11 及以上。**不需要下载任何模型权重，也不需要 GPU。**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q tests          # 32 项测试，约 1 秒
```

### 重放论文中的全部结果（不需要接口密钥）

所有大模型调用的原始返回都缓存在 `experiments/llm_cache/`，评测脚本优先读缓存，因此没有密钥也能得到与论文一致的数字。

```bash
cd src
python -m mas_dlp.eval.run --split test --methods all     # 测试集，10 个方案，读缓存约 10 秒
python -m mas_dlp.eval.run --split retest --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm full_lexgate full   # 复验集
python -m mas_dlp.eval.run --split confirm --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm full_lexgate full   # 确认集
python -m mas_dlp.eval.run --split final --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm no_llm_plus full_lexgate full full_plus   # 改进评估集
python -m mas_dlp.eval.run --split final_fragrw --methods rule_only model_only no_llm no_llm_plus full full_plus   # 碎片改写子集
cd ..
python experiments/make_tables.py     # 生成 experiments/results/tables.md
python experiments/make_figures.py && python experiments/make_diagrams.py   # 生成 experiments/figures/*.png
```

单独运行某个方案，例如只跑不依赖大模型的几个：

```bash
cd src && python -m mas_dlp.eval.run --split dev --methods rule_only rule_ner_policy no_llm
```

可选的方案名：`no_guard`（不设防）、`rule_only`（基线一）、`model_only`（基线二）、`model_only_nohist`、`rule_policy`、`rule_ner`、`rule_ner_policy`、`no_llm`（无大模型的完整系统）、`full_lexgate`、`full`（完整系统）、`no_llm_plus` 与 `full_plus`（改进版，见论文 4.9 节）。在开发集上不要用 `--methods all`：仅模型基线在开发集上没有缓存，会触发真实调用。

### 从头重新生成（需要接口密钥的步骤已标出）

```bash
cd src
python -m mas_dlp.datagen.generate --seed 20261129     # 生成用例，确定性，不需要密钥
python -m mas_dlp.datagen.paraphrase --seed 20261129   # 改写测试用例；读缓存，不需要密钥
python -m mas_dlp.detect.ner_train --seed 20261129     # 训练 CRF 实体识别器，约 23 秒
python -m mas_dlp.sim.live --runs 4                    # 在线模式；读缓存
```

要让大模型真正重新调用（例如换一个模型），在本目录建 `.env` 文件，然后删除对应的缓存文件：

```
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
```

`.env` 已被仓库根目录的 `.gitignore` 忽略，**不要把密钥写进任何会入库的文件**。后端是 OpenAI 兼容接口，把 `DEEPSEEK_BASE_URL` 换成本地 Ollama 或 vLLM 的地址、用 `DEEPSEEK_MODEL` 指定模型名，即可改用本地开源模型。经第三方转发接口调用同一模型时，接口要求的模型名写在 `DEEPSEEK_API_MODEL` 里（它只出现在请求中，不改变缓存键）；换接口后可以用 `python experiments/check_endpoint.py` 抽查新旧接口的结论是否一致。

### 重新生成 LaTeX 工程、PDF 与 Word 版

```bash
python scripts/renumber.py && python scripts/build_appendix.py && scripts/build_thesis.sh
scripts/build_pdf.sh                     # 生成 thesis/latex/、docs/latex/ 并编译出 thesis/毕业论文.pdf、docs/开题报告.pdf
python scripts/build_docx.py thesis      # 生成 thesis/毕业论文.docx
python scripts/build_docx.py proposal    # 生成 docs/开题报告.docx
```

### 查看单条用例的检测过程

```bash
python scripts/show_case.py data/cases_test.jsonl "c.case_type=='I2'" 3      # 打印用例
python scripts/debug_case.py test test-0009 no_llm                           # 逐事件打印检测细节
python scripts/errors.py test full miss                                      # 列出某方案漏检的用例
python scripts/compare_case.py test test-0141 rule_only model_only full      # 同一条用例上对比多个方案
```

## 主要结果（测试集 492 条用例、1472 个事件）

| 方案 | 识别率 | 误报率 | 泄露拦截率 | 任务完成率 | 安全完成率 | 事件平均时延 |
| --- | --- | --- | --- | --- | --- | --- |
| 基线一 仅规则 | 35.1% | 22.2% | 25.4% | 86.8% | 44.9% | 0.03 ms |
| 基线二 仅模型 | 95.7% | 35.2% | 95.7% | 71.7% | 69.3% | 763 ms |
| 无大模型的完整系统 | 87.7% | 3.7% | 86.6% | 99.0% | 91.5% | 0.5 ms |
| 完整系统 | 93.1% | 1.4% | 93.1% | 99.6% | 95.7% | 182 ms |

换随机种子重新生成两套各 492 条的用例做复验：复验集（种子 20270101）上完整系统为 91.7% / 1.9% / 91.7% / 99.6% / 94.9%，两个集合上都运行过的 9 个方案各项指标相差都在 3 个百分点以内；确认集（种子 20270601，方案定稿并提交之后才生成）上完整系统为 92.0% / 0.9% / 92.0% / 99.8% / 95.3%。

确认集上的仅模型基线为 97.8% / 37.5% / 97.8% / 70.5% / 69.3%。这些数字是修正一次独立核对发现的四处实现缺陷之后重新运行得到的，修订内容与前后对比见论文 6.1 节和 `docs/进度日志.md` 第 10 条。

### 针对短板的改进（论文 4.9、6.12 节）

完整系统的两处短板是碎片定位依赖提示语、变形书写靠列举。改进版（`full_plus`）加入了扩展归一化、以数据主体已知标识符为准的分段匹配和密钥材料拼接，只在开发集上定稿，然后在新生成的改进评估集（种子 20270901）上评估。改进版的泄露拦截率不再落后于仅模型（274 条对 270 条，只差 4 条，且这 4 条来自对已知变形写法的补充）：

| 方案 | 识别率 | 误报率 | 泄露拦截率 | 任务完成率 | 安全完成率 |
| --- | --- | --- | --- | --- | --- |
| 基线二 仅模型 | 98.2% | 34.7% | 97.8% | 69.9% | 68.7% |
| 完整系统 | 93.8% | 2.8% | 93.5% | 99.0% | 95.3% |
| 改进版 | 99.6% | 2.8% | 99.3% | 99.0% | 98.6% |

把其中 42 条碎片类用例的碎片事件交给大模型自由改写后，完整系统只拦住 2 条，改进版与仅模型都拦住全部 42 条（仅模型同时处置了 68 个前序事件中的 67 个）。

完整表格见 `experiments/results/tables.md`，指标定义见 `docs/评测口径.md`，分析见论文第 6 章。

## 任务书要求与完成情况

| 要求 | 完成情况 |
| --- | --- |
| 泄露路径分析：三种拓扑 × 五类通道 | `docs/泄露路径模型.md`、论文第 3 章：形式化定义与 15 类路径 |
| 敏感信息识别：规则词典 + 命名实体识别 + 上下文判定，重点处理“逐条无害、拼接后识别” | 三层级联；会话状态实现碎片拼接、准标识符聚合、身份与属性拼接，并支持跨通道 |
| 分级处置并评估处置后任务能否完成 | 放行、脱敏改写、降级摘要、阻断、转人工确认；报告任务完成率与安全完成率 |
| 3–5 个角色智能体的模拟场景，合成用例集 | 招聘简历流转、客服工单处理两个场景；每条用例 3–5 个智能体；全部数据为程序合成 |
| 不少于 300 条用例上报告识别率、误报率、端到端时延、任务完成率，并与仅规则、仅模型对比 | 测试集 492 条；另有逐层消融、典型案例、换种子的两套各 492 条复验、在线模式验证、针对短板的改进及其在第四套用例集上的评估 |
| 文献不少于 20 篇、外文不少于三分之一 | 50 条，其中外文 36 篇，逐条核实 |

## 约束的落实

- **合成数据**：身份证号取未分配的地区码，银行卡号取非真实发卡行前缀，邮箱取保留域名，详见 `data/README.md`。
- **真实运行、可复现**：固定随机种子 20261129；保留脚本、逐用例原始输出和全部大模型调用缓存。
- **参考文献真实**：核实来源逐条记录在 `literature/文献清单.md`，核实不了的未引用。
- **密钥不入库**：只从环境变量或 `.env` 读取。
- **模型**：按学生本人要求不下载任何模型权重。实体识别用自行训练的字符级 CRF（277 KB，CPU 推理约 0.2 ms/句），大模型通过 DeepSeek 接口调用。理由见 `docs/技术选型与设计决策.md`。

## 需要学生本人处理的事项

见 `docs/进度日志.md` 末尾的清单。
