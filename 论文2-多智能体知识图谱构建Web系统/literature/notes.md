# 文献笔记

要点依据各文献的摘要整理；标注「未读到摘要」的条目只核实了书目信息。

## 知识图谱综述与基础

**[1] Knowledge Graphs**（Aidan Hogan, Eva Blomqvist, Michael Cochez et al.，2021）

对知识图谱作全面导论：比较各类图数据模型以及用于查询和校验知识图谱的语言，说明如何结合演绎与归纳技术来表示和抽取知识。文末给出知识图谱的高层次未来研究方向。

**[2] A Survey on Knowledge Graphs: Representation, Acquisition, and Applications**（Shaoxiong Ji, Shirui Pan, Erik Cambria et al.，2022）

从知识图谱表示学习、知识获取与补全、时序知识图谱、知识感知应用四个方面综述知识图谱研究，并提出全视角的分类体系。其中知识图谱嵌入按表示空间、打分函数、编码模型和辅助信息四个角度组织。

**[3] A Comprehensive Survey on Automatic Knowledge Graph Construction**（Lingfeng Zhong, Jia Wu, Qian Li et al.，2023）

系统综述 300 余种知识图谱自动构建方法，将构建过程划分为知识获取、知识精炼和知识演化三个步骤。对知识获取环节（细粒度实体及其概念链接等）作了详细回顾。

**[4] 知识图谱构建技术综述**（刘峤、李杨、段宏 等，2016）

从知识图谱的定义和技术架构出发，自底向上解析构建知识图谱的关键技术，按知识素材的抽象程度划分为信息抽取层、知识融合层和知识加工层。分层说明各关键技术的研究现状，并总结知识图谱构建面临的重大挑战和关键问题。

**[5] 知识图谱技术综述**（徐增林、盛泳潘、贺丽荣 等，2016）

先研究知识图谱的定义与体系架构，再综述知识抽取、知识表示、知识融合和知识推理等方面的进展及典型应用。最后总结知识图谱面临的挑战。（依据 OpenAlex 收录的英文摘要）

**[6] 知识图谱研究进展**（漆桂林、高桓、吴天星，2017）

回顾知识图谱的历史并探讨其研究意义，介绍知识图谱构建的关键技术，包括实体关系识别、知识融合、实体链接和知识推理等。随后介绍现有开放知识图谱数据集，并给出知识图谱在情报分析中的应用案例。

**[7] 知识图谱：方法、实践与应用**（王昊奋、漆桂林、陈华钧，2019）

（图书无摘要，依据出版社内容简介）系统介绍知识图谱涉及的关键技术，如知识建模、关系抽取、图存储、自动推理、图谱表示学习、语义搜索、知识问答和图挖掘分析等，并尝试把学术前沿与实战结合。

## 信息抽取（传统与深度学习方法）

**[8] Neural Architectures for Named Entity Recognition**（Guillaume Lample, Miguel Ballesteros, Sandeep Subramanian et al.，2016）

提出两种命名实体识别神经网络结构：一种基于双向 LSTM 与条件随机场，另一种采用受移进-归约解析器启发的基于转移的方法来构造并标注片段。模型结合字符级词表示与无监督词表示，在四种语言上取得当时最优结果，且不依赖语言特定的知识或资源。

**[9] Relation Classification via Convolutional Deep Neural Network**（Daojian Zeng, Kang Liu, Siwei Lai et al.，2014）

未读到摘要

**[10] Distant supervision for relation extraction without labeled data**（Mike Mintz, Steven Bills, Rion Snow et al.，2009）

研究一种不需要人工标注语料的关系抽取范式：用 Freebase 提供远程监督，对出现在某个 Freebase 关系中的实体对，从大规模无标注语料中找出包含它们的全部句子并提取文本特征来训练关系分类器。该方法兼具有监督与无监督信息抽取的优点。

**[11] A Novel Cascade Binary Tagging Framework for Relational Triple Extraction**（Zhepei Wei, Jianlin Su, Yue Wang et al.，2020）

针对同一句子中多个关系三元组共享实体的重叠三元组问题，提出级联二元标注框架 CasRel。该框架不把关系当作离散标签，而是建模为把主语映射到宾语的函数，从而自然地处理重叠问题，效果优于此前方法。

**[12] Span-based Joint Entity and Relation Extraction with Transformer Pre-training**（Markus Eberts, Adrian Ulges，2020）

提出基于片段的实体与关系联合抽取注意力模型 SpERT，在 BERT 嵌入上做轻量推理，包含实体识别与过滤以及使用局部化、无标记上下文表示的关系分类。模型用句内强负样本训练，在多个联合抽取数据集上比已有工作最多高 2.6% F1。

**[13] Unified Structure Generation for Universal Information Extraction**（Yaojie Lu, Qing Liu, Dai Dai et al.，2022）

提出统一的文本到结构生成框架 UIE，可对不同信息抽取任务统一建模。它用结构化抽取语言统一编码各种抽取结构，用基于 schema 的提示机制自适应生成目标结构，并通过大规模预训练的文本到结构模型学习通用抽取能力，在 4 类任务、13 个数据集上取得当时最优结果。

**[14] 深度学习实体关系抽取研究综述**（鄂海红、张文静、肖思琪 等，2019）

指出基于深度学习的实体关系抽取在特征提取深度和模型精确度上已逐渐超过传统的基于特征和核函数的方法。围绕有监督和远程监督两个领域，系统总结近年来基于深度学习的实体关系抽取研究进展，并对未来研究方向进行探讨和展望。

**[15] 实体关系抽取方法研究综述**（李冬梅、张扬、李东远 等，2020）

阐述实体关系抽取的发展历史，介绍常用的中英文关系抽取工具和评价体系。从早期传统方法、基于传统机器学习、基于深度学习和面向开放领域四个方面介绍关系抽取方法并作对比分析，最后展望未来研究重点和发展趋势。

## 数据集

**[16] A Linear Programming Formulation for Global Inference in Natural Language Tasks**（Dan Roth, Wen-tau Yih，2004）

未读到摘要

**[17] DuIE: A Large-Scale Chinese Dataset for Information Extraction**（Shuangjie Li, Wei He, Yabing Shi et al.，2019）

未读到摘要

**[18] DocRED: A Large-Scale Document-Level Relation Extraction Dataset**（Yuan Yao, Deming Ye, Peng Li et al.，2019）

针对已有关系抽取方法多只处理单个实体对的句内关系这一局限，提出由 Wikipedia 和 Wikidata 构建的文档级关系抽取数据集 DocRED。它同时标注命名实体与关系，需要综合文档中多个句子的信息来推断关系，并另外提供大规模远程监督数据。

**[19] Revisiting DocRED - Addressing the False Negative Problem in Relation Extraction**（Qingyu Tan, Lu Xu, Lidong Bing et al.，2022）

指出 DocRED 的标注不完整，漏标（假负例）现象普遍，并分析其成因与影响。作者重新标注了 DocRED 中的 4053 篇文档，把遗漏的关系三元组补回，得到修订数据集 Re-DocRED。

## 大语言模型基础

**[20] BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding**（Jacob Devlin, Ming-Wei Chang, Kenton Lee et al.，2019）

提出语言表示模型 BERT，通过在所有层同时利用左右上下文，从无标注文本中预训练深层双向表示。预训练模型只需增加一个输出层进行微调即可用于问答、语言推理等多种任务，在 11 项自然语言处理任务上取得当时最优结果。

**[21] Attention Is All You Need**（Ashish Vaswani, Noam Shazeer, Niki Parmar et al.，2017）

提出完全基于注意力机制、不使用循环和卷积的网络结构 Transformer。在两项机器翻译任务上质量更优、并行性更好、训练时间显著减少（WMT 2014 英德 28.4 BLEU、英法 41.8 BLEU），并能推广到英语成分句法分析等任务。

**[22] Language Models are Few-Shot Learners**（Tom Brown, Benjamin Mann, Nick Ryder et al.，2020）

表明扩大语言模型规模能显著提升与任务无关的少样本性能。训练了 1750 亿参数的自回归语言模型 GPT-3，不做任何梯度更新或微调，仅通过文本形式给出任务说明和少量示例，就在翻译、问答、完形填空等许多数据集上取得很强的表现。

**[23] Qwen2.5 Technical Report**（Qwen, An Yang, Baosong Yang et al.，2024）

介绍 Qwen2.5 系列大语言模型：预训练数据由 7 万亿 token 扩展到 18 万亿 token，后训练阶段采用超过 100 万样本的监督微调和多阶段强化学习。模型在长文本生成、结构化数据分析和指令遵循方面明显改进，并提供多种尺寸的开放权重模型以及 Qwen2.5-Turbo、Qwen2.5-Plus 等托管模型。

## 基于大模型的信息抽取与图谱构建

**[24] ChatIE: Zero-Shot Information Extraction via Chatting with ChatGPT**（Xiang Wei, Xingyu Cui, Ning Cheng et al.，2023）

把零样本信息抽取转化为多轮问答问题，提出两阶段框架 ChatIE，直接提示 ChatGPT 完成抽取。在实体关系三元组抽取、命名实体识别和事件抽取三类任务、两种语言的六个数据集上评测，效果突出，在部分数据集上甚至超过一些全监督模型。

**[25] Revisiting Relation Extraction in the era of Large Language Models**（Somin Wadhwa, Silvio Amir, Byron Wallace，2023）

把关系抽取作为序列到序列任务，用 GPT-3 和 Flan-T5 large 在不同监督程度下评测，并以人工评估代替精确匹配。结果显示 GPT-3 少样本提示已接近全监督最优水平；Flan-T5 少样本较弱，但用 GPT-3 生成的思维链式解释进行监督微调后可达到最优结果。

**[26] Large language models for generative information extraction: a survey**（Derong Xu, Wei Chen, Wenjun Peng et al.，2024）

系统综述基于生成式范式、用大语言模型完成信息抽取的研究。按信息抽取子任务和技术对已有工作分类，对先进方法做实证分析，总结用大模型做信息抽取的新趋势，并指出值得进一步探索的研究方向。

**[27] Unifying Large Language Models and Knowledge Graphs: A Roadmap**（Shirui Pan, Linhao Luo, Yufei Wang et al.，2024）

指出大语言模型是黑盒、难以准确掌握事实知识，而知识图谱显式存储事实却难以构建和演化，两者互补。文章给出统一二者的前瞻性路线图，包含知识图谱增强大模型、大模型增强知识图谱等框架。

**[28] LLMs for knowledge graph construction and reasoning: recent capabilities and future opportunities**（Yuqi Zhu, Xiaohan Wang, Jing Chen et al.，2024）

在 8 个数据集上就实体与关系抽取、事件抽取、链接预测和问答四类任务定量与定性评估大语言模型的知识图谱构建与推理能力。结论是以 GPT-4 为代表的大模型更适合作推理助手而非少样本信息抽取器；文中还提出虚拟知识抽取任务与 VINE 数据集，以及基于多智能体的图谱构建与推理方法 AutoKG。

**[29] Extract, Define, Canonicalize: An LLM-based Framework for Knowledge Graph Construction**（Bowen Zhang, Harold Soh，2024）

针对已有方法必须把图谱 schema 写入提示、大型 schema 容易超出上下文窗口的问题，提出三阶段框架 EDC：先做开放信息抽取，再定义 schema，最后做事后规范化。该框架既适用于有预定义 schema 的场景，也能在没有 schema 时自动构建 schema 并自行规范化。

**[30] Iterative Zero-Shot LLM Prompting for Knowledge Graph Construction**（Salvatore Carta, Alessandro Giuliani, Leonardo Piano et al.，2023）

提出利用 GPT-3.5 等生成式大语言模型的知识图谱生成方法，以流水线形式在图谱生成的主要阶段采用迭代式零样本、不依赖外部知识的策略。其核心是迭代地提示大模型抽取最终图谱的相关组成部分，以降低人工和领域专家成本。

**[31] From Local to Global: A Graph RAG Approach to Query-Focused Summarization**（Darren Edge, Ha Trinh, Newman Cheng et al.，2024）

指出普通 RAG 难以回答面向整个语料库的全局性问题，提出基于图的 GraphRAG。它用大模型分两步建立图索引：先从源文档抽取实体知识图谱，再为紧密相关的实体社区预生成摘要；回答时先由各社区摘要生成部分回答，再汇总成最终回答。

**[32] InstructUIE: Multi-task Instruction Tuning for Unified Information Extraction**（Xiao Wang, Weikang Zhou, Can Zu et al.，2023）

指出现有大模型在信息抽取上仍有困难（如 gpt-3.5-turbo 在 OntoNotes 上 F1 仅 18.22），提出基于指令微调的统一信息抽取框架 InstructUIE，并构建含 32 个数据集的基准 IE INSTRUCTIONS。该方法在有监督设置下与 BERT 相当，零样本设置下明显优于此前最优方法和 gpt-3.5。

**[33] Evaluating ChatGPT's Information Extraction Capabilities: An Assessment of Performance, Explainability, Calibration, and Faithfulness**（Bo Li, Gexiang Fang, Yang Yang et al.，2023）

用 7 个细粒度信息抽取任务，从性能、可解释性、校准度和忠实度四方面评估 ChatGPT。发现它在标准抽取设置下表现较差，但在开放抽取设置下经人工评估表现出色，能给出高质量的解释，却存在预测过度自信、校准度低的问题。

**[34] KGGen: Extracting Knowledge Graphs from Plain Text with Language Models**（Belinda Mo, Kyssen Yu, Joshua Kazdan et al.，2025）

针对知识图谱数据稀缺、自动抽取图谱质量不高的问题，提出用语言模型从纯文本生成高质量图谱的工具 KGGen（Python 库 kg-gen）。它对相关实体做聚类以降低抽取图谱的稀疏性，并发布了评测抽取器能否从纯文本产出有用图谱的基准 MINE。（依据 arXiv 摘要）

**[35] 大语言模型时代下的知识图谱构建综述**（和婷婷、张强、郑冠彧 等，2025）

综述大语言模型在知识图谱构建中的研究进展：先介绍知识图谱与大模型的基本概念及两者融合的通用计算框架，再围绕知识图谱生命周期分析大模型在知识抽取、知识融合和知识推理三个关键环节的进展与挑战。随后从知识问答和检索增强生成系统剖析应用成效，并展望发展趋势。

**[36] 基于大语言模型的知识图谱构建及应用研究**（张才科、李小龙、郑胜 等，2024）

面向核电分布式控制系统（DCS）运维数据，提出分步提示策略的大语言模型知识抽取方法并构建 DCS 运维知识图谱，再结合大模型和二次意图识别方法基于图谱开展智能问答。实例研究中模型总体精确率、召回率和 F1 值分别为 91.24%、85.85% 和 88.43%。

**[37] 基于大语言模型的实体关系抽取综述**（夏江镧、李艳玲、葛凤培，2025）

综述实体关系抽取方法，按所用方法和模型的演变划分为两大类，回顾发展历程并分析各类模型的优缺点，重点探讨基于大语言模型的方法在该任务上的优势。文中还整理了主流数据集特点和常用评价指标，分析现存挑战并展望未来方向。

## 多智能体与智能体反思

**[38] AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversations**（Qingyun Wu, Gagan Bansal, Jieyu Zhang et al.，2024）

AutoGen 是一个开源框架，让开发者通过多个可相互对话的智能体构建大模型应用。智能体可定制、可对话，可组合使用大模型、人类输入和工具，对话模式可用自然语言或代码编程；在数学、编程、问答、运筹、在线决策等领域的示例应用中验证了有效性。（依据 arXiv 摘要）

**[39] MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework**（Sirui Hong, Mingchen Zhuge, Jonathan Chen et al.，2024）

针对简单串联大模型造成的级联幻觉与逻辑不一致，提出元编程框架 MetaGPT，把人类的标准作业流程（SOP）编码进提示序列。它按流水线方式给不同智能体分配角色，把复杂任务分解为子任务，在协作式软件工程基准上生成的方案比以往基于聊天的多智能体系统更连贯。

**[40] CAMEL: Communicative Agents for "Mind" Exploration of Large Language Model Society**（Guohao Li, Hasan Abed Al Kader Hammoud, Hani Itani et al.，2023）

探索让交流式智能体自主合作的可扩展技术，提出名为角色扮演（role-playing）的智能体框架，用 inception prompting 引导聊天智能体完成任务并与人类意图保持一致。该框架还可生成对话数据，用于研究智能体社会的行为与能力。

**[41] Large Language Model based Multi-Agents: A Survey of Progress and Challenges**（Taicheng Guo, Xiuying Chen, Yaqi Wang et al.，2024）

综述基于大语言模型的多智能体系统，讨论其关键方面与挑战：这类系统运行或模拟的领域与环境、智能体的画像与通信方式、智能体能力增长的机制。文中还汇总了常用数据集和基准。

**[42] Improving Factuality and Reasoning in Language Models through Multiagent Debate**（Yilun Du, Shuang Li, Antonio Torralba et al.，2024）

提出让多个语言模型实例各自给出回答与推理过程，并经过多轮辩论得出共同最终答案的方法。该方法显著提升数学与策略推理能力，提高生成内容的事实正确性、减少幻觉，可直接用于黑盒模型，且各任务使用相同的流程和提示。

**[43] A survey on large language model based autonomous agents**（Lei Wang, Chen Ma, Xueyang Feng et al.，2024）

对基于大语言模型的自主智能体研究作整体性综述。先讨论智能体的构建并提出能涵盖多数已有工作的统一框架，再概述其在社会科学、自然科学和工程领域的应用，并讨论常用的评估策略。

**[44] ReAct: Synergizing Reasoning and Acting in Language Models**（Shunyu Yao, Jeffrey Zhao, Dian Yu et al.，2023）

让大语言模型交替生成推理轨迹和任务相关动作（ReAct）：推理帮助模型制定、跟踪和更新行动计划并处理异常，动作使其能与知识库或环境等外部来源交互获取信息。在问答（HotpotQA）和事实核查（Fever）上，ReAct 通过与 Wikipedia API 交互缓解了思维链推理中的幻觉与错误传播。

**[45] Self-Refine: Iterative Refinement with Self-Feedback**（Aman Madaan, Niket Tandon, Prakhar Gupta et al.，2023）

提出 Self-Refine：先由大模型生成初始输出，再由同一模型对输出给出反馈并据此迭代改进，无需监督数据、额外训练或强化学习。在 7 类任务上，经 Self-Refine 的输出在人工和自动指标上均优于一步生成，任务表现平均绝对提升约 20%。

## 多智能体用于图谱构建与关系抽取

**[46] Beyond Isolation: Multi-agent Synergy for Improving Knowledge Graph Construction**（Hongbin Ye, Honghao Gui, Aijia Zhang et al.，2025）

提出 CooperKGC 框架，改变大语言模型在知识图谱构建中单独作业的常规做法：建立协作处理网络，组建能同时处理实体、关系和事件抽取任务的团队。实验表明，多轮交互中的协作提升了知识选择、纠错和聚合能力。（依据 arXiv 摘要）

**[47] AgentRE: An Agent-Based Framework for Navigating Complex Information Landscapes in Relation Extraction**（Yuchen Shi, Guochao Jiang, Tian Qiu et al.，2024）

针对复杂场景下关系类型多样、句内实体关系模糊的问题，提出基于智能体的关系抽取框架 AgentRE，利用大模型的记忆、检索和反思能力，由三个模块作为工具帮助智能体获取并处理信息。在中英文两个数据集上表现更优，低资源场景尤为明显；其推理轨迹还可用来构建高质量训练数据以微调小模型。

**[48] KARMA: Leveraging Multi-Agent LLMs for Automated Knowledge Graph Enrichment**（Yuxing Lu, Wei Wu, Xukai Zhao et al.，2025）

提出 KARMA 框架，用多智能体大语言模型对非结构化文本做结构化分析来自动扩充知识图谱。九个协作智能体覆盖实体发现、关系抽取、schema 对齐和冲突消解，迭代解析文档、验证抽取的知识并并入已有图谱。在三个领域的 1200 篇 PubMed 文章上识别出最多 38230 个新实体，经大模型验证的正确率为 83.1%，冲突边减少 18.6%。

## 知识融合、实体对齐与实体消解

**[49] Knowledge Vault: A Web-Scale Approach to Probabilistic Knowledge Fusion**（Xin Dong, Evgeniy Gabrilovich, Geremy Heitz et al.，2014）

提出 Web 规模的概率知识库 Knowledge Vault，把从网页内容（文本、表格、页面结构、人工标注）中得到的抽取结果与已有知识库的先验知识相结合。用有监督机器学习方法融合这些不同来源的信息。

**[50] 知识库实体对齐技术综述**（庄严、李国良、冯建华，2016）

综述十几年来可用于知识库实体对齐的技术和算法。先形式化定义实体对齐问题，再从对齐算法、特征匹配技术和分区索引技术三方面总结已有方法，重点从局部和全局两个角度阐述主流的集体对齐算法，并介绍常用评测数据集和未来方向。

**[51] A Benchmarking Study of Embedding-based Entity Alignment for Knowledge Graphs**（Zequn Sun, Qingheng Zhang, Wei Hu et al.，2020）

对基于嵌入的实体对齐作全面实验研究：梳理并分类 23 种方法，提出新的知识图谱采样算法并据此生成一组专用基准数据集。作者开发了包含 12 种代表性方法的开源库并做了广泛评测，以分析各方法的优势与局限。

**[52] An Overview of End-to-End Entity Resolution for Big Data**（Vassilis Christophides, Vasilis Efthymiou, Themis Palpanas et al.，2020）

综述大数据环境下的实体消解（识别指向同一现实实体的不同描述），关注同时面对体量、速度和多样性时的新问题。文章介绍数据库、语义网和机器学习社区提出的基本概念、处理步骤和执行策略，给出端到端的实体消解工作流视图并评述已有方法的优缺点。

**[53] A comprehensive survey of entity alignment for knowledge graphs**（Kaisheng Zeng, Chengjiang Li, Lei Hou et al.，2021）

指出多源知识图谱存在异构性与互补性，需要把不同来源或不同语言的知识融合为统一一致的图谱，而实体对齐是知识融合中最基础的技术。文章调研了最新的知识图谱表示学习与实体对齐方法并加以总结。

**[54] Entity Matching using Large Language Models**（Ralph Peeters, Aaron Steiner, Christian Bizer，2025）

研究用生成式大语言模型替代基于 BERT/RoBERTa 等预训练语言模型的实体匹配器，后者需要大量任务相关训练数据且对分布外实体不够鲁棒。作者在零样本和有训练数据两种场景下评测托管与开源大模型，比较不同提示设计及模型对提示的敏感性，发现不存在单一最优提示，需针对模型与数据集组合调整。

**[55] Can Foundation Models Wrangle Your Data?**（Avanika Narayan, Ines Chami, Laurel Orr et al.，2022）

考察基础模型在数据清洗与集成等经典数据任务上的能力：把五项数据清洗与集成任务转化为提示任务并评测。发现大型基础模型未经专门训练即可泛化并在这些任务上达到最优水平，同时指出私有与领域数据等方面的挑战和机遇。

**[56] Match, Compare, or Select? An Investigation of Large Language Models for Entity Matching**（Tianshu Wang, Xiaoyang Chen, Hongyu Lin et al.，2025）

指出现有基于大模型的实体匹配多采用二元匹配范式，忽略记录关系之间的全局一致性。文章比较匹配、比较、选择三种引入记录交互的策略，并设计组合多种策略与多个大模型的复合框架 ComEM；在 8 个实体消解数据集和 10 个大模型上的实验验证了选择策略及该框架的有效性和成本效益。

## 知识图谱质量校验

**[57] Knowledge graph refinement: A survey of approaches and evaluation methods**（Heiko Paulheim，2017）

指出 DBpedia、YAGO、Freebase 等大规模知识图谱在完备性与正确性之间需要折中。综述了用于补全缺失知识或识别错误信息的各类知识图谱精炼方法及其评估方式。

**[58] Knowledge graph validation by integrating LLMs and human-in-the-loop**（Stefani Tsaneva, Danilo Dessì, Francesco Osborne et al.，2025）

探讨大语言模型在以人为中心的知识图谱校验流程中的作用，提出并评估从全自动校验到专家与 AI 结合的九种方案，并在计算机科学知识图谱 CS-KG 的构建流程中测试。结果显示引入大模型使精确率提高 12% 但召回下降、F1 降低 5%；人在回路与大模型结合的混合方案效果最好，F1 提高 5% 且人工投入很少。

**[59] KGValidator: A Framework for Automatic Validation of Knowledge Graph Construction**（Jack Boylan, Shashank Mangla, Dominic Thorn et al.，2024）

研究用大语言模型自动评估知识图谱补全模型，以替代成本高昂的大规模人工标注。提出用生成模型校验知识图谱时保证一致性与校验的框架，可结合模型内在知识、用户提供的上下文以及能检索外部知识的智能体，对任意图结构数据进行核查。

**[60] Fact Checking Knowledge Graphs - A Survey**（Umair Qudus, Michael Röder, Muhammad Saleem et al.，2025）

系统综述面向知识图谱的自动事实核查（评估图谱中断言的真实性）。介绍近期的事实核查方法、它们用作背景知识的各类来源以及所依赖的特征，并给出未来研究方向。

## 图数据库与可视化

**[61] Cypher: An Evolving Query Language for Property Graphs**（Nadime Francis, Alastair Green, Paolo Guagliardo et al.，2018）

介绍最初作为 Neo4j 图数据库一部分设计实现的属性图查询语言 Cypher，描述由 openCypher 实现者小组管理的首个版本 Cypher 9。给出其核心只读查询特性的形式语义，包括属性图数据模型和 ASCII Art 式图模式匹配机制，并与其他属性图查询语言比较。

**[62] Cytoscape.js: a graph theory library for visualisation and analysis**（Max Franz, Christian T. Lopes, Gerardo Huck et al.，2016）

Cytoscape.js 是开源的 JavaScript 图论库，最常见的用途是作为可视化组件在浏览器中渲染可交互的图。它也能以无界面方式运行，用于在 Node.js 等服务器端做图操作。

**[63] ECharts: A declarative framework for rapid construction of web-based visualization**（Deqing Li, Honghui Mei, Yi Shen et al.，2018）

介绍开源、基于 Web、跨平台的可视化框架 ECharts，目标是易用、内置丰富交互和高性能。其核心是一套声明式可视化设计语言，配合流式架构和基于 HTML5 canvas 的高性能渲染器。（摘要经 OpenAlex 读取）

**[64] Foundations of Modern Query Languages for Graph Databases**（Renzo Angles, Marcelo Arenas, Pablo Barceló et al.，2017）

综述现代图查询语言的基础特性：先讨论边标签图和属性图两种图数据模型，再讨论图模式匹配和导航表达式两类基本查询功能及其语义与复杂度。文中以 SPARQL、Cypher 和 Gremlin 三种语言为例加以说明。

**[65] 知识图谱数据管理研究综述**（王鑫、邹磊、王朝坤 等，2019）

以数据模型的结构和操作要素为主线综述知识图谱数据管理：介绍 RDF 图和属性图两种数据模型及 SPARQL、Cypher、Gremlin、PGQL、G-CORE 五种查询语言，以及基于关系的和原生的图谱存储管理方案。还讨论图模式匹配、导航式和分析型三类查询操作，介绍主流 RDF 三元组库和原生图数据库。
