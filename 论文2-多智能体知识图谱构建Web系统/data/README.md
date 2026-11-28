# 数据说明

本目录只存放下载脚本、Schema 定义和抽样清单；原始数据集下载到 `data/raw/`（已被 `.gitignore` 忽略，不入库）。

## 获取方式

```bash
python data/download.py            # 下载全部三个数据集并校验 SHA-256
python data/download.py conll04    # 只下载某一个
```

## 数据集来源与许可

| 数据集 | 用途 | 规模（本文使用部分） | 来源 | 许可与使用限制 |
| --- | --- | --- | --- | --- |
| CoNLL04 | 英文句子级实体与关系抽取评测 | 训练 922 / 开发 231 / 测试 288 句；4 类实体、5 类关系 | 原始语料：Roth 和 Yih（2004）；本文使用 SpERT 作者（Eberts 和 Ulges，2020）整理并公开的 JSON 版本 `https://lavis.cs.hs-rm.de/storage/spert/public/datasets/conll04/` | 发布页未附明确的许可文本，学术界长期作为公开基准使用。本仓库不再分发数据，仅提供下载脚本 |
| DuIE 2.0 | 中文句子级关系（SPO 三元组）抽取评测 | 开发集 20 674 句，48 种关系；测试集无公开标注，故从开发集抽样评测 | 百度"千言"数据集官方下载地址 `https://dataset-bj.cdn.bcebos.com/qianyan/DuIE_2_0.zip` | 压缩包内附《参赛者协议》：仅限非商业的科研或教学用途，不得再分发，发表成果时需注明数据来源。本仓库不包含 DuIE 的原句，实验原始输出只记录样本在开发集中的行号；但模型输出中含有它从原句摘录的实体名、三元组和简短的证据片段 |
| Re-DocRED | 英文文档级实体归并（知识融合）与关系抽取评测 | 开发集 500 篇文档；实体以共指簇标注 | Tan 等（2022）对 DocRED（Yao 等，2019）的修订版，`https://github.com/tonytan48/Re-DocRED` | MIT License（DocRED 原始数据同为 MIT） |

使用这些数据集的论文须引用其原始文献，见 `literature/README.md` 中"数据集"一类。

## 目录内容

- `download.py`：下载并校验数据。
- `schemas/`：各数据集及系统内置的图谱 Schema（实体类型、关系类型及头尾实体类型约束）。
- `splits/`：评测抽样清单（随机种子与被抽中的样本编号），保证实验可复现。
- `samples/`：系统演示用的示例文本（自行撰写或取自公有领域 / 开放许可文本，文件内注明出处）。
