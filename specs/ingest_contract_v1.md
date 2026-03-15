# ingest_contract_v1.md

Status: Draft v1  
Owner: Daniel  
Last Updated: 2026-03-15

---

## 1. 目的

本文件定义 Knowledge Forge v1 的入库契约（Ingest Contract）。  
它约束标准化 Markdown/YAML 文档如何被读取、校验、分块、向量化并写入 Qdrant。

本契约的目标是：

- 确保归档层与向量层解耦
- 保证入库过程可重复、可追踪、可回放
- 保证 Dify / Coq / 手工文档走同一条入库通道
- 避免平台或预处理器直接掌控向量层

---

## 2. 设计原则

1. 只有 ingest script 可以写入 Qdrant
2. 任何预处理引擎都只能产出标准文档，不得直接入向量库
3. 入库必须幂等
4. 入库必须可日志追踪
5. 分块规则必须显式，不得依赖外部平台隐式策略
6. collection 路由必须基于 taxonomy 和 schema
7. 失败必须可定位、可重试、不可悄悄吞掉

---

## 3. 输入与输出

## 3.1 输入

输入对象为符合 `schema_v1.md` 的 Markdown 文件。

### 预期输入位置

```text
knowledge-base/distilled/<collection>/*.md
```

### 预期文件内容

- YAML frontmatter
- Markdown 正文
- 必须通过 validator 校验

---

## 3.2 输出

输出包括两类：

### A. 向量库写入结果
- 写入目标 Qdrant collection
- 写入 point payload
- 写入向量 embedding

### B. 本地状态回写
- 更新文档中的 `embedding_status`
- 更新 `ingest_run_id`
- 记录日志文件

---

## 4. Ingest Script 职责边界

ingest script 必须负责：

1. 扫描待入库文档
2. 解析 YAML frontmatter
3. 调用 validator 校验 schema
4. 按 `collection` 路由
5. 按 `chunk_strategy` 分块
6. 调用 embedding 模型生成向量
7. 生成 point payload
8. upsert 到 Qdrant
9. 回写入库状态
10. 写日志

ingest script 不负责：

- 从 Notion 拉文档
- 调用 Dify 做摘要
- 判断 taxonomy 是否需要扩容
- 做复杂人工审批流程
- 做聊天接口

---

## 5. 标准流程

```text
Read Markdown
  ↓
Parse YAML frontmatter
  ↓
Validate schema
  ↓
Resolve collection
  ↓
Build chunks
  ↓
Embed chunks
  ↓
Upsert to Qdrant
  ↓
Write logs
  ↓
Update embedding_status / ingest_run_id
```

---

## 6. 目录契约

建议目录结构如下：

```text
knowledge-base/
  raw/
  distilled/
    openclaw/
    harness-engineering/
    agentic-patterns/
    langgraph-apps/
    skills-mcp-tools/
    ai-infra-research/
    geopolitics/
    meta-knowledge/
  logs/
  scripts/
  specs/
```

### 契约要求

- `distilled/` 下按主 collection 存放
- 文件实际存放目录必须与 YAML 中的 `collection` 一致
- 不允许把 `openclaw` 文档放在 `distilled/geopolitics/`

---

## 7. 运行模式

支持两种运行模式：

## 7.1 单文件模式

用于调试或手动执行。

输入：
```text
python ingest_qdrant.py --file path/to/doc.md
```

输出：
- 单篇文档处理结果
- 控制台与日志同时记录

## 7.2 批量模式

用于处理某个 collection 或整批文件。

输入：
```text
python ingest_qdrant.py --collection openclaw
python ingest_qdrant.py --all
```

输出：
- 批量处理报告
- 成功 / 失败统计

---

## 8. 幂等规则

幂等是本契约核心要求。

### 8.1 文档级幂等

同一个 `doc_id` 重复执行入库时：
- 应更新已有记录
- 不应生成重复 point
- 不应保留过期 chunk

### 8.2 chunk 级幂等

建议 point id 由以下信息稳定生成：

```text
doc_id + chunk_index + content_hash
```

这样在文档内容不变时可稳定覆盖；内容变化时能显式更新。

### 8.3 重跑策略

- 若 `embedding_status = failed`，允许重试
- 若 `embedding_status = done`，默认允许覆盖式重建
- 允许通过参数指定 `--force-reindex`

---

## 9. 分块规则（Chunking Contract v1）

分块必须由 ingest script 显式控制。

## 9.1 `summary_first`

适用：
- 架构文档
- 方法论文档
- 指南文档

规则建议：
1. 优先把 `executive_summary` 单独作为高权重 chunk
2. 再把 `key_claims` 合并成 1-N 个 chunk
3. 必要时附加 `Notes` 正文分块

## 9.2 `claims_first`

适用：
- 行研文档
- 论点密集型文档
- 对比分析文档

规则建议：
1. 每条 `key_claims` 单独成 chunk
2. `executive_summary` 作为首个概览 chunk
3. 长正文按段落补充分块

## 9.3 `hybrid`

适用：
- 混合型内容
- 既有总述又有细节论证的文档

规则建议：
1. summary 一个 chunk
2. claims 若干 chunk
3. notes / details 若干 chunk

---

## 10. Payload 规范（Qdrant）

每个 point 的 payload 至少包含：

```yaml
doc_id: "string"
title: "string"
collection: "string"
subtopic: "string"
source_system: "string"
source_uri: "string"
created_at: "ISO-8601"
updated_at: "ISO-8601"
time_sensitivity: "low | medium | high"
confidence: "low | medium | high"
tags:
  - "string"
entities:
  - "string"
chunk_index: 0
chunk_type: "summary | claim | note"
chunk_text: "string"
content_hash: "string"
ingest_run_id: "string"
review_status: "draft | reviewed | approved"
```

### 说明

- `entities` 在 payload 里可以简化为名称数组
- `chunk_text` 为实际被 embedding 的文本
- `content_hash` 用于幂等判断
- `chunk_type` 便于检索时做 rerank 或权重调整

---

## 11. Qdrant Collection 契约

Qdrant 中的 collection 名必须与 taxonomy 保持一致：

- `openclaw`
- `harness-engineering`
- `agentic-patterns`
- `langgraph-apps`
- `skills-mcp-tools`
- `ai-infra-research`
- `geopolitics`
- `meta-knowledge`

### 要求

- 主 collection 不允许自动推断出新 collection
- 若 collection 不存在，脚本可选择：
  - 明确报错
  - 或在初始化阶段创建
- 不允许拼写漂移，如 `open-claw`、`langgraph`、`skills-mcp`

---

## 12. Embedding 契约

v1 先不绑定具体 embedding 供应商，但契约要求如下：

1. 同一批文档应使用同一 embedding 模型版本
2. embedding 模型名称必须记录到日志
3. 维度变化时不得静默写入旧 collection
4. 切换 embedding 模型应触发显式重建策略

### 最小记录项

- `embedding_model_name`
- `embedding_dimension`
- `embedding_provider`
- `ingest_run_id`

---

## 13. 日志契约

每次 ingest run 必须生成日志记录。

### 最小字段

```yaml
ingest_run_id: "string"
processed_at: "ISO-8601"
doc_id: "string"
collection: "string"
status: "success | failed | skipped"
error_message: "string"
embedding_model_name: "string"
chunk_count: 0
source_file: "string"
```

### 日志要求

- 失败必须带错误信息
- 批量任务中单篇失败不得吞掉
- 建议同时输出：
  - 控制台日志
  - 结构化日志文件（JSONL 或 YAML）

---

## 14. 状态回写契约

成功入库后，文档至少更新：

- `embedding_status: done`
- `ingest_run_id: <current_run_id>`
- `updated_at: <current_time>`

失败时建议更新：

- `embedding_status: failed`
- `ingest_run_id: <current_run_id>`
- `updated_at: <current_time>`

说明：
- 若你不想污染原文件，也可以把状态写入旁路 metadata 文件
- v1 为简化起见，允许直接回写 Markdown frontmatter

---

## 15. 失败处理与重试

## 15.1 可重试错误

- 网络错误
- embedding API 暂时失败
- Qdrant 临时不可用
- 超时

处理策略：
- 记录失败
- 标记 `failed`
- 允许人工或脚本重跑

## 15.2 不可自动重试错误

- YAML 解析失败
- schema 缺失关键字段
- collection 不合法
- 文件路径与 collection 不一致

处理策略：
- 立即停止该文档处理
- 写入日志
- 不自动继续重试同一文档

---

## 16. 安全与边界

- ingest script 不应直接抓取外部网页
- ingest script 不应直接调用 Dify 内部私有对象
- ingest script 不应修改 taxonomy
- ingest script 不应自行重写文档摘要内容

它只做：
**校验、分块、向量化、入库、日志、状态回写。**

---

## 17. 与 Dify / Coq 的关系

### Dify
- 只负责预处理
- 输出符合 schema 的 Markdown/YAML
- 不直接写向量库

### Coq
- 未来可直接输出同样格式
- 绕过 Dify，直接进入 ingest script
- 不影响 Qdrant 契约

### 结论
只要 schema 和 ingest contract 不变，Dify → Coq 的迁移不需要重做向量化底座。

---

## 18. 最低验收标准

`ingest_qdrant.py` v1 至少应做到：

1. 能读取 1 篇合法 Markdown 文档
2. 能通过 validator
3. 能根据 `collection` 找到目标库
4. 能生成至少 1 个 chunk
5. 能成功 upsert 到 Qdrant
6. 能写日志
7. 能把 `embedding_status` 从 `pending` 改为 `done`

---

## 19. 建议的首批实现文件

- `scripts/validator.py`
- `scripts/ingest_qdrant.py`
- `logs/ingest_runs.jsonl`
- `specs/taxonomy_v1.md`
- `specs/schema_v1.md`
- `specs/ingest_contract_v1.md`

---

## 20. v1 冻结结论

冻结结论如下：

1. **Markdown/YAML 是资产层**
2. **Qdrant 是独立向量层**
3. **ingest script 是唯一合法入库通道**
4. **Dify 与 Coq 都只是上游产出方**
5. **幂等、日志、状态回写是 v1 不可删减要求**
