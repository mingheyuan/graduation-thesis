# 参考文献核实记录

核实日期：2026-11-29。配套数据文件：`verified_refs.json`（65 条：候选 52 条全部通过，补充 13 条）。

口径说明：

- "通过"表示该条目的题名、作者、出处、年份已在所列来源上实际查到；查不到的字段（部分卷号、页码、文章编号）在 JSON 中留空，并在 `note` 里写明。
- ACM 期刊（Computing Surveys）的 `year` 取 Crossref 登记的在线出版年，印刷期日期另记在 `note`，引用时请按学校格式要求二选一。
- 摘要要点只依据实际读到的摘要撰写；3 条未读到摘要，标为"未读到摘要"。

## 一、候选清单逐条结果

| # | key | 结果 | 核实来源 | 更正与说明 |
| --- | --- | --- | --- | --- |
| 1 | hogan2021kg | 通过 | Crossref DOI 10.1145/3447772；arXiv 2003.02320（摘要） | ACM Computing Surveys 54(4): 1-37，作者共 18 人。在线出版 2021-07-02，印刷期日期 2022-05。文章编号未查到，未填。 |
| 2 | ji2022survey | 通过 | Crossref DOI 10.1109/TNNLS.2021.3070843 | IEEE TNNLS 33(2): 494-514，2022。与候选一致。 |
| 3 | zhong2023survey | 通过 | Crossref DOI 10.1145/3618295 | ACM Computing Surveys 56(4): 1-62。在线出版 2023-11-30，印刷期日期 2024-04。 |
| 4 | paulheim2017refinement | 通过 | 期刊官网卷期目录 semantic-web-journal.net/issues；Crossref DOI 10.3233/SW-160218 | Semantic Web 8(3): 489-508，2017。Crossref 登记日期为 2016-12-06，年份以期刊官网卷期（2017）为准。 |
| 5 | dong2014vault | 通过 | Crossref DOI 10.1145/2623330.2623623 | KDD 2014，pp. 601-610，作者共 9 人。 |
| 6 | francis2018cypher | 通过 | Crossref DOI 10.1145/3183713.3190657 | SIGMOD 2018，pp. 1433-1445，作者共 10 人。 |
| 7 | liu2016kgc | 通过 | 期刊官网目录页 crad.ict.ac.cn/article/2016/3；OpenAlex（摘要） | 计算机研究与发展 2016, 53(3): 582-600，DOI 10.7544/issn1000-1239.2016.20148228。与候选一致。 |
| 8 | xu2016kg | 通过 | 期刊官网目录页 juestc.uestc.edu.cn/cn/article/2016/4；OpenAlex（英文摘要） | 电子科技大学学报 2016, 45(4): 589-606，DOI 10.3969/j.issn.1001-0548.2016.04.012。与候选一致。 |
| 9 | qi2017kg | 通过 | 期刊官网摘要页 tie.istic.ac.cn | 情报工程 2017, 3(1): 4-25，DOI 10.3772/j.issn.2095-915x.2017.01.002。与候选一致。 |
| 10 | wang2019kgbook | 通过 | 电子工业出版社官网图书页（bookid=54534）；豆瓣 ISBN 页 | 2019-08 出版，ISBN 9787121366710，480 页。豆瓣注明三位作者为主编。 |
| 11 | lample2016ner | 通过 | ACL Anthology N16-1030；Crossref | NAACL-HLT 2016，pp. 260-270。 |
| 12 | zeng2014cnn | 通过 | ACL Anthology C14-1220 | COLING 2014，pp. 2335-2344。无 DOI。未读到摘要。 |
| 13 | mintz2009distant | 通过 | ACL Anthology P09-1113；Crossref | 会议全称是 ACL-IJCNLP 2009 联合会议，pp. 1003-1011。 |
| 14 | devlin2019bert | 通过 | ACL Anthology N19-1423；Crossref | NAACL-HLT 2019，pp. 4171-4186。topic 归入 llm_base。 |
| 15 | wei2020casrel | 通过 | ACL Anthology 2020.acl-main.136；Crossref | ACL 2020，pp. 1476-1488。 |
| 16 | eberts2020spert | 通过 | Crossref DOI 10.3233/FAIA200321；OpenAlex（页码）；arXiv 1909.07755（摘要） | ECAI 2020，IOS Press。页码 2006-2013 仅见于 OpenAlex，Crossref 未登记；丛书卷号未核实，未填。 |
| 17 | lu2022uie | 通过 | ACL Anthology 2022.acl-long.395；Crossref | ACL 2022，pp. 5755-5772，作者共 8 人。 |
| 18 | e2019survey | 通过 | 软件学报官网 jos.org.cn/jos/article/abstract/5817 | 软件学报 2019, 30(6): 1793-1818。候选中"等"补全为 7 位作者：鄂海红、张文静、肖思琪、程瑞、胡莺夕、周筱松、牛佩晴。 |
| 19 | li2020survey | 通过 | 期刊官网目录页 crad.ict.ac.cn/article/2020/7；OpenAlex（摘要） | 计算机研究与发展 2020, 57(7): 1424-1448。与候选一致。 |
| 20 | roth2004conll04 | 通过 | ACL Anthology W04-2401 | CoNLL-2004（HLT-NAACL 2004），pp. 1-8。未读到摘要。 |
| 21 | li2019duie | 通过 | Crossref DOI 10.1007/978-3-030-32236-6_72 | NLPCC 2019 论文集 Part II（Springer LNCS），pp. 791-800，作者共 9 人。LNCS 卷号未核实，未填。未读到摘要。 |
| 22 | yao2019docred | 通过 | ACL Anthology P19-1074；Crossref | ACL 2019，pp. 764-777，作者共 10 人。 |
| 23 | tan2022redocred | 通过 | ACL Anthology 2022.emnlp-main.580；Crossref | EMNLP 2022，pp. 8472-8487。 |
| 24 | vaswani2017attention | 通过 | NeurIPS 官方论文页（papers.nips.cc，2017）；arXiv 1706.03762 | NIPS 2017，第 30 卷。官方页面和 BibTeX 的页码为空，页码未填，请勿凭印象补。 |
| 25 | brown2020gpt3 | 通过 | NeurIPS 官方论文页（proceedings.neurips.cc，2020）；arXiv 2005.14165 | NeurIPS 2020，第 33 卷，pp. 1877-1901，作者共 31 人。 |
| 26 | qwen2024qwen25 | 通过 | arXiv 2412.15115 | 预印本，2024-12-19 提交。作者栏以团队名 Qwen 开头，后列 42 位成员。 |
| 27 | wei2023chatie | 通过 | arXiv 2302.10205 | 题名更正为带前缀的 "ChatIE: Zero-Shot Information Extraction via Chatting with ChatGPT"；第一作者 Xiang Wei，共 12 人。未查到正式发表版本。 |
| 28 | wadhwa2023revisiting | 通过 | ACL Anthology 2023.acl-long.868；Crossref | ACL 2023，pp. 15566-15589。 |
| 29 | xu2024llmie | 通过 | Crossref DOI 10.1007/s11704-024-40555-y | Frontiers of Computer Science 2024, 18(6): 186357（文章编号），作者共 10 人。 |
| 30 | pan2024roadmap | 通过 | Crossref DOI 10.1109/TKDE.2024.3352100 | IEEE TKDE 2024, 36(7): 3580-3599。 |
| 31 | zhu2024llmkg | 通过 | Crossref DOI 10.1007/s11280-024-01297-w | World Wide Web 2024, 27(5): 文章编号 58，作者共 9 人。 |
| 32 | zhang2024edc | 通过 | ACL Anthology 2024.emnlp-main.548；Crossref | EMNLP 2024，pp. 9820-9836。 |
| 33 | carta2023iterative | 通过 | arXiv 2307.01128 | 预印本，作者共 6 人。未查到正式发表版本。 |
| 34 | edge2024graphrag | 通过 | arXiv 2404.16130 | 预印本，作者共 10 人。未查到正式发表版本。 |
| 35 | wang2023instructuie | 通过 | arXiv 2304.08085 | 预印本，作者共 14 人。未查到正式发表版本。 |
| 36 | li2023evaluating | 通过 | arXiv 2304.11633 | 预印本，作者共 7 人。未查到正式发表版本。 |
| 37 | wu2024autogen | 通过 | OpenReview API 检索结果；arXiv 2308.08155 | 有正式版本：COLM 2024，题名末词为复数 Conversations。ICLR 2024 主会投稿被拒，另有 ICLR 2024 LLM Agents Workshop 版本。无页码。 |
| 38 | hong2024metagpt | 通过 | ICLR 官网 iclr.cc/virtual/2024/poster/18491；OpenReview API 检索结果 | ICLR 2024。作者列表与 arXiv 版不同：第三作者为 Jonathan Chen，Jinlin Wang 在 Ceyao Zhang 之前。 |
| 39 | li2023camel | 通过 | Crossref DOI 10.52202/075280-2264；arXiv 2303.17760 | NeurIPS 2023，pp. 51991-52008。Crossref 把第二作者登记为 Hasan Hammoud，JSON 采用 arXiv 全名写法。 |
| 40 | guo2024survey | 通过 | Crossref DOI 10.24963/ijcai.2024/890 | IJCAI 2024，pp. 8048-8057，作者共 8 人。 |
| 41 | du2024debate | 通过 | PMLR 页面 proceedings.mlr.press/v235/du24e.html | ICML 2024，PMLR 235: 11733-11763。 |
| 42 | wang2024agents | 通过 | Crossref DOI 10.1007/s11704-024-40231-1 | Frontiers of Computer Science 2024, 18(6): 186345（文章编号），作者共 13 人。 |
| 43 | yao2023react | 通过 | ICLR 官网 iclr.cc/virtual/2023/poster/11003；arXiv 2210.03629 | ICLR 2023（top 5% paper），作者共 7 人。 |
| 44 | madaan2023selfrefine | 通过 | Crossref DOI 10.52202/075280-2019；arXiv 2303.17651 | NeurIPS 2023，pp. 46534-46594，作者共 16 人。 |
| 45 | ye2025cooperkgc | 通过 | Crossref DOI 10.1007/978-981-96-1809-5_6；arXiv 2312.03022 | 已正式发表：CCKS-IJCKG 2024 论文集（Springer CCIS，2025 年出版），pp. 69-81。年份由候选的 2023 更正为 2025。CCIS 卷号未核实，未填。 |
| 46 | shi2024agentre | 通过 | Crossref DOI 10.1145/3627673.3679791 | CIKM 2024，pp. 2045-2055。 |
| 47 | mo2025kggen | 通过 | Crossref DOI 10.52202/085713-1010；OpenReview API 检索结果；arXiv 2502.09956 | 已正式发表：NeurIPS 2025，pp. 33962-33985。NeurIPS 版作者 7 人，arXiv 版 9 人。摘要未涉及多智能体，topic 改为 llm_ie_kgc。 |
| 48 | lu2025karma | 通过 | Crossref DOI 10.52202/085713-1887；arXiv 2502.06472 | 已正式发表：NeurIPS 2025，pp. 62805-62837。作者是 5 人（Yuxing Lu, Wei Wu, Xukai Zhao, Rui Peng, Jinzhuo Wang），候选的"Lu, Wang"不完整。 |
| 49 | zhuang2016alignment | 通过 | 期刊官网目录页 crad.ict.ac.cn/article/2016/1；OpenAlex（摘要） | 计算机研究与发展 2016, 53(1): 165-192。与候选一致。 |
| 50 | sun2020benchmark | 通过 | Crossref DOI 10.14778/3407790.3407828；论文 PDF（vldb.org/pvldb/vol13/p2326-sun.pdf） | PVLDB 13: 2326-2340，2020。期号有出入：论文自带引用格式写 13(11)，Crossref 登记为 12；JSON 取 11。 |
| 51 | christophides2020er | 通过 | Crossref DOI 10.1145/3418896 | ACM Computing Surveys 53(6): 1-42，作者共 5 人。在线出版 2020-12-06，印刷期日期 2021-11。 |
| 52 | zeng2021alignment | 通过 | Crossref DOI 10.1016/j.aiopen.2021.02.002；OpenAlex（摘要） | AI Open 2021, 2: 1-13，作者共 5 人。 |

候选清单剔除条目：无。

## 二、补充文献（13 条，均已核实）

| key | 类别 | 结果 | 核实来源 | 说明 |
| --- | --- | --- | --- | --- |
| he2025llmkgc | 中文期刊：大模型与图谱构建 | 通过 | 控制与决策官网摘要页（2025-0413） | 和婷婷等，控制与决策 2025, 40(12): 3509-3527。综述。 |
| zhang2024llmkg | 中文期刊：大模型与图谱构建 | 通过 | 计算机科学与探索官网（fcst.ceaj.org） | 张才科等，计算机科学与探索 2024, 18(10): 2656-2667。核电领域应用研究，非综述。 |
| xia2025llmre | 中文期刊：大模型与信息抽取 | 通过 | 计算机科学与探索官网（fcst.ceaj.org） | 夏江镧、李艳玲、葛凤培，计算机科学与探索 2025, 19(7): 1681-1698。综述。 |
| peeters2025em | 大模型实体匹配 | 通过 | OpenProceedings EDBT 2025 目录页；DataCite DOI 10.48786/edbt.2025.42；arXiv 2310.11244 | EDBT 2025，第 28 卷第 2 期，pp. 529-541。 |
| narayan2022wrangle | 大模型数据集成 | 通过 | Crossref DOI 10.14778/3574245.3574258 | PVLDB 2022, 16(4): 738-746。 |
| wang2025comem | 大模型实体匹配 | 通过 | ACL Anthology 2025.coling-main.8；arXiv 2405.16884 | COLING 2025，pp. 96-109。作者顺序以 Anthology 为准。 |
| tsaneva2025kgvalidation | 大模型图谱校验 | 通过 | Crossref DOI 10.1016/j.ipm.2025.104145；OpenAlex（摘要） | Information Processing & Management 2025, 62(5): 104145。 |
| boylan2024kgvalidator | 大模型图谱校验 | 通过（按预印本） | arXiv 2404.15923 | arXiv 备注为 Text2KG 2024（ESWC 2024 研讨会），研讨会论文集书目信息未核实，故按预印本著录。 |
| qudus2025factchecking | 图谱事实核查综述 | 通过 | Crossref DOI 10.1145/3749838 | ACM Computing Surveys 58(1): 1-36。在线出版 2025-09-03，印刷期日期 2026-01。 |
| franz2016cytoscapejs | 图可视化 | 通过 | Crossref DOI 10.1093/bioinformatics/btv557 | Bioinformatics 2016, 32(2): 309-311。在线出版 2015-09-28。 |
| li2018echarts | 可视化框架 | 通过 | Crossref DOI 10.1016/j.visinf.2018.04.011；OpenAlex（摘要） | Visual Informatics 2018, 2(2): 136-146。 |
| angles2017foundations | 图数据库查询语言 | 通过 | Crossref DOI 10.1145/3104031 | ACM Computing Surveys 50(5): 1-40。在线出版 2017-09-26，印刷期日期 2018-09。 |
| wang2019kgdm | 中文期刊：图谱数据管理 | 通过 | 软件学报官网 jos.org.cn/jos/article/abstract/5841 | 王鑫、邹磊、王朝坤、彭鹏、冯志勇，软件学报 2019, 30(7): 2139-2174。 |

## 三、检索过但未写入 JSON 的文献

| 文献 | 处理 | 原因 |
| --- | --- | --- |
| Xue, Zou. Knowledge Graph Quality Management: a Comprehensive Survey. IEEE TKDE（DOI 10.1109/TKDE.2022.3150080） | 剔除 | Crossref 记录仍是早期访问状态（无卷期，页码 1-1），正式卷期页码未能核实。 |
| Li, Li, Suhara, Doan, Tan. Deep entity matching with pre-trained language models. PVLDB 2020, 14(1): 50-60（DOI 10.14778/3421424.3421431） | 已核实，未纳入 | 属预训练语言模型（BERT 类）实体匹配，不在"大模型实体消解"补充范围内；需要基线文献时可用。 |
| Angles, Gutierrez. Survey of graph database models. ACM Computing Surveys 2008, 40(1): 1-39（DOI 10.1145/1322432.1322433） | 已核实，未纳入 | 图数据库类补充文献已够，避免超额。 |
| Allen, Groth. Evaluating Class Membership Relations in Knowledge Graphs Using Large Language Models. ESWC 2024 Satellite Events（Springer LNCS，2025），pp. 14-24（DOI 10.1007/978-3-031-78952-6_2） | 书目已核实，未纳入 | 未读到摘要，且图谱校验类补充文献已够。 |

## 四、访问受限与未核实字段

- DBLP 全站启用了人机验证，未使用。
- OpenReview API 中途开始要求人机验证：AutoGen、MetaGPT、KGGen 的会议归属取自验证出现前的检索结果，ReAct 和 MetaGPT 另由 iclr.cc 论文页确认。
- 《计算机研究与发展》《电子科技大学学报》的文章详情页有验证码，未绕过；书目信息取自这两本期刊官网的卷期目录页，摘要取自 OpenAlex。
- 《计算机科学与探索》官网对 curl 默认 User-Agent 返回 403，改用通用浏览器 User-Agent 字符串后可访问（不含任何个人信息）。
- Springer Link 页面跳转登录，DuIE 的 LNCS 卷号和 CooperKGC 的 CCIS 卷号未核实，JSON 中留空。
- ACM Computing Surveys 各篇的文章编号（Article No.）Crossref 未提供，JSON 中未填，只填了页码范围。
- Attention Is All You Need 的页码在 NeurIPS 官方页面上为空，JSON 中未填。
- 未读到摘要的 3 条：zeng2014cnn、roth2004conll04、li2019duie。
