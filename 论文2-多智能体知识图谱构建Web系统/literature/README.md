# 文献清单

共 65 篇（中文 11 篇，外文 54 篇），每一篇的题名、作者、年份、出处都在 Crossref、ACL Anthology、arXiv 或期刊官网上核实过，核实来源记录在 `verified_refs.json` 的 `verified_via` 字段，核实过程见 `verification_log.md`。

- `verified_refs.json`：完整书目数据（作者全名单、卷期页码、DOI）。
- `notes.md`：按主题分组的阅读笔记。
- `build_readme.py`：由 JSON 重新生成本文件和笔记。
- `make_bib.py`：由 JSON 生成论文用的 BibTeX 文件 `thesis/refs.bib`。

论文正文实际引用的文献是本清单的子集，见 `thesis/毕业论文.pdf` 的参考文献表。

## 知识图谱综述与基础

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Knowledge Graphs | Aidan Hogan, Eva Blomqvist, Michael Cochez et al. | 2021 | 英 | ACM Computing Surveys, 54(4), pp. 1-37 | [doi](https://doi.org/10.1145/3447772) |
| 2 | A Survey on Knowledge Graphs: Representation, Acquisition, and Applications | Shaoxiong Ji, Shirui Pan, Erik Cambria et al. | 2022 | 英 | IEEE Transactions on Neural Networks and Learning Systems, 33(2), pp. 494-514 | [doi](https://doi.org/10.1109/TNNLS.2021.3070843) |
| 3 | A Comprehensive Survey on Automatic Knowledge Graph Construction | Lingfeng Zhong, Jia Wu, Qian Li et al. | 2023 | 英 | ACM Computing Surveys, 56(4), pp. 1-62 | [doi](https://doi.org/10.1145/3618295) |
| 4 | 知识图谱构建技术综述 | 刘峤、李杨、段宏 等 | 2016 | 中 | 计算机研究与发展, 53(3), pp. 582-600 | [doi](https://doi.org/10.7544/issn1000-1239.2016.20148228) |
| 5 | 知识图谱技术综述 | 徐增林、盛泳潘、贺丽荣 等 | 2016 | 中 | 电子科技大学学报, 45(4), pp. 589-606 | [doi](https://doi.org/10.3969/j.issn.1001-0548.2016.04.012) |
| 6 | 知识图谱研究进展 | 漆桂林、高桓、吴天星 | 2017 | 中 | 情报工程, 3(1), pp. 4-25 | [doi](https://doi.org/10.3772/j.issn.2095-915x.2017.01.002) |
| 7 | 知识图谱：方法、实践与应用 | 王昊奋、漆桂林、陈华钧 | 2019 | 中 | 电子工业出版社 | [link](https://www.phei.com.cn/module/goods/wssd_content.jsp?bookid=54534) |

## 信息抽取（传统与深度学习方法）

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 8 | Neural Architectures for Named Entity Recognition | Guillaume Lample, Miguel Ballesteros, Sandeep Subramanian et al. | 2016 | 英 | Proceedings of the 2016 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, pp. 260-270 | [doi](https://doi.org/10.18653/v1/N16-1030) |
| 9 | Relation Classification via Convolutional Deep Neural Network | Daojian Zeng, Kang Liu, Siwei Lai et al. | 2014 | 英 | Proceedings of COLING 2014, the 25th International Conference on Computational Linguistics: Technical Papers, pp. 2335-2344 | [link](https://aclanthology.org/C14-1220/) |
| 10 | Distant supervision for relation extraction without labeled data | Mike Mintz, Steven Bills, Rion Snow et al. | 2009 | 英 | Proceedings of the Joint Conference of the 47th Annual Meeting of the ACL and the 4th International Joint Conference on Natural Language Processing of the AFNLP, pp. 1003-1011 | [link](https://aclanthology.org/P09-1113/) |
| 11 | A Novel Cascade Binary Tagging Framework for Relational Triple Extraction | Zhepei Wei, Jianlin Su, Yue Wang et al. | 2020 | 英 | Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics, pp. 1476-1488 | [doi](https://doi.org/10.18653/v1/2020.acl-main.136) |
| 12 | Span-based Joint Entity and Relation Extraction with Transformer Pre-training | Markus Eberts, Adrian Ulges | 2020 | 英 | ECAI 2020 (Frontiers in Artificial Intelligence and Applications), pp. 2006-2013 | [doi](https://doi.org/10.3233/FAIA200321) |
| 13 | Unified Structure Generation for Universal Information Extraction | Yaojie Lu, Qing Liu, Dai Dai et al. | 2022 | 英 | Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers), pp. 5755-5772 | [doi](https://doi.org/10.18653/v1/2022.acl-long.395) |
| 14 | 深度学习实体关系抽取研究综述 | 鄂海红、张文静、肖思琪 等 | 2019 | 中 | 软件学报, 30(6), pp. 1793-1818 | [doi](https://doi.org/10.13328/j.cnki.jos.005817) |
| 15 | 实体关系抽取方法研究综述 | 李冬梅、张扬、李东远 等 | 2020 | 中 | 计算机研究与发展, 57(7), pp. 1424-1448 | [doi](https://doi.org/10.7544/issn1000-1239.2020.20190358) |

## 数据集

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 16 | A Linear Programming Formulation for Global Inference in Natural Language Tasks | Dan Roth, Wen-tau Yih | 2004 | 英 | Proceedings of the Eighth Conference on Computational Natural Language Learning (CoNLL-2004) at HLT-NAACL 2004, pp. 1-8 | [link](https://aclanthology.org/W04-2401/) |
| 17 | DuIE: A Large-Scale Chinese Dataset for Information Extraction | Shuangjie Li, Wei He, Yabing Shi et al. | 2019 | 英 | Natural Language Processing and Chinese Computing: 8th CCF International Conference, NLPCC 2019, Proceedings, Part II (Lecture Notes in Computer Science), pp. 791-800 | [doi](https://doi.org/10.1007/978-3-030-32236-6_72) |
| 18 | DocRED: A Large-Scale Document-Level Relation Extraction Dataset | Yuan Yao, Deming Ye, Peng Li et al. | 2019 | 英 | Proceedings of the 57th Annual Meeting of the Association for Computational Linguistics, pp. 764-777 | [doi](https://doi.org/10.18653/v1/P19-1074) |
| 19 | Revisiting DocRED - Addressing the False Negative Problem in Relation Extraction | Qingyu Tan, Lu Xu, Lidong Bing et al. | 2022 | 英 | Proceedings of the 2022 Conference on Empirical Methods in Natural Language Processing, pp. 8472-8487 | [doi](https://doi.org/10.18653/v1/2022.emnlp-main.580) |

## 大语言模型基础

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding | Jacob Devlin, Ming-Wei Chang, Kenton Lee et al. | 2019 | 英 | Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 1 (Long and Short Papers), pp. 4171-4186 | [doi](https://doi.org/10.18653/v1/N19-1423) |
| 21 | Attention Is All You Need | Ashish Vaswani, Noam Shazeer, Niki Parmar et al. | 2017 | 英 | Advances in Neural Information Processing Systems 30 (NIPS 2017), 30 | [arXiv](https://arxiv.org/abs/1706.03762) |
| 22 | Language Models are Few-Shot Learners | Tom Brown, Benjamin Mann, Nick Ryder et al. | 2020 | 英 | Advances in Neural Information Processing Systems 33 (NeurIPS 2020), 33, pp. 1877-1901 | [arXiv](https://arxiv.org/abs/2005.14165) |
| 23 | Qwen2.5 Technical Report | Qwen, An Yang, Baosong Yang et al. | 2024 | 英 | arXiv preprint | [arXiv](https://arxiv.org/abs/2412.15115) |

## 基于大模型的信息抽取与图谱构建

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 24 | ChatIE: Zero-Shot Information Extraction via Chatting with ChatGPT | Xiang Wei, Xingyu Cui, Ning Cheng et al. | 2023 | 英 | arXiv preprint | [arXiv](https://arxiv.org/abs/2302.10205) |
| 25 | Revisiting Relation Extraction in the era of Large Language Models | Somin Wadhwa, Silvio Amir, Byron Wallace | 2023 | 英 | Proceedings of the 61st Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers), pp. 15566-15589 | [doi](https://doi.org/10.18653/v1/2023.acl-long.868) |
| 26 | Large language models for generative information extraction: a survey | Derong Xu, Wei Chen, Wenjun Peng et al. | 2024 | 英 | Frontiers of Computer Science, 18(6), pp. 186357 | [doi](https://doi.org/10.1007/s11704-024-40555-y) |
| 27 | Unifying Large Language Models and Knowledge Graphs: A Roadmap | Shirui Pan, Linhao Luo, Yufei Wang et al. | 2024 | 英 | IEEE Transactions on Knowledge and Data Engineering, 36(7), pp. 3580-3599 | [doi](https://doi.org/10.1109/TKDE.2024.3352100) |
| 28 | LLMs for knowledge graph construction and reasoning: recent capabilities and future opportunities | Yuqi Zhu, Xiaohan Wang, Jing Chen et al. | 2024 | 英 | World Wide Web, 27(5), pp. 58 | [doi](https://doi.org/10.1007/s11280-024-01297-w) |
| 29 | Extract, Define, Canonicalize: An LLM-based Framework for Knowledge Graph Construction | Bowen Zhang, Harold Soh | 2024 | 英 | Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing, pp. 9820-9836 | [doi](https://doi.org/10.18653/v1/2024.emnlp-main.548) |
| 30 | Iterative Zero-Shot LLM Prompting for Knowledge Graph Construction | Salvatore Carta, Alessandro Giuliani, Leonardo Piano et al. | 2023 | 英 | arXiv preprint | [arXiv](https://arxiv.org/abs/2307.01128) |
| 31 | From Local to Global: A Graph RAG Approach to Query-Focused Summarization | Darren Edge, Ha Trinh, Newman Cheng et al. | 2024 | 英 | arXiv preprint | [arXiv](https://arxiv.org/abs/2404.16130) |
| 32 | InstructUIE: Multi-task Instruction Tuning for Unified Information Extraction | Xiao Wang, Weikang Zhou, Can Zu et al. | 2023 | 英 | arXiv preprint | [arXiv](https://arxiv.org/abs/2304.08085) |
| 33 | Evaluating ChatGPT's Information Extraction Capabilities: An Assessment of Performance, Explainability, Calibration, and Faithfulness | Bo Li, Gexiang Fang, Yang Yang et al. | 2023 | 英 | arXiv preprint | [arXiv](https://arxiv.org/abs/2304.11633) |
| 34 | KGGen: Extracting Knowledge Graphs from Plain Text with Language Models | Belinda Mo, Kyssen Yu, Joshua Kazdan et al. | 2025 | 英 | Advances in Neural Information Processing Systems 38 (NeurIPS 2025), 38, pp. 33962-33985 | [doi](https://doi.org/10.52202/085713-1010) |
| 35 | 大语言模型时代下的知识图谱构建综述 | 和婷婷、张强、郑冠彧 等 | 2025 | 中 | 控制与决策, 40(12), pp. 3509-3527 | [doi](https://doi.org/10.13195/j.kzyjc.2025.0413) |
| 36 | 基于大语言模型的知识图谱构建及应用研究 | 张才科、李小龙、郑胜 等 | 2024 | 中 | 计算机科学与探索, 18(10), pp. 2656-2667 | [doi](https://doi.org/10.3778/j.issn.1673-9418.2406013) |
| 37 | 基于大语言模型的实体关系抽取综述 | 夏江镧、李艳玲、葛凤培 | 2025 | 中 | 计算机科学与探索, 19(7), pp. 1681-1698 | [doi](https://doi.org/10.3778/j.issn.1673-9418.2409086) |

## 多智能体与智能体反思

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 38 | AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversations | Qingyun Wu, Gagan Bansal, Jieyu Zhang et al. | 2024 | 英 | Conference on Language Modeling (COLM 2024) | [arXiv](https://arxiv.org/abs/2308.08155) |
| 39 | MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework | Sirui Hong, Mingchen Zhuge, Jonathan Chen et al. | 2024 | 英 | International Conference on Learning Representations (ICLR 2024) | [arXiv](https://arxiv.org/abs/2308.00352) |
| 40 | CAMEL: Communicative Agents for "Mind" Exploration of Large Language Model Society | Guohao Li, Hasan Abed Al Kader Hammoud, Hani Itani et al. | 2023 | 英 | Advances in Neural Information Processing Systems 36 (NeurIPS 2023), 36, pp. 51991-52008 | [doi](https://doi.org/10.52202/075280-2264) |
| 41 | Large Language Model based Multi-Agents: A Survey of Progress and Challenges | Taicheng Guo, Xiuying Chen, Yaqi Wang et al. | 2024 | 英 | Proceedings of the Thirty-Third International Joint Conference on Artificial Intelligence (IJCAI-24), pp. 8048-8057 | [doi](https://doi.org/10.24963/ijcai.2024/890) |
| 42 | Improving Factuality and Reasoning in Language Models through Multiagent Debate | Yilun Du, Shuang Li, Antonio Torralba et al. | 2024 | 英 | International Conference on Machine Learning (ICML 2024), Proceedings of Machine Learning Research, 235, pp. 11733-11763 | [arXiv](https://arxiv.org/abs/2305.14325) |
| 43 | A survey on large language model based autonomous agents | Lei Wang, Chen Ma, Xueyang Feng et al. | 2024 | 英 | Frontiers of Computer Science, 18(6), pp. 186345 | [doi](https://doi.org/10.1007/s11704-024-40231-1) |
| 44 | ReAct: Synergizing Reasoning and Acting in Language Models | Shunyu Yao, Jeffrey Zhao, Dian Yu et al. | 2023 | 英 | International Conference on Learning Representations (ICLR 2023) | [arXiv](https://arxiv.org/abs/2210.03629) |
| 45 | Self-Refine: Iterative Refinement with Self-Feedback | Aman Madaan, Niket Tandon, Prakhar Gupta et al. | 2023 | 英 | Advances in Neural Information Processing Systems 36 (NeurIPS 2023), 36, pp. 46534-46594 | [doi](https://doi.org/10.52202/075280-2019) |

## 多智能体用于图谱构建与关系抽取

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 46 | Beyond Isolation: Multi-agent Synergy for Improving Knowledge Graph Construction | Hongbin Ye, Honghao Gui, Aijia Zhang et al. | 2025 | 英 | China Conference on Knowledge Graph and Semantic Computing and International Joint Conference on Knowledge Graphs: International Joint Conference, CCKS-IJCKG 2024, Proceedings (Communications in Computer and Information Science), pp. 69-81 | [doi](https://doi.org/10.1007/978-981-96-1809-5_6) |
| 47 | AgentRE: An Agent-Based Framework for Navigating Complex Information Landscapes in Relation Extraction | Yuchen Shi, Guochao Jiang, Tian Qiu et al. | 2024 | 英 | Proceedings of the 33rd ACM International Conference on Information and Knowledge Management (CIKM '24), pp. 2045-2055 | [doi](https://doi.org/10.1145/3627673.3679791) |
| 48 | KARMA: Leveraging Multi-Agent LLMs for Automated Knowledge Graph Enrichment | Yuxing Lu, Wei Wu, Xukai Zhao et al. | 2025 | 英 | Advances in Neural Information Processing Systems 38 (NeurIPS 2025), 38, pp. 62805-62837 | [doi](https://doi.org/10.52202/085713-1887) |

## 知识融合、实体对齐与实体消解

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 49 | Knowledge Vault: A Web-Scale Approach to Probabilistic Knowledge Fusion | Xin Dong, Evgeniy Gabrilovich, Geremy Heitz et al. | 2014 | 英 | Proceedings of the 20th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '14), pp. 601-610 | [doi](https://doi.org/10.1145/2623330.2623623) |
| 50 | 知识库实体对齐技术综述 | 庄严、李国良、冯建华 | 2016 | 中 | 计算机研究与发展, 53(1), pp. 165-192 | [doi](https://doi.org/10.7544/issn1000-1239.2016.20150661) |
| 51 | A Benchmarking Study of Embedding-based Entity Alignment for Knowledge Graphs | Zequn Sun, Qingheng Zhang, Wei Hu et al. | 2020 | 英 | Proceedings of the VLDB Endowment, 13(11), pp. 2326-2340 | [doi](https://doi.org/10.14778/3407790.3407828) |
| 52 | An Overview of End-to-End Entity Resolution for Big Data | Vassilis Christophides, Vasilis Efthymiou, Themis Palpanas et al. | 2020 | 英 | ACM Computing Surveys, 53(6), pp. 1-42 | [doi](https://doi.org/10.1145/3418896) |
| 53 | A comprehensive survey of entity alignment for knowledge graphs | Kaisheng Zeng, Chengjiang Li, Lei Hou et al. | 2021 | 英 | AI Open, 2, pp. 1-13 | [doi](https://doi.org/10.1016/j.aiopen.2021.02.002) |
| 54 | Entity Matching using Large Language Models | Ralph Peeters, Aaron Steiner, Christian Bizer | 2025 | 英 | Proceedings of the 28th International Conference on Extending Database Technology (EDBT 2025), 28(2), pp. 529-541 | [doi](https://doi.org/10.48786/edbt.2025.42) |
| 55 | Can Foundation Models Wrangle Your Data? | Avanika Narayan, Ines Chami, Laurel Orr et al. | 2022 | 英 | Proceedings of the VLDB Endowment, 16(4), pp. 738-746 | [doi](https://doi.org/10.14778/3574245.3574258) |
| 56 | Match, Compare, or Select? An Investigation of Large Language Models for Entity Matching | Tianshu Wang, Xiaoyang Chen, Hongyu Lin et al. | 2025 | 英 | Proceedings of the 31st International Conference on Computational Linguistics, pp. 96-109 | [arXiv](https://arxiv.org/abs/2405.16884) |

## 知识图谱质量校验

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 57 | Knowledge graph refinement: A survey of approaches and evaluation methods | Heiko Paulheim | 2017 | 英 | Semantic Web, 8(3), pp. 489-508 | [doi](https://doi.org/10.3233/SW-160218) |
| 58 | Knowledge graph validation by integrating LLMs and human-in-the-loop | Stefani Tsaneva, Danilo Dessì, Francesco Osborne et al. | 2025 | 英 | Information Processing & Management, 62(5), pp. 104145 | [doi](https://doi.org/10.1016/j.ipm.2025.104145) |
| 59 | KGValidator: A Framework for Automatic Validation of Knowledge Graph Construction | Jack Boylan, Shashank Mangla, Dominic Thorn et al. | 2024 | 英 | arXiv preprint | [arXiv](https://arxiv.org/abs/2404.15923) |
| 60 | Fact Checking Knowledge Graphs - A Survey | Umair Qudus, Michael Röder, Muhammad Saleem et al. | 2025 | 英 | ACM Computing Surveys, 58(1), pp. 1-36 | [doi](https://doi.org/10.1145/3749838) |

## 图数据库与可视化

| # | 标题 | 作者 | 年份 | 语言 | 出处 | 链接 |
| --- | --- | --- | --- | --- | --- | --- |
| 61 | Cypher: An Evolving Query Language for Property Graphs | Nadime Francis, Alastair Green, Paolo Guagliardo et al. | 2018 | 英 | Proceedings of the 2018 International Conference on Management of Data (SIGMOD '18), pp. 1433-1445 | [doi](https://doi.org/10.1145/3183713.3190657) |
| 62 | Cytoscape.js: a graph theory library for visualisation and analysis | Max Franz, Christian T. Lopes, Gerardo Huck et al. | 2016 | 英 | Bioinformatics, 32(2), pp. 309-311 | [doi](https://doi.org/10.1093/bioinformatics/btv557) |
| 63 | ECharts: A declarative framework for rapid construction of web-based visualization | Deqing Li, Honghui Mei, Yi Shen et al. | 2018 | 英 | Visual Informatics, 2(2), pp. 136-146 | [doi](https://doi.org/10.1016/j.visinf.2018.04.011) |
| 64 | Foundations of Modern Query Languages for Graph Databases | Renzo Angles, Marcelo Arenas, Pablo Barceló et al. | 2017 | 英 | ACM Computing Surveys, 50(5), pp. 1-40 | [doi](https://doi.org/10.1145/3104031) |
| 65 | 知识图谱数据管理研究综述 | 王鑫、邹磊、王朝坤 等 | 2019 | 中 | 软件学报, 30(7), pp. 2139-2174 | [doi](https://doi.org/10.13328/j.cnki.jos.005841) |
