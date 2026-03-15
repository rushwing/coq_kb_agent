"""LangGraph StateGraph definition for the Coq knowledge base agent.

Wires together the ingest and query flows into a compiled graph.

Ingest flow:
    START → route_intent → fetch_source → distill_content →
    validate_document → ingest_document → respond → END

Query flow:
    START → route_intent → query_knowledge → respond → END
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from coq.agent.nodes import (
    distill_content,
    fetch_source,
    ingest_document,
    query_knowledge,
    respond,
    route_intent,
    validate_document,
)
from coq.agent.state import CoqState

# ---------------------------------------------------------------------------
# Build graph
# ---------------------------------------------------------------------------

_builder = StateGraph(CoqState)

# Add nodes
_builder.add_node("fetch_source", fetch_source)
_builder.add_node("distill_content", distill_content)
_builder.add_node("validate_document", validate_document)
_builder.add_node("ingest_document", ingest_document)
_builder.add_node("query_knowledge", query_knowledge)
_builder.add_node("respond", respond)

# START → conditional routing
_builder.add_conditional_edges(
    START,
    route_intent,
    {
        "fetch_source": "fetch_source",
        "query_knowledge": "query_knowledge",
        "respond": "respond",
    },
)

# Ingest flow edges
_builder.add_edge("fetch_source", "distill_content")
_builder.add_edge("distill_content", "validate_document")
_builder.add_edge("validate_document", "ingest_document")
_builder.add_edge("ingest_document", "respond")

# Query flow edges
_builder.add_edge("query_knowledge", "respond")

# Final edge
_builder.add_edge("respond", END)

# ---------------------------------------------------------------------------
# Compiled graph — export this for use by CLI and tests
# ---------------------------------------------------------------------------

coq_graph = _builder.compile()

__all__ = ["coq_graph"]
