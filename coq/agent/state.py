"""CoqState — the LangGraph state TypedDict for the Coq agent."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

if TYPE_CHECKING:
    from coq.schemas.document import KBDocument
    from coq.schemas.ingest_log import IngestLogEntry
    from coq.sources.base import RawDocument


class CoqState(dict):
    """State container for the Coq LangGraph agent.

    Fields:
        messages: Conversation history. Append-only via add_messages reducer.
        current_task: Intent resolved from the last user message.
            One of: 'ingest', 'query', or None (not yet determined).
        source_uri: URI of the source to ingest (set when current_task='ingest').
        collection_hint: Optional collection suggestion for ingest routing.
        raw_document: Raw L1 document fetched from the source adapter.
        kb_document: Distilled/validated L2 KBDocument.
        search_results: Retrieval results from Qdrant (for query tasks).
        ingest_log: IngestLogEntry from the last pipeline run.
        error: Error message if any node failed.
    """

    # Conversation messages (append-only, managed by LangGraph)
    messages: Annotated[list[BaseMessage], add_messages]

    # Task routing
    current_task: str | None  # 'ingest' | 'query' | None

    # Ingest flow fields
    source_uri: str | None
    collection_hint: str | None
    raw_document: "RawDocument | None"
    kb_document: "KBDocument | None"
    ingest_log: "IngestLogEntry | None"

    # Query flow fields
    query: str | None
    search_collection: str | None
    search_results: list[dict] | None

    # Error state
    error: str | None


def make_initial_state(
    user_message: str | None = None,
) -> dict:
    """Create a minimal initial CoqState dict for graph invocation."""
    from langchain_core.messages import HumanMessage

    state: dict = {
        "messages": [HumanMessage(content=user_message)] if user_message else [],
        "current_task": None,
        "source_uri": None,
        "collection_hint": None,
        "raw_document": None,
        "kb_document": None,
        "ingest_log": None,
        "query": None,
        "search_collection": None,
        "search_results": None,
        "error": None,
    }
    return state
