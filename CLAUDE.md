# Coq Knowledge Base Agent — CLAUDE.md

## What this project is

Coq (`coq_kb_agent`) is a Python-based LangGraph agent that handles knowledge ingestion and retrieval for the **rushwing/kaigongba-pro** product. It manages a structured knowledge base stored as Markdown/YAML documents and indexed in Qdrant.

The name "Coq" is the internal agent identifier for the knowledge base module.

---

## Architecture

The system has two primary flows:

### Ingest Flow
```
Source (Notion / Web / Local)
  → Preprocess / Distill (L1 raw → L2 distilled, via Claude)
  → Validate (schema_v1 compliance)
  → Chunk (by chunk_strategy)
  → Embed (OpenAI text-embedding-3-small)
  → Upsert to Qdrant
  → Write back embedding_status + ingest_run_id to file
```

### Query Flow
```
User intent (natural language)
  → Coq Agent (LangGraph)
  → Qdrant retrieval (by collection + semantic search)
  → Response (Claude-synthesized)
```

---

## Key Architectural Decisions

### 1. Qdrant is the sole vector layer
Only `IngestPipeline` writes to Qdrant. No preprocessing engine, no agent node, no source adapter writes directly to Qdrant. This is the ingest contract.

### 2. L2 Distilled documents are the asset layer
All knowledge lives in `knowledge_base/distilled/<collection>/*.md` as Markdown with YAML frontmatter. This is human-readable, git-trackable, and portable.

### 3. Schema v1 is frozen
The 8 collections and the document schema fields are frozen for v1. Do not add new collections without updating `specs/taxonomy_v1.md` and the `CollectionName` enum.

### 4. Idempotency is non-negotiable
The pipeline uses `doc_id + content_hash` to determine if a document needs re-indexing. Running the pipeline twice on an unchanged file is safe.

### 5. Claude does distillation, not routing
The `Distiller` uses Claude to generate `executive_summary`, `key_claims`, `key_questions`, `tags`, and `entities`. It also suggests the collection. But final routing must respect `taxonomy_v1.md`.

---

## Project Layout

```
coq/
  config.py          — Pydantic-settings config, ANTHROPIC_API_KEY, QDRANT_URL, etc.
  agent/
    graph.py         — LangGraph StateGraph definition, compiled as `coq_graph`
    nodes.py         — Node functions: fetch_source, distill_content, validate_document, etc.
    state.py         — CoqState TypedDict
  ingest/
    pipeline.py      — IngestPipeline: the main entry point for file → Qdrant
    chunker.py       — Chunker: strategy-based chunking (summary_first, claims_first, hybrid)
    embedder.py      — Embedder: async OpenAI embedding with retry
    validator.py     — DocumentValidator: schema compliance checking
  preprocess/
    distiller.py     — Distiller: Claude-based L1→L2 distillation
  sources/
    base.py          — SourceAdapter abstract base class
    local.py         — LocalFileSource: reads local .md files
    notion.py        — NotionSource: pulls Notion pages
    web.py           — WebSource: fetches URLs, converts HTML→Markdown
  schemas/
    document.py      — KBDocument Pydantic model (the core schema)
    collections.py   — CollectionName enum + COLLECTION_DESCRIPTIONS
    ingest_log.py    — IngestLogEntry Pydantic model
  storage/
    qdrant_store.py  — QdrantStore: ensure_collection, upsert_chunks, search, delete_doc

knowledge_base/
  raw/               — L1 raw source material (not indexed)
  distilled/         — L2 distilled documents, organized by collection

specs/
  taxonomy_v1.md     — Collection definitions, classification rules, tag policy
  schema_v1.md       — Full field-level schema specification
  ingest_contract_v1.md — Ingest pipeline contract and idempotency rules

tests/
  unit/test_validator.py
  integration/test_ingest_pipeline.py
```

---

## Running the Agent

```bash
# Install dependencies
pip install -e ".[dev]"

# Copy and fill in env
cp .env.example .env

# Run ingest on a single file
coq ingest path/to/doc.md

# Run ingest on a full collection
coq ingest --collection openclaw

# Query the knowledge base
coq query "How does OpenClaw handle MCP integration?"
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | Claude API key (distillation + agent responses) |
| `OPENAI_API_KEY` | Yes | OpenAI API key (embeddings) |
| `QDRANT_URL` | Yes | Qdrant instance URL (default: http://localhost:6333) |
| `QDRANT_API_KEY` | No | Qdrant API key (for cloud deployments) |
| `NOTION_API_KEY` | No | Notion integration token |
| `EMBEDDING_MODEL` | No | Embedding model (default: text-embedding-3-small) |
| `KB_ROOT_DIR` | No | Path to knowledge_base/ dir (default: ./knowledge_base) |
| `INGEST_LOG_DIR` | No | Path to logs/ dir (default: ./logs) |

---

## Collections (v1 Frozen)

| Collection | Scope |
|---|---|
| `openclaw` | OpenClaw platform: architecture, deployment, plugins, gateway |
| `harness-engineering` | Coding agents, evals, repo automation, engineering workflow |
| `agentic-patterns` | Abstract agent design: planner-executor, memory, orchestration |
| `langgraph-apps` | LangGraph implementations: graph design, state, routing |
| `skills-mcp-tools` | Skills, MCP protocol, tool schemas, function calling |
| `ai-infra-research` | AI industry research: models, companies, infra, investment |
| `geopolitics` | Geopolitical events, conflict timelines, sanctions, market impact |
| `meta-knowledge` | KB governance: taxonomy, schema, ingest rules, retrieval strategy |

---

## Development Notes

- Python 3.11+ required (uses `str | None` union syntax, `match` statements)
- Use `ruff` for linting: `ruff check coq/ tests/`
- Use `mypy` for type checking: `mypy coq/`
- Tests: `pytest tests/`
- Qdrant must be running locally for integration tests (Docker: `docker run -p 6333:6333 qdrant/qdrant`)
- The `coq` CLI entry point is defined in `coq/cli.py` (to be implemented)

---

## Specs

The `specs/` directory contains the authoritative design documents:
- `taxonomy_v1.md` — Classification rules (truth source for collection routing)
- `schema_v1.md` — Full schema field definitions and validation rules
- `ingest_contract_v1.md` — Ingest pipeline contract, idempotency, chunking rules

Do not modify these without bumping the version and updating the corresponding code.
