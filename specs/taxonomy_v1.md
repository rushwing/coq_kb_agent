# taxonomy_v1.md

Status: Draft v1  
Owner: Daniel  
Last Updated: 2026-03-15

---

## 1. 目的

本文件定义 Knowledge Forge v1 的主题分层与 collection 路由规则，用于约束：

- 文档应进入哪个 collection
- 文档在 collection 内如何进一步细分 subtopic
- 哪些主题允许交叉引用但不允许重复入主库
- 后续 Dify / Coq / ingest script 如何共享同一套分类标准

本文件是 **分类真相源**。  
任何预处理引擎只能“建议分类”，最终必须遵守本 taxonomy。

---

## 2. 设计原则

1. 一个文档只能有 **一个主 collection**
2. 可以有多个 `tags`，但只能有一个 `domain` 和一个 `collection`
3. 跨主题内容通过 `related_docs` 和 `retrieval_scope` 解决，不通过重复入库解决
4. collection 设计优先服务检索质量，不优先服务人类主观目录习惯
5. 时效性强的话题要与稳定方法论话题隔离
6. 工具协议、工程实践、行研信息、地缘政治不能混入一个大库

---

## 3. 顶层 Collection 定义

## 3.1 `openclaw`

**定义**  
与 OpenClaw 本体直接相关的内容，包括架构、部署、插件、网关、配置、代理、运行机制、workspace 设计、扩展能力。

**包含**
- OpenClaw 架构说明
- OpenClaw 插件机制
- gateway / service / proxy / startup 相关问题
- workspace 组织方式
- OpenClaw 和 skill / MCP 的集成方式
- OpenClaw 在树莓派、NAS、Linux 环境中的落地

**不包含**
- 泛化的 Agent 设计模式
- 泛化的 LangGraph 设计
- 纯 MCP 协议理论
- 纯 AI 行研

**典型 subtopic**
- architecture
- deployment
- workspace-design
- gateway-proxy
- plugin-system
- skill-integration
- mcp-integration
- troubleshooting

**典型关键词**
- openclaw
- gateway
- workspace
- plugin
- extension
- proxy
- skill
- agent workspace

---

## 3.2 `harness-engineering`

**定义**  
围绕工程效率、代码代理、开发工作流、评测、构建效率、工具 harness 的方法与实践。

**包含**
- Claude Code / Codex / coding agent 工程实践
- eval、benchmark、repo-level coding workflow
- build/test/review 自动化
- harness 框架、工程验证、工作流设计
- 与开发效率相关的工具链对比

**不包含**
- OpenClaw 本体问题
- 抽象 Agent 理论
- 纯 LangGraph 图设计
- 纯产业研究

**典型 subtopic**
- coding-agents
- evals
- workflow
- repo-automation
- build-test-harness
- engineering-productivity

**典型关键词**
- harness
- eval
- claude code
- codex
- benchmark
- repo workflow
- build automation

---

## 3.3 `agentic-patterns`

**定义**  
面向 Agentic AI 的抽象设计模式、协作范式、状态流转、任务分解和长期记忆结构。

**包含**
- 单 Agent / 多 Agent 协作模式
- planner-executor-reviewer
- state machine
- memory design
- tool use pattern
- role-based agent systems
- activity-based workspace design

**不包含**
- 某个具体框架的 API 用法
- OpenClaw 本体配置
- 纯 LangGraph 图实现细节
- 纯 MCP 协议文档

**典型 subtopic**
- single-agent
- multi-agent
- planning
- execution-loop
- memory-patterns
- orchestration
- review-feedback

**典型关键词**
- agentic
- planner
- executor
- reviewer
- state machine
- memory
- orchestration
- agent team

---

## 3.4 `langgraph-apps`

**定义**  
LangGraph 及类似 graph-based orchestration 框架的具体应用、落地案例、graph 结构设计与实现方法。

**包含**
- LangGraph 架构与 API 实践
- graph node / edge 设计
- checkpoint / state / routing
- 具体 LangGraph 应用案例
- LangGraph 与 Agent workflow 的关系

**不包含**
- 抽象 Agent 模式讨论
- OpenClaw 内部实现
- 通用工程 harness
- MCP 协议文档

**典型 subtopic**
- state-graph
- routing
- checkpoints
- graph-design
- application-patterns
- implementation-notes

**典型关键词**
- langgraph
- graph
- node
- edge
- checkpoint
- conditional routing
- state graph

---

## 3.5 `skills-mcp-tools`

**定义**  
围绕 skills、MCP、函数调用、工具协议、插件输入输出约束、工具链集成的内容。

**包含**
- Skills 设计方法
- MCP server / client 模式
- tool schema
- function calling
- 输入输出约束
- 多工具协作与协议适配

**不包含**
- OpenClaw 平台级配置
- 抽象 Agent 设计模式
- 纯 LangGraph graph 设计
- AI 行研

**典型 subtopic**
- skills-design
- mcp-protocol
- tool-contract
- function-calling
- adapters
- tool-routing

**典型关键词**
- skill
- mcp
- tool
- function calling
- adapter
- protocol
- schema

---

## 3.6 `ai-infra-research`

**定义**  
AI 基建、模型、产业链、公司、产品、投资逻辑、商业模式及应用层行研。

**包含**
- 模型厂商、芯片、向量数据库、云服务、Agent 平台
- AI infra / application 公司对比
- 投资方向分析
- 行业竞争格局
- 商业化路径
- 产品能力与生态研究

**不包含**
- 纯技术实现细节
- OpenClaw 使用问题
- 纯地缘政治军事新闻
- 纯抽象 Agent 模式

**典型 subtopic**
- model-providers
- ai-infra-stack
- vector-db
- agent-platforms
- company-analysis
- industry-trends
- investment-thesis

**典型关键词**
- ai infra
- model
- vector database
- gpu
- inference
- agent platform
- company
- market

---

## 3.7 `geopolitics`

**定义**  
地缘政治、战争局势、外交进展、制裁、军事冲突及其对市场和产业的影响。

**包含**
- 美以伊战争局势
- 中东地区事件线
- 国际制裁和外交表态
- 政治军事事件对市场的影响
- 时间线梳理

**不包含**
- 单纯投资推荐
- 纯产业技术分析
- 与冲突无关的一般国际新闻

**典型 subtopic**
- middle-east
- us-israel-iran
- conflict-timeline
- sanctions
- market-impact
- diplomatic-signals

**典型关键词**
- iran
- israel
- us
- strike
- sanctions
- conflict
- middle east

---

## 3.8 `meta-knowledge`

**定义**  
知识库自身的架构、分层、taxonomy、schema、ingest 规则、检索策略、评估方法。

**包含**
- 知识库分层设计
- YAML schema
- taxonomy
- 向量化策略
- collection 划分
- 检索评估方法
- 去重、版本、幂等策略

**不包含**
- 普通业务知识内容
- OpenClaw 一般配置问题
- 纯外部行研

**典型 subtopic**
- schema
- taxonomy
- ingest-contract
- retrieval-strategy
- chunking
- evaluation
- lifecycle-governance

**典型关键词**
- taxonomy
- schema
- knowledge base
- ingest
- vectorization
- retrieval
- qdrant
- governance

---

## 4. 分类优先级规则

当一个文档同时看起来属于多个 collection 时，按以下优先级判断：

1. **平台本体优先**  
   只要主要对象是 OpenClaw，本体问题优先归 `openclaw`

2. **具体框架实现优先于抽象模式**  
   LangGraph 实现细节优先归 `langgraph-apps`  
   抽象多 Agent 模式优先归 `agentic-patterns`

3. **协议/工具优先于平台外围讨论**  
   主要讨论 Skills / MCP / tool schema，归 `skills-mcp-tools`

4. **工程工作流优先于抽象方法论**  
   主要讨论 coding workflow、eval、repo automation，归 `harness-engineering`

5. **时效性地缘事件单独隔离**  
   涉及战争、外交、制裁，归 `geopolitics`

6. **知识库自身规则永远归 `meta-knowledge`**

---

## 5. 标签体系（Tagging Policy v1）

标签用于补充语义，不用于决定主 collection。

### 标签类型

- **topic tag**：如 `multi-agent`, `qdrant`, `openclaw-gateway`
- **entity tag**：如 `OpenClaw`, `LangGraph`, `Qdrant`, `Iran`
- **task tag**：如 `deployment`, `debugging`, `research`, `comparison`
- **time tag**：如 `2026-q1`, `event-driven`
- **quality tag**：如 `high-confidence`, `draft-summary`

### 约束

- 每篇文档建议 3-8 个 tags
- tag 必须短、稳定、可复用
- 不允许把一整句自然语言当 tag
- tag 不替代 `subtopic`

---

## 6. 实体类型（Entity Type v1）

允许的 `entities[].type`：

- product
- company
- person
- concept
- region
- framework
- protocol
- tool
- repository
- market-theme
- event

如有新类型，必须先更新 schema 与 taxonomy，再使用。

---

## 7. 跨主题处理规则

如果文档涉及多个主题：

- 选一个 **主 collection**
- 在 `related_docs` 中指向其他主题文档
- 用 `retrieval_scope` 扩展召回范围
- 必要时由人工拆成两篇精炼文档，而不是一篇塞两个 collection

### 允许拆分的典型情况

- 一篇文章同时包含 OpenClaw 接入 MCP 的实现细节 + MCP 协议设计思考
- 一篇行研同时包含 AI infra 公司分析 + 战争事件对市场的短期影响
- 一篇工作流文档同时包含 Agent 模式设计 + LangGraph 实现代码

---

## 8. 命名规范

### doc_id 建议格式

```text
<source>-<domain>-<date>-<slug>
```

例如：

```text
notion-openclaw-20260315-gateway-proxy-design
coq-agentic-patterns-20260315-planner-reviewer-loop
web-geopolitics-20260315-us-iran-strike-timeline
```

### 文件名建议格式

```text
YYYYMMDD_<collection>_<slug>.md
```

例如：

```text
20260315_openclaw_gateway_proxy_design.md
20260315_meta-knowledge_schema_v1_notes.md
```

---

## 9. 人工复核触发条件

满足以下任一条件，必须人工复核 collection：

- 预处理引擎给出多个同置信度候选
- 文档同时包含平台实现与抽象方法论
- 文档涉及时效性政治新闻与市场分析混合
- tags 超过 10 个
- 关键实体跨 3 类以上
- executive_summary 无法清晰回答“这篇主要是讲什么”

---

## 10. v1 边界说明

v1 的 taxonomy 是为 Daniel 当前高频主题服务的，不追求覆盖所有未来主题。  
新增大主题时，应遵循：

1. 先验证是否真有持续内容积累
2. 再决定是否新增 collection
3. 能用 `subtopic` 解决时，不新增 collection
4. 只有在检索污染明显时，才升级为新 collection

---

## 11. 当前冻结列表（Freeze List）

v1 冻结 collection 为：

```yaml
collections:
  - openclaw
  - harness-engineering
  - agentic-patterns
  - langgraph-apps
  - skills-mcp-tools
  - ai-infra-research
  - geopolitics
  - meta-knowledge
```

非用户明确要求，不得在执行过程中随意增加或删除 collection。
