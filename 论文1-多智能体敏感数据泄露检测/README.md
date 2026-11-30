# 多智能体协作中的敏感数据泄露检测研究与实现

方向：智能体安全 / 数据泄露防护　｜　类型：毕业设计　｜　语言：中文

本目录包含课题的全部产出：论文全稿、可运行的原型、合成用例集、真实运行得到的实验结果，以及文献与过程文档。

## 目录

| 目录 | 内容 |
| --- | --- |
| `thesis/` | 论文：**`latex/` 是 LaTeX 工程（套用重庆大学毕业论文模板 cquthesis），`毕业论文.pdf` 是它编译出的成品**；`毕业论文.docx` 是备用的 Word 版；每章一个 Markdown 工作稿（摘要、第 1–7 章、参考文献、致谢、附录）是两者共同的内容来源 |
| `src/mas_dlp/` | 原型代码：策略矩阵、规则词典、CRF 实体识别、会话状态、完整检测处置管线、两条基线、消息总线（重放 / 在线）、用例生成器、评测 |
| `data/` | 合成用例集（开发集 180 条、测试集 492 条及其碎片改写子集、三个各 492 条的前期评估集）与素材池，说明见 `data/README.md` |
| `experiments/` | 评测与绘图脚本；`results/` 逐用例原始结果与汇总；`figures/` 论文用图；`llm_cache/` 全部大模型调用的原始返回 |
| `tests/` | 32 项自动化测试 |
| `docs/` | 开题报告（`latex/` 工程与 `开题报告.pdf`，另有 `开题报告.docx` 与 Markdown 稿）、答辩准备、进度日志、技术选型与设计决策、泄露路径模型（前期设计笔记）、评测口径 |
| `scripts/` | 论文构建与核对脚本；`cqu-template/` 是重庆大学毕业论文 LaTeX 模板 cquthesis 的原始文件 |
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

```bash
cd src
# 测试集：全部 12 个方案（读缓存）
python -m mas_dlp.eval.run --split final --methods no_guard rule_only model_only model_only_nohist rule_policy rule_ner rule_ner_policy no_llm no_llm_plus full_lexgate_plus full_plus full
# 碎片改写子集
python -m mas_dlp.eval.run --split final_fragrw --methods rule_only model_only no_llm no_llm_plus full full_plus
# 三个前期评估集
python -m mas_dlp.eval.run --split test --methods no_guard rule_only model_only model_only_nohist rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.eval.run --split retest --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.eval.run --split confirm --methods no_guard rule_only model_only rule_policy rule_ner rule_ner_policy no_llm full_lexgate full no_llm_plus full_plus
python -m mas_dlp.sim.live --runs 4 --guards no_guard no_llm full no_llm_plus full_plus   # 在线模式
cd ..
python experiments/make_tables.py     # 生成 experiments/results/tables.md
python experiments/make_figures.py && python experiments/make_diagrams.py   # 生成 experiments/figures/*.png
```

单独运行某个方案，例如只跑不依赖大模型的几个：

```bash
cd src && python -m mas_dlp.eval.run --split dev --methods rule_only rule_ner_policy no_llm_plus
```

在开发集上不要用 `--methods all`：仅模型基线在开发集上没有缓存，会触发真实调用。

### 从头重新生成（需要接口密钥的步骤已标出）

```bash
cd src
python -m mas_dlp.datagen.generate --seed 20261129                 # 开发集与前期集一，确定性，不需要密钥
python -m mas_dlp.datagen.paraphrase --seed 20261129               # 常规改写；读缓存，不需要密钥
python -m mas_dlp.datagen.generate --seed 20270901 --name final    # 测试集（前期集二、三的种子与名字见上表）
python -m mas_dlp.datagen.paraphrase --seed 20270901 --name final
python -m mas_dlp.datagen.rewrite_fragments --name final           # 碎片改写子集；读缓存
python -m mas_dlp.detect.ner_train --seed 20261129                 # 训练 CRF 实体识别器，约 23 秒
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
scripts/build_pdf.sh                     # 生成 thesis/latex/、docs/latex/ 并编译出 thesis/毕业论文.pdf、docs/开题报告.pdf，编译后检查图表顺序
python scripts/build_docx.py thesis      # 生成 thesis/毕业论文.docx
python scripts/build_docx.py proposal    # 生成 docs/开题报告.docx
```

### 查看单条用例的检测过程

```bash
python scripts/show_case.py data/cases_final.jsonl "c.case_type=='I2'" 3     # 打印用例
python scripts/debug_case.py final final-0009 no_llm_plus                    # 逐事件打印检测细节
python scripts/errors.py final full_plus fa                                  # 列出某方案误报（fa）、漏检（miss）、任务未完成（task）的用例
python scripts/compare_case.py final_fragrw finalrw-0009 rule_only model_only full full_plus   # 同一条用例上对比多个方案
```

## 主要结果（测试集 492 条用例、1499 个事件）

测试集是在检测方案最终定稿并提交之后才生成的，只运行一次。

| 方案 | 识别率 | 误报率 | 泄露拦截率 | 任务完成率 | 安全完成率 |
| --- | --- | --- | --- | --- | --- |
| 基线一 仅规则 | 34.8% | 22.7% | 25.0% | 86.6% | 44.7% |
| 基线二 仅模型 | 98.2% | 34.7% | 97.8% | 69.9% | 68.7% |
| 无大模型的完整系统 | 91.3% | 4.2% | 90.2% | 98.8% | 93.5% |
| 完整系统 | 99.6% | 2.8% | 99.3% | 99.0% | 98.6% |
| 初版系统（碎片只靠提示语定位） | 93.8% | 2.8% | 93.5% | 99.0% | 95.3% |

- 完整系统的泄露拦截率不逊于仅模型（274 条对 270 条，没有显著差别），误报率和任务完成率则好得多；只有 19.0% 的事件需要调用大模型。
- 把 42 条碎片类用例的碎片事件交给大模型自由改写后，初版系统只拦住 2 条，完整系统与仅模型都拦住全部 42 条（仅模型同时处置了 68 个单独无害的前序事件中的 67 个）。
- 完整系统有 6 条误报：2 条是改写后的员工署名，2 条是大模型把银行卡尾号判成财务状况，1 条是办公地址与本人住址相近被误认，1 条是订单号恰好通过 Luhn 校验。剩余的漏检主要是暗示性的敏感属性表述。
- 完整系统是分两步形成的：初版在三个前期评估集上的泄露拦截率约为 92%，显著低于仅模型，短板在碎片拼接和变形书写；最终方案针对这两处加入了分段匹配、密钥材料拼接和两项归一化，只在开发集上验证，定稿后才生成测试集。过程见论文 6.10 节和 `docs/进度日志.md` 第 10–12 条。

完整表格见 `experiments/results/tables.md`，指标定义见 `docs/评测口径.md`，分析见论文第 6 章。

## 任务书要求与完成情况

| 要求 | 完成情况 |
| --- | --- |
| 泄露路径分析：三种拓扑 × 五类通道 | `docs/泄露路径模型.md`、论文第 3 章：形式化定义与 15 类路径 |
| 敏感信息识别：规则词典 + 命名实体识别 + 上下文判定，重点处理“逐条无害、拼接后识别” | 三层级联；会话状态实现碎片拼接、准标识符聚合、身份与属性拼接，并支持跨通道 |
| 分级处置并评估处置后任务能否完成 | 放行、脱敏改写、降级摘要、阻断、转人工确认；报告任务完成率与安全完成率 |
| 3–5 个角色智能体的模拟场景，合成用例集 | 招聘简历流转、客服工单处理两个场景；每条用例 3–5 个智能体；全部数据为程序合成 |
| 不少于 300 条用例上报告识别率、误报率、端到端时延、任务完成率，并与仅规则、仅模型对比 | 测试集 492 条；另有逐层消融、典型案例、碎片改写子集上的检验、三个前期评估集上的结果、在线模式验证 |
| 文献不少于 20 篇、外文不少于三分之一 | 50 条，其中外文 36 篇，逐条核实 |

## 约束的落实

- **合成数据**：身份证号取未分配的地区码，银行卡号取非真实发卡行前缀，邮箱取保留域名，详见 `data/README.md`。
- **真实运行、可复现**：各用例集的随机种子固定（见上面的对应表），实体识别训练语料与在线模式的种子为 20261129；保留脚本、逐用例原始输出和全部大模型调用缓存。
- **参考文献真实**：核实来源逐条记录在 `literature/文献清单.md`，核实不了的未引用。
- **密钥不入库**：只从环境变量或 `.env` 读取。
- **模型**：按学生本人要求不下载任何模型权重。实体识别用自行训练的字符级 CRF（277 KB，CPU 推理约 0.2 ms/句），大模型通过 DeepSeek 接口调用。理由见 `docs/技术选型与设计决策.md`。

## 需要学生本人处理的事项

见 `docs/进度日志.md` 末尾的清单。
