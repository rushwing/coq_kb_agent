"""LangGraph node functions for the Coq agent.

Each function takes the current CoqState and returns a state update dict.
Nodes are pure functions — they do not mutate state directly.
"""

from __future__ import annotations

import logging
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from coq.config import get_settings
from coq.ingest.pipeline import IngestPipeline
from coq.ingest.validator import DocumentValidator, ValidationError
from coq.preprocess.distiller import Distiller
from coq.sources.local import LocalFileSource
from coq.sources.notion import NotionSource
from coq.sources.web import WebSource
from coq.storage.qdrant_store import QdrantStore

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------


def route_intent(state: dict) -> str:
    """Conditional edge: determine whether this is an ingest or query task.

    Returns:
        'fetch_source' if state has source_uri (ingest flow).
        'query_knowledge' if state has query (retrieval flow).
        'respond' as fallback for unrecognised inputs.
    """
    if state.get("source_uri"):
        return "fetch_source"
    if state.get("query"):
        return "query_knowledge"
    return "respond"


# ---------------------------------------------------------------------------
# Ingest flow nodes
# ---------------------------------------------------------------------------


async def fetch_source(state: dict) -> dict:
    """Node: fetch raw content from the configured source adapter.

    Selects the appropriate SourceAdapter based on the source_uri scheme:
    - notion.so URLs → NotionSource
    - http/https URLs → WebSource
    - local file paths → LocalFileSource

    Updates:
        raw_document: Populated with fetched RawDocument.
        error: Set if fetching fails.
    """
    settings = get_settings()
    uri = state.get("source_uri", "")

    try:
        if "notion.so" in uri or (len(uri) == 32 and uri.replace("-", "").isalnum()):
            if not settings.notion_api_key:
                return {"error": "NOTION_API_KEY not configured"}
            adapter = NotionSource(api_key=settings.notion_api_key)
        elif uri.startswith("http://") or uri.startswith("https://"):
            adapter = WebSource()
        else:
            adapter = LocalFileSource()

        raw_doc = await adapter.fetch(uri)
        logger.info("Fetched source: %s (%d chars)", uri, len(raw_doc.content))
        return {"raw_document": raw_doc}

    except Exception as exc:  # noqa: BLE001
        logger.exception("fetch_source failed for URI '%s'", uri)
        return {"error": f"fetch_source: {type(exc).__name__}: {exc}"}


async def distill_content(state: dict) -> dict:
    """Node: distill raw content into a structured KBDocument using Claude.

    Updates:
        kb_document: Populated with the distilled KBDocument scaffold.
        error: Set if distillation fails.
    """
    raw_doc = state.get("raw_document")
    if raw_doc is None:
        return {"error": "distill_content: no raw_document in state"}

    settings = get_settings()
    distiller = Distiller(anthropic_api_key=settings.anthropic_api_key)

    try:
        kb_doc = await distiller.distill(
            raw=raw_doc,
            collection_hint=state.get("collection_hint"),
        )
        logger.info("Distilled document: '%s' → '%s'", raw_doc.uri, kb_doc.title)
        return {"kb_document": kb_doc}

    except Exception as exc:  # noqa: BLE001
        logger.exception("distill_content failed")
        return {"error": f"distill_content: {type(exc).__name__}: {exc}"}


def validate_document(state: dict) -> dict:
    """Node: validate the KBDocument against schema_v1 rules.

    Updates:
        error: Set if validation fails (with specific error messages).
        (No change to kb_document — validation is read-only.)
    """
    kb_doc = state.get("kb_document")
    if kb_doc is None:
        return {"error": "validate_document: no kb_document in state"}

    validator = DocumentValidator()
    try:
        validator.validate_strict(kb_doc)
        logger.info("Validation passed for doc '%s'", kb_doc.doc_id)
        return {}
    except ValidationError as exc:
        logger.warning("Validation failed: %s", exc)
        return {"error": f"validate_document: {exc}"}


async def ingest_document(state: dict) -> dict:
    """Node: run the full ingest pipeline for the validated KBDocument.

    If the kb_document came from distillation, it is saved as a Markdown file
    first, then ingested. If it came from a local path, it is ingested directly.

    Updates:
        ingest_log: Populated with IngestLogEntry.
        error: Set if ingest fails.
    """
    kb_doc = state.get("kb_document")
    source_uri = state.get("source_uri", "")

    if kb_doc is None:
        return {"error": "ingest_document: no kb_document in state"}

    settings = get_settings()

    # If the source was a local .md file, ingest it directly
    if Path(source_uri).exists() and source_uri.endswith(".md"):
        pipeline = IngestPipeline(settings)
        log_entry = pipeline.run(Path(source_uri))
        return {"ingest_log": log_entry}

    # Otherwise the kb_document was distilled — save and ingest
    try:
        import frontmatter as fm

        collection_dir = settings.kb_root_dir / "distilled" / kb_doc.collection.value
        collection_dir.mkdir(parents=True, exist_ok=True)

        from datetime import datetime, timezone

        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        slug = kb_doc.doc_id.replace("/", "-")[:50]
        output_path = collection_dir / f"{date_str}_{slug}.md"

        post = fm.Post(kb_doc.content, **kb_doc.frontmatter_dict())
        fm.dump(post, str(output_path))
        logger.info("Saved distilled document to '%s'", output_path)

        pipeline = IngestPipeline(settings)
        log_entry = pipeline.run(output_path)
        return {"ingest_log": log_entry}

    except Exception as exc:  # noqa: BLE001
        logger.exception("ingest_document failed")
        return {"error": f"ingest_document: {type(exc).__name__}: {exc}"}


# ---------------------------------------------------------------------------
# Query flow nodes
# ---------------------------------------------------------------------------


async def query_knowledge(state: dict) -> dict:
    """Node: retrieve relevant knowledge chunks from Qdrant.

    Updates:
        search_results: List of SearchResult payload dicts.
        error: Set if retrieval fails.
    """
    query_text = state.get("query", "")
    if not query_text:
        return {"error": "query_knowledge: no query in state"}

    settings = get_settings()
    from coq.ingest.embedder import Embedder

    embedder = Embedder(
        api_key=settings.openai_api_key or "",
        model=settings.embedding_model,
    )
    store = QdrantStore(settings)

    try:
        query_embedding = await embedder.embed([query_text])
        vector = query_embedding[0]

        collection = state.get("search_collection")
        if not collection:
            # Search across all collections and merge results
            from coq.schemas.collections import CollectionName

            all_results: list[dict] = []
            for col in CollectionName:
                try:
                    results = store.search(col.value, vector, top_k=3)
                    all_results.extend([r.payload | {"score": r.score} for r in results])
                except Exception:  # noqa: BLE001
                    pass
            # Sort by score descending, take top 5
            all_results.sort(key=lambda x: x.get("score", 0), reverse=True)
            search_results = all_results[:5]
        else:
            results = store.search(collection, vector, top_k=5)
            search_results = [r.payload | {"score": r.score} for r in results]

        logger.info("Query retrieved %d results", len(search_results))
        return {"search_results": search_results}

    except Exception as exc:  # noqa: BLE001
        logger.exception("query_knowledge failed")
        return {"error": f"query_knowledge: {type(exc).__name__}: {exc}"}


# ---------------------------------------------------------------------------
# Response node
# ---------------------------------------------------------------------------


async def respond(state: dict) -> dict:
    """Node: generate a final LLM response based on current state.

    For query tasks: synthesizes search results into a coherent answer.
    For ingest tasks: summarizes what was ingested.
    For error states: explains the error.

    Updates:
        messages: Appends the AI response message.
    """
    settings = get_settings()
    llm = ChatAnthropic(
        api_key=settings.anthropic_api_key,  # type: ignore[call-arg]
        model="claude-3-5-sonnet-20241022",
        temperature=0.3,
        max_tokens=2048,
    )

    error = state.get("error")
    ingest_log = state.get("ingest_log")
    search_results = state.get("search_results")
    query = state.get("query", "")

    if error:
        content = f"An error occurred: {error}"
        return {"messages": [AIMessage(content=content)]}

    if ingest_log:
        status = ingest_log.status if hasattr(ingest_log, "status") else ingest_log.get("status", "unknown")
        doc_id = ingest_log.doc_id if hasattr(ingest_log, "doc_id") else ingest_log.get("doc_id", "")
        chunks = ingest_log.chunks_written if hasattr(ingest_log, "chunks_written") else ingest_log.get("chunks_written", 0)
        content = (
            f"Ingest complete.\n"
            f"- Document: `{doc_id}`\n"
            f"- Status: **{status}**\n"
            f"- Chunks written: {chunks}"
        )
        return {"messages": [AIMessage(content=content)]}

    if search_results and query:
        # Build context from search results
        context_parts: list[str] = []
        for i, result in enumerate(search_results[:5], 1):
            chunk_text = result.get("chunk_text", "")
            doc_id = result.get("doc_id", "")
            score = result.get("score", 0)
            context_parts.append(f"[{i}] (doc: {doc_id}, score: {score:.3f})\n{chunk_text}")

        context = "\n\n---\n\n".join(context_parts)
        system = (
            "You are Coq, a knowledge base assistant for rushwing/kaigongba-pro. "
            "Answer the user's question based on the retrieved knowledge base context below. "
            "Be concise and factual. Cite the doc_id when referencing specific information."
        )
        messages = [
            SystemMessage(content=system),
            HumanMessage(content=f"Context:\n\n{context}\n\n---\n\nQuestion: {query}"),
        ]
        response = await llm.ainvoke(messages)
        return {"messages": [AIMessage(content=str(response.content))]}

    # Fallback
    return {
        "messages": [
            AIMessage(content="I'm Coq, your knowledge base agent. How can I help?")
        ]
    }
