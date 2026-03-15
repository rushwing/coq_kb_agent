"""Collection name enum and descriptions for the v1 frozen taxonomy."""

from enum import Enum


class CollectionName(str, Enum):
    """Frozen v1 collection names. Do not add without updating taxonomy_v1.md."""

    OPENCLAW = "openclaw"
    HARNESS_ENGINEERING = "harness-engineering"
    AGENTIC_PATTERNS = "agentic-patterns"
    LANGGRAPH_APPS = "langgraph-apps"
    SKILLS_MCP_TOOLS = "skills-mcp-tools"
    AI_INFRA_RESEARCH = "ai-infra-research"
    GEOPOLITICS = "geopolitics"
    META_KNOWLEDGE = "meta-knowledge"


COLLECTION_DESCRIPTIONS: dict[CollectionName, str] = {
    CollectionName.OPENCLAW: (
        "OpenClaw platform content: architecture, deployment, plugins, gateway, proxy, "
        "workspace design, and skill/MCP integration within the OpenClaw context."
    ),
    CollectionName.HARNESS_ENGINEERING: (
        "Engineering efficiency and coding agent content: Claude Code / Codex workflows, "
        "eval/benchmark frameworks, repo-level automation, build/test harnesses, "
        "and development productivity tooling."
    ),
    CollectionName.AGENTIC_PATTERNS: (
        "Abstract agentic AI design patterns: single/multi-agent collaboration, "
        "planner-executor-reviewer loops, state machine design, memory architectures, "
        "orchestration strategies, and role-based agent systems."
    ),
    CollectionName.LANGGRAPH_APPS: (
        "LangGraph and graph-based orchestration framework content: API usage, "
        "node/edge design, checkpoints, conditional routing, state graphs, "
        "and concrete LangGraph application implementations."
    ),
    CollectionName.SKILLS_MCP_TOOLS: (
        "Skills, MCP protocol, and tool ecosystem content: skills design patterns, "
        "MCP server/client architecture, tool schemas, function calling conventions, "
        "input/output contracts, and multi-tool integration."
    ),
    CollectionName.AI_INFRA_RESEARCH: (
        "AI industry research: model providers, chips, vector databases, cloud services, "
        "agent platforms, company analysis, competitive landscape, investment thesis, "
        "and AI application commercialization."
    ),
    CollectionName.GEOPOLITICS: (
        "Geopolitical events and their market/industry impact: conflict timelines, "
        "sanctions, diplomatic signals, military events, and their effects on markets "
        "and the technology sector."
    ),
    CollectionName.META_KNOWLEDGE: (
        "Knowledge base governance: taxonomy definitions, schema specifications, "
        "ingest contract rules, retrieval strategies, chunking policies, "
        "deduplication, versioning, and lifecycle governance."
    ),
}
