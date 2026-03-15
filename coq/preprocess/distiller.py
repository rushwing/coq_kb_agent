"""Distiller — LLM-based conversion from L1 raw documents to L2 KBDocuments.

Uses Claude (via langchain-anthropic) to extract structured metadata:
executive_summary, key_claims, key_questions, tags, entities, collection hint,
time_sensitivity, and confidence. Outputs a scaffolded KBDocument that the
caller fills in or submits directly to validation.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any

import yaml
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from coq.schemas.collections import CollectionName
from coq.schemas.document import Entity, EntityType, KBDocument
from coq.sources.base import RawDocument

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a knowledge distillation assistant for the rushwing/kaigongba-pro project.

Your task is to analyze raw content and produce a structured YAML metadata block
following the knowledge base schema v1.

## Output format

Output ONLY a valid YAML block wrapped in triple backticks (```yaml ... ```).
Do NOT output any other text, explanation, or commentary.

## Required YAML fields

```yaml
title: "Short, descriptive title (max 120 chars)"
collection: one of [openclaw, harness-engineering, agentic-patterns, langgraph-apps, skills-mcp-tools, ai-infra-research, geopolitics, meta-knowledge]
domain: "High-level domain (usually matches collection)"
subtopic: "Specific subtopic within collection (kebab-case)"
language: "zh | en | mixed"
doc_type: "note | summary | article | research | chat_brainstorm | guide"
time_sensitivity: "low | medium | high"
confidence: "low | medium | high"
tags:
  - tag1
  - tag2
entities:
  - name: "Entity Name"
    type: "product | company | person | concept | region | framework | protocol | tool | repository | market-theme | event"
executive_summary: |
  2-8 sentence summary of what this document is about. Be specific.
key_claims:
  - "Specific factual claim or judgment from the content"
  - "Another key claim"
key_questions:
  - "Open question or area needing verification"
retrieval_scope:
  - "primary-collection"
chunk_strategy: "summary_first | claims_first | hybrid"
```

## Collection selection rules
- openclaw: OpenClaw platform, gateway, plugins, workspace
- harness-engineering: coding agents, evals, repo automation
- agentic-patterns: abstract agent design, multi-agent, memory patterns
- langgraph-apps: LangGraph API, graph design, checkpoints
- skills-mcp-tools: Skills, MCP protocol, tool schemas
- ai-infra-research: AI industry research, companies, models, investment
- geopolitics: conflicts, sanctions, diplomatic events, market impact
- meta-knowledge: KB governance, schema, taxonomy, ingest rules

## Quality rules
- executive_summary must specifically describe this document's content
- key_claims must be concrete factual statements or judgments, not generic statements
- key_questions must reflect real uncertainty or follow-up needs from the content
- tags should be 3-8 short, lowercase, hyphenated terms
- retrieval_scope must include the primary collection
"""


class DistillerError(Exception):
    """Raised when distillation fails or produces unparseable output."""


class Distiller:
    """LLM-based distiller that converts raw content into structured KBDocument metadata.

    Uses Claude to analyze raw content and produce schema-compliant metadata.
    The resulting KBDocument is a scaffold — it requires review before final
    submission to the ingest pipeline.

    Args:
        anthropic_api_key: Anthropic API key.
        model: Claude model to use (default: claude-3-5-sonnet-20241022).
        temperature: LLM temperature (default: 0.1 for consistency).
    """

    def __init__(
        self,
        anthropic_api_key: str,
        model: str = "claude-3-5-sonnet-20241022",
        temperature: float = 0.1,
    ) -> None:
        self._llm = ChatAnthropic(
            api_key=anthropic_api_key,  # type: ignore[call-arg]
            model=model,
            temperature=temperature,
            max_tokens=4096,
        )

    async def distill(
        self,
        raw: RawDocument,
        collection_hint: str | None = None,
        source_system: str = "coq",
    ) -> KBDocument:
        """Distill a RawDocument into a structured KBDocument.

        Calls Claude with the raw content and a structured system prompt.
        Parses the YAML output and constructs a KBDocument scaffold.

        Args:
            raw: The raw L1 document to distill.
            collection_hint: Optional suggested collection name. If provided,
                Claude is nudged toward this collection.
            source_system: Source system label for the resulting document.

        Returns:
            A KBDocument scaffold with LLM-generated metadata.
            The caller should review and validate before ingesting.

        Raises:
            DistillerError: If the LLM response cannot be parsed as valid YAML.
        """
        user_content = self._build_user_message(raw, collection_hint)

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=user_content),
        ]

        logger.info("Distilling document from URI: %s", raw.uri)
        response = await self._llm.ainvoke(messages)
        response_text = str(response.content)

        parsed = self._parse_yaml_response(response_text)
        doc = self._build_kb_document(parsed, raw, source_system)

        logger.info(
            "Distilled document: collection='%s', title='%s'",
            doc.collection.value,
            doc.title,
        )
        return doc

    def distill_sync(
        self,
        raw: RawDocument,
        collection_hint: str | None = None,
        source_system: str = "coq",
    ) -> KBDocument:
        """Synchronous wrapper around distill()."""
        import asyncio

        return asyncio.run(self.distill(raw, collection_hint, source_system))

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_user_message(raw: RawDocument, collection_hint: str | None) -> str:
        hint_text = f"\n\nSuggested collection: {collection_hint}" if collection_hint else ""
        title_hint = ""
        if raw.metadata.get("title"):
            title_hint = f"\n\nSource title: {raw.metadata['title']}"

        content_preview = raw.content[:8000] if len(raw.content) > 8000 else raw.content

        return (
            f"Please distill the following content into structured knowledge base metadata."
            f"{hint_text}{title_hint}\n\n"
            f"Source URI: {raw.uri}\n\n"
            f"---\n\n{content_preview}"
        )

    @staticmethod
    def _parse_yaml_response(response_text: str) -> dict[str, Any]:
        """Extract and parse the YAML block from the LLM response."""
        # Extract content between ```yaml and ```
        match = re.search(r"```yaml\s*\n(.*?)```", response_text, re.DOTALL)
        if not match:
            # Try without language specifier
            match = re.search(r"```\s*\n(.*?)```", response_text, re.DOTALL)

        if not match:
            raise DistillerError(
                f"LLM response did not contain a ```yaml``` block. "
                f"Response preview: {response_text[:500]!r}"
            )

        yaml_text = match.group(1)
        try:
            parsed = yaml.safe_load(yaml_text)
        except yaml.YAMLError as exc:
            raise DistillerError(f"Failed to parse YAML from LLM response: {exc}") from exc

        if not isinstance(parsed, dict):
            raise DistillerError(
                f"Expected YAML dict, got {type(parsed).__name__}"
            )

        return parsed

    @staticmethod
    def _build_kb_document(
        parsed: dict[str, Any],
        raw: RawDocument,
        source_system: str,
    ) -> KBDocument:
        """Build a KBDocument from parsed YAML + raw document metadata."""
        now = datetime.now(timezone.utc)

        # Resolve collection
        collection_str = str(parsed.get("collection", "meta-knowledge")).strip()
        try:
            collection = CollectionName(collection_str)
        except ValueError:
            logger.warning(
                "LLM suggested invalid collection '%s', falling back to meta-knowledge",
                collection_str,
            )
            collection = CollectionName.META_KNOWLEDGE

        # Build entities list
        raw_entities = parsed.get("entities", []) or []
        entities: list[Entity] = []
        for e in raw_entities:
            if isinstance(e, dict):
                try:
                    entities.append(
                        Entity(
                            name=str(e.get("name", "")),
                            type=EntityType(str(e.get("type", "concept"))),
                        )
                    )
                except (ValueError, KeyError):
                    pass

        # Ensure retrieval_scope includes primary collection
        retrieval_scope = parsed.get("retrieval_scope", []) or []
        if collection.value not in retrieval_scope:
            retrieval_scope = [collection.value] + list(retrieval_scope)

        # Generate a draft doc_id
        source_slug = re.sub(r"[^a-z0-9]+", "-", raw.uri.lower())[-40:]
        date_str = now.strftime("%Y%m%d")
        doc_id = f"coq-{collection.value}-{date_str}-{str(uuid4())[:8]}"

        return KBDocument(
            schema_version="1.0",
            doc_id=doc_id,
            title=str(parsed.get("title", "Untitled"))[:120],
            domain=str(parsed.get("domain", collection.value)),
            subtopic=str(parsed.get("subtopic", "general")),
            collection=collection,
            source_system=source_system,  # type: ignore[arg-type]
            source_uri=raw.uri,
            author=str(raw.metadata.get("author", "")),
            created_at=raw.fetched_at,
            updated_at=now,
            ingest_run_id="pending",
            parent_doc_id=None,
            language=parsed.get("language", "zh"),  # type: ignore[arg-type]
            doc_type=parsed.get("doc_type", "note"),  # type: ignore[arg-type]
            time_sensitivity=parsed.get("time_sensitivity", "low"),  # type: ignore[arg-type]
            confidence=parsed.get("confidence", "medium"),  # type: ignore[arg-type]
            tags=[str(t) for t in (parsed.get("tags") or [])],
            entities=entities,
            executive_summary=str(parsed.get("executive_summary", "")),
            key_claims=[str(c) for c in (parsed.get("key_claims") or [])],
            key_questions=[str(q) for q in (parsed.get("key_questions") or [])],
            related_docs=[],
            retrieval_scope=[str(s) for s in retrieval_scope],
            chunk_strategy=parsed.get("chunk_strategy", "hybrid"),  # type: ignore[arg-type]
            embedding_status="pending",
            review_status="draft",
            content=raw.content,
        )


def uuid4() -> uuid.UUID:
    return uuid.uuid4()
