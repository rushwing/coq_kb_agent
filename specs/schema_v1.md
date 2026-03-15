# schema_v1.md

Status: Draft v1  
Owner: Daniel  
Last Updated: 2026-03-15

---

## 1. 目的

本文件定义 Knowledge Forge v1 的标准文档 Schema。  
所有进入知识库精炼层（L2）的文档，必须符合本 schema。

本 schema 的目标是：

- 统一不同来源的知识表示格式
- 支持 LLM 预处理输出
- 支持本地 Markdown/YAML 归档
- 支持 ingest script 做校验、分块、向量化与更新
- 为 future workspace-coq 提供稳定写入契约

---

## 2. 设计原则

1. schema 必须对 LLM 友好，便于稳定产出
2. schema 必须对程序友好，便于校验和幂等处理
3. 所有关键字段必须显式，不依赖隐含约定
4. 来源追踪、版本管理、处理状态必须内建
5. v1 优先保证稳定，不追求字段过多

---

## 3. 文档层级说明

本 schema 只用于 **L2 Distilled 精炼层**。  
不用于：

- L1 Raw 原始层
- Qdrant chunk 内部存储格式
- Dify 内部运行状态
- 临时聊天上下文

---

## 4. 顶层字段定义

```yaml
schema_version: "1.0"
doc_id: "string"
title: "string"
domain: "string"
subtopic: "string"
collection: "string"
source_system: "notion | coq | web | manual"
source_uri: "string"
author: "string"
created_at: "ISO-8601"
updated_at: "ISO-8601"
ingest_run_id: "string"
parent_doc_id: "string | null"
language: "zh | en | mixed"
doc_type: "note | summary | article | research | chat_brainstorm | guide"
time_sensitivity: "low | medium | high"
confidence: "low | medium | high"
tags:
  - "string"
entities:
  - name: "string"
    type: "product | company | person | concept | region | framework | protocol | tool | repository | market-theme | event"
executive_summary: |
  string
key_claims:
  - "string"
key_questions:
  - "string"
related_docs:
  - "doc_id"
retrieval_scope:
  - "collection-name"
chunk_strategy: "summary_first | claims_first | hybrid"
embedding_status: "pending | done | failed"
review_status: "draft | reviewed | approved"
```

---

## 5. 必填字段

以下字段在 v1 中为必填：

- `schema_version`
- `doc_id`
- `title`
- `domain`
- `subtopic`
- `collection`
- `source_system`
- `source_uri`
- `created_at`
- `updated_at`
- `language`
- `doc_type`
- `time_sensitivity`
- `confidence`
- `tags`
- `entities`
- `executive_summary`
- `key_claims`
- `key_questions`
- `related_docs`
- `retrieval_scope`
- `chunk_strategy`
- `embedding_status`
- `review_status`

### 说明

- `author` 可为空字符串，但字段必须存在
- `ingest_run_id` 在文档首次生成时可为 `"pending"`
- `parent_doc_id` 可为 `null`

---

## 6. 字段详细说明

## 6.1 `schema_version`

**类型**：string  
**规则**：固定为 `"1.0"`

用途：
- 标识当前文档遵循的 schema 版本
- 供 validator 做兼容性检查

---

## 6.2 `doc_id`

**类型**：string  
**规则**：
- 全库唯一
- 推荐格式：`<source>-<collection>-<date>-<slug>`

示例：
- `notion-openclaw-20260315-gateway-proxy-design`
- `coq-agentic-patterns-20260315-multi-agent-memory-loop`

---

## 6.3 `title`

**类型**：string  
**规则**：
- 简洁明确
- 不超过 120 个字符
- 应能独立说明文档主题

---

## 6.4 `domain`

**类型**：string  
**规则**：
- 表示高层领域名
- v1 中通常与 `collection` 同源，但允许更抽象的表达

示例：
- `openclaw`
- `agentic-ai`
- `ai-research`
- `geopolitics`

---

## 6.5 `subtopic`

**类型**：string  
**规则**：
- 必须是短语，不是句子
- 用于 collection 内细分
- 推荐 kebab-case

示例：
- `gateway-proxy`
- `planner-executor`
- `state-graph`
- `market-impact`

---

## 6.6 `collection`

**类型**：string  
**规则**：
- 必须属于 taxonomy_v1 的冻结列表
- 只能有一个主 collection

允许值：
- `openclaw`
- `harness-engineering`
- `agentic-patterns`
- `langgraph-apps`
- `skills-mcp-tools`
- `ai-infra-research`
- `geopolitics`
- `meta-knowledge`

---

## 6.7 `source_system`

**类型**：enum string

允许值：
- `notion`
- `coq`
- `web`
- `manual`

用途：
- 跟踪文档来源入口
- 支持后续迁移分析

---

## 6.8 `source_uri`

**类型**：string  
**规则**：
- 原始来源定位信息
- Notion 可以是 page URL
- web 可以是原文链接
- manual 可以是本地相对路径或说明字符串

不得缺失。

---

## 6.9 `author`

**类型**：string  
**规则**：
- 可为空
- 可填 `"Daniel"`、来源作者名、或处理者标识

---

## 6.10 `created_at` / `updated_at`

**类型**：ISO-8601 string  
**规则**：
- 使用完整时间戳
- 例如 `2026-03-15T10:30:00+08:00`

用途：
- 区分原始生成时间和后续修订时间
- 支持时效排序与刷新策略

---

## 6.11 `ingest_run_id`

**类型**：string  
**规则**：
- 表示最近一次入库流程运行标识
- 首次生成可用 `"pending"`
- 成功入库后由 ingest script 回写

---

## 6.12 `parent_doc_id`

**类型**：string or null

用途：
- 标明该文档是否从其他文档派生
- 适合脑暴记录 → 精炼卡片的链路

---

## 6.13 `language`

**类型**：enum string

允许值：
- `zh`
- `en`
- `mixed`

---

## 6.14 `doc_type`

**类型**：enum string

允许值：
- `note`
- `summary`
- `article`
- `research`
- `chat_brainstorm`
- `guide`

说明：
- `note`：随手记录、知识点摘要
- `summary`：提炼后的短总结
- `article`：来源是文章或帖子
- `research`：结构化行研内容
- `chat_brainstorm`：来自人机脑暴
- `guide`：操作说明、方法指南

---

## 6.15 `time_sensitivity`

**类型**：enum string

允许值：
- `low`
- `medium`
- `high`

使用建议：
- 稳定架构方法论：`low`
- 工具生态变化内容：`medium`
- 战争局势、股市相关：`high`

---

## 6.16 `confidence`

**类型**：enum string

允许值：
- `low`
- `medium`
- `high`

含义：
- `high`：信息来源清晰、事实较稳
- `medium`：有合理概括，但仍可能有解释偏差
- `low`：初步摘要、待复核结论

---

## 6.17 `tags`

**类型**：string array  
**规则**：
- 建议 3-8 个
- 不允许空数组
- 使用短标签，不用整句

示例：
```yaml
tags:
  - openclaw
  - gateway
  - proxy
  - deployment
```

---

## 6.18 `entities`

**类型**：object array  
**规则**：
- 可为空数组，但字段必须存在
- 每个实体必须包含 `name` 与 `type`

示例：
```yaml
entities:
  - name: "OpenClaw"
    type: "product"
  - name: "Qdrant"
    type: "tool"
```

---

## 6.19 `executive_summary`

**类型**：multiline string  
**规则**：
- 必填
- 2-8 句为宜
- 必须说明“这篇文档核心在讲什么”

不得只写泛化空话。

---

## 6.20 `key_claims`

**类型**：string array  
**规则**：
- 至少 1 条
- 每条尽量单句表达一个判断或事实
- 不宜过长

示例：
- `Dify 在本方案中仅作为预处理引擎使用。`
- `Qdrant 是平台无关的独立向量层。`

---

## 6.21 `key_questions`

**类型**：string array  
**规则**：
- 至少 1 条
- 表示该文档仍待回答的问题、边界问题、后续验证点

示例：
- `Coq 输出是否需要额外的 schema validator？`
- `geopolitics collection 是否需要时间衰减检索？`

---

## 6.22 `related_docs`

**类型**：string array  
**规则**：
- 可为空数组
- 填 doc_id
- 用于跨文档关联，不填标题

---

## 6.23 `retrieval_scope`

**类型**：string array  
**规则**：
- 至少包含主 collection
- 可以包含额外允许召回的 collection
- 不应超过 3 个

示例：
```yaml
retrieval_scope:
  - openclaw
  - skills-mcp-tools
```

---

## 6.24 `chunk_strategy`

**类型**：enum string

允许值：
- `summary_first`
- `claims_first`
- `hybrid`

建议：
- 架构/方法论：`summary_first`
- 论点密集型行研：`claims_first`
- 混合型内容：`hybrid`

---

## 6.25 `embedding_status`

**类型**：enum string

允许值：
- `pending`
- `done`
- `failed`

说明：
- 文档创建后初始值建议为 `pending`
- 成功入库后回写 `done`
- 失败则回写 `failed`

---

## 6.26 `review_status`

**类型**：enum string

允许值：
- `draft`
- `reviewed`
- `approved`

说明：
- `draft`：LLM 初稿
- `reviewed`：人工看过
- `approved`：确认作为长期资产保留

---

## 7. Markdown 文件模板

```markdown
---
schema_version: "1.0"
doc_id: "notion-openclaw-20260315-gateway-proxy-design"
title: "OpenClaw Gateway 与 Proxy 设计笔记"
domain: "openclaw"
subtopic: "gateway-proxy"
collection: "openclaw"
source_system: "notion"
source_uri: "https://www.notion.so/..."
author: "Daniel"
created_at: "2026-03-15T10:30:00+08:00"
updated_at: "2026-03-15T10:30:00+08:00"
ingest_run_id: "pending"
parent_doc_id: null
language: "zh"
doc_type: "note"
time_sensitivity: "medium"
confidence: "medium"
tags:
  - openclaw
  - gateway
  - proxy
entities:
  - name: "OpenClaw"
    type: "product"
executive_summary: |
  这篇文档总结了 OpenClaw 在网关和代理层的关键设计点，重点讨论服务入口、代理接管方式以及部署约束。
key_claims:
  - "OpenClaw 的网关层是平台访问入口。"
  - "代理配置对实际可用性有直接影响。"
key_questions:
  - "是否需要把代理配置抽象成独立模块？"
related_docs: []
retrieval_scope:
  - openclaw
chunk_strategy: "summary_first"
embedding_status: "pending"
review_status: "draft"
---

# Executive Summary

...

# Key Claims

- ...
- ...

# Key Questions

- ...
- ...

# Notes

...
```

---

## 8. Validator 最低校验规则

validator 在 v1 至少应校验：

1. YAML frontmatter 可解析
2. 必填字段存在
3. enum 字段值合法
4. `collection` 在 taxonomy 冻结列表中
5. `retrieval_scope` 包含主 collection
6. `doc_id` 不为空
7. `executive_summary` 不为空
8. `key_claims` 至少 1 条
9. `key_questions` 至少 1 条
10. `created_at` / `updated_at` 为合法 ISO 格式

---

## 9. 版本演进规则

- schema 有新增字段时，升级到 `1.1`、`1.2`
- 有字段语义变化或 breaking change 时，升级到 `2.0`
- ingest script 必须显式声明支持哪些 schema 版本
- 不允许 silent fallback

---

## 10. v1 冻结说明

v1 先追求 **稳定、清晰、够用**。  
字段若非明显不足，不应频繁增删。

冻结重点：

- 8 个 collection 名称
- 顶层状态字段
- `executive_summary` / `key_claims` / `key_questions` 三段核心语义结构
- 可追踪来源与处理状态
