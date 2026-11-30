# 基于多智能体协同的知识图谱自动构建 Web 系统

方向：知识图谱 / Web 系统　｜　类型：毕业设计　｜　语言：中文

## 研究内容（来自任务书）
利用大语言模型，设计并实现多智能体协同的知识图谱自动构建 Web 系统：
- **实体抽取智能体**、**关系抽取智能体**、**知识融合智能体**、**知识审核智能体**
- 从非结构化文本自动构建结构化知识图谱
- 支持图谱的交互式可视化、查询与管理
- 提高抽取与构图的自动化程度和准确性

## 要求
- 具备编程能力与系统思维，了解 Web 开发；遵守学术道德。
- 成果类型：论文。

## 成果一览

| 内容 | 位置 |
| --- | --- |
| 论文（LaTeX 源文件与编译好的 PDF，重庆大学本科毕业论文格式） | [`thesis/`](thesis)（成品为 `thesis/毕业论文.pdf`，主文件 `thesis/main.tex`，每章一个 `.tex` 文件） |
| 可运行的 Web 系统（FastAPI 后端 + Vue 3 前端） | [`src/`](src) |
| 对比实验脚本、原始输出、图表 | [`experiments/`](experiments) |
| 文献清单与笔记（逐篇核实） | [`literature/`](literature) |
| 开题报告（`docs/开题报告.docx`）、需求分析、技术选型、总体设计、进度日志 | [`docs/`](docs) |
| 数据集下载脚本、Schema、演示文本 | [`data/`](data) |

技术栈：FastAPI、Neo4j 5、SQLite、Vue 3 + Element Plus、Cytoscape.js、ECharts；大模型通过 OpenAI 兼容接口调用（默认 DeepSeek `deepseek-flash`）。选型理由见 [`docs/技术选型.md`](docs/技术选型.md)。

## 运行系统

以下命令都在本文件夹（`论文2-多智能体知识图谱构建Web系统/`）下执行。需要 Python 3.10 以上、Node.js 18 以上；使用 Neo4j 时还需要 Docker。

**1. 配置**

```bash
cp .env.example .env
```

编辑 `.env`：填写 `LLM_API_KEY`（DeepSeek 或其他 OpenAI 兼容服务的密钥）、`NEO4J_PASSWORD`（自定，至少 8 位）、`ADMIN_PASSWORD`（管理员初始密码）。`.env` 不会被提交。
不想安装 Docker 时，把 `GRAPH_BACKEND` 改为 `memory`，系统改用内存图存储（数据保存在 `src/backend/var/graph.json`），并跳过第 2 步。

**2. 启动图数据库**

```bash
docker compose --env-file .env -f src/deploy/docker-compose.yml up -d
```

**3. 安装依赖并启动后端**

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e "src/backend[dev]"
cd src/frontend && npm install && npm run build && cd ../..
cd src/backend && uvicorn app.main:app --port 8000
```

后端会托管构建好的前端，浏览器打开 <http://127.0.0.1:8000>，用 `.env` 中的管理员账号登录。
开发前端时可以另开终端执行 `cd src/frontend && npm run dev`（<http://localhost:5173>，接口自动代理到 8000 端口）。

**4. 走通全流程**

1. 进入"图谱构建"，点击"载入示例文本"，选择"通用百科（中文）"Schema，点击"开始构建"。页面会实时显示四个智能体的消息，结束后列出每条三元组的审核结论。
2. 进入"图谱可视化"查看图谱：单击节点或边看详情，双击节点展开邻居。
3. 进入"图谱查询"：检索实体、按头/关系/尾查询三元组、查两个实体间的最短路径，或用自然语言提问。
4. 再提交 `data/samples/demo_zh_2.txt` 的内容，可以看到新实体与库中已有实体对齐，冲突的事实进入"审核中心"等待人工复核。

系统各页面的真实运行截图在 [`docs/screenshots/`](docs/screenshots)，由 `src/scripts/take_screenshots.py` 驱动浏览器自动生成。

## 运行测试

```bash
cd src/backend && pytest            # 单元测试与接口集成测试（使用假模型，不调用 API）
```

Neo4j 实现的契约测试会清空数据库，需要显式指定一个专用的测试实例，方法见 `src/backend/tests/test_graph_store.py` 开头的说明。

## 复现实验

见 [`experiments/README.md`](experiments/README.md)。仓库中保存了全部模型响应的缓存，设置 `MAKG_CACHE_ONLY=1` 后不需要密钥、不发出任何请求即可得到论文中的数字。

## 目录
`docs/` 文档 · `literature/` 文献 · `src/` 代码 · `data/` 语料 · `experiments/` 实验 · `thesis/` 论文
