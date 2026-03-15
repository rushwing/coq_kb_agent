"""KBDocument — the core schema for L2 distilled knowledge base documents.

Maps exactly to schema_v1.md. All documents entering the Qdrant vector layer
must be validated against this model.
"""

import hashlib
from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from coq.schemas.collections import CollectionName


class EntityType(str, Enum):
    """Allowed entity types per taxonomy_v1.md section 6."""

    PRODUCT = "product"
    COMPANY = "company"
    PERSON = "person"
    CONCEPT = "concept"
    REGION = "region"
    FRAMEWORK = "framework"
    PROTOCOL = "protocol"
    TOOL = "tool"
    REPOSITORY = "repository"
    MARKET_THEME = "market-theme"
    EVENT = "event"


class Entity(BaseModel):
    """A named entity extracted from document content."""

    name: str = Field(..., min_length=1, description="Entity name")
    type: EntityType = Field(..., description="Entity type from the allowed taxonomy")


class KBDocument(BaseModel):
    """L2 distilled knowledge base document.

    Represents a single document in the knowledge base. The YAML frontmatter
    fields are modelled here; `content` holds the raw Markdown body (not in YAML).

    Required fields follow schema_v1.md section 5.
    """

    # Schema version
    schema_version: str = Field("1.0", description="Schema version — fixed at '1.0' for v1")

    # Identity
    doc_id: str = Field(..., min_length=1, description="Globally unique document identifier")
    title: str = Field(..., min_length=1, max_length=120, description="Document title")

    # Classification
    domain: str = Field(..., min_length=1, description="High-level domain (e.g. 'openclaw')")
    subtopic: str = Field(
        ..., min_length=1, description="Sub-topic within collection (kebab-case)"
    )
    collection: CollectionName = Field(..., description="Target Qdrant collection")

    # Provenance
    source_system: Literal["notion", "coq", "web", "manual"] = Field(
        ..., description="Origin system for this document"
    )
    source_uri: str = Field(..., min_length=1, description="URI of the original source")
    author: str = Field("", description="Document author (may be empty)")

    # Timestamps — stored as datetime, serialised as ISO-8601
    created_at: datetime = Field(..., description="Original creation timestamp (ISO-8601)")
    updated_at: datetime = Field(..., description="Last modification timestamp (ISO-8601)")

    # Ingest tracking
    ingest_run_id: str = Field(
        "", description="ID of the ingest run that last processed this doc"
    )
    parent_doc_id: str | None = Field(
        None, description="Parent doc_id if this is a derived document"
    )

    # Content metadata
    language: Literal["zh", "en", "mixed"] = Field(
        "zh", description="Primary language of the document"
    )
    doc_type: Literal["note", "summary", "article", "research", "chat_brainstorm", "guide"] = (
        Field(..., description="Document type classification")
    )
    time_sensitivity: Literal["low", "medium", "high"] = Field(
        "low", description="How time-sensitive the content is"
    )
    confidence: Literal["low", "medium", "high"] = Field(
        "medium", description="Confidence level in the content accuracy"
    )

    # Semantic metadata
    tags: list[str] = Field(
        default_factory=list, description="Short, reusable topic/entity/task tags"
    )
    entities: list[Entity] = Field(
        default_factory=list, description="Named entities extracted from the document"
    )

    # Distilled content
    executive_summary: str = Field(
        "", description="2-8 sentence summary of the document's core content"
    )
    key_claims: list[str] = Field(
        default_factory=list, description="Key factual claims or judgments (at least 1)"
    )
    key_questions: list[str] = Field(
        default_factory=list,
        description="Open questions, boundary cases, or follow-up verification points",
    )

    # Relations and retrieval
    related_docs: list[str] = Field(
        default_factory=list, description="doc_ids of related documents"
    )
    retrieval_scope: list[str] = Field(
        default_factory=list,
        description="Collections to include when retrieving (must include primary collection)",
    )

    # Processing state
    chunk_strategy: Literal["summary_first", "claims_first", "hybrid"] = Field(
        "hybrid", description="Chunking strategy for embedding"
    )
    embedding_status: Literal["pending", "done", "failed"] = Field(
        "pending", description="Current embedding/indexing state"
    )
    review_status: Literal["draft", "reviewed", "approved"] = Field(
        "draft", description="Human review state"
    )

    # Body content (not serialised into YAML frontmatter)
    content: str = Field(
        "", description="Full Markdown body of the document (not stored in YAML frontmatter)"
    )

    @field_validator("schema_version")
    @classmethod
    def validate_schema_version(cls, v: str) -> str:
        if not v.startswith("1."):
            raise ValueError(f"Unsupported schema_version '{v}'. This ingest script supports 1.x only.")
        return v

    @field_validator("retrieval_scope")
    @classmethod
    def validate_retrieval_scope_not_empty(cls, v: list[str]) -> list[str]:
        # Validated against collection in model_validator below
        return v

    @model_validator(mode="after")
    def validate_retrieval_scope_contains_collection(self) -> "KBDocument":
        col_value = self.collection.value
        if self.retrieval_scope and col_value not in self.retrieval_scope:
            raise ValueError(
                f"retrieval_scope must include the primary collection '{col_value}'. "
                f"Got: {self.retrieval_scope}"
            )
        return self

    @property
    def content_hash(self) -> str:
        """SHA-256 hash of the document content body.

        Used for idempotency checks: if the hash matches an existing Qdrant
        record, the document can be skipped during re-ingest.
        """
        return hashlib.sha256(self.content.encode("utf-8")).hexdigest()

    def frontmatter_dict(self) -> dict:  # type: ignore[return]
        """Return a dict suitable for writing back as YAML frontmatter.

        Excludes `content` (body) and formats datetimes as ISO strings.
        """
        data = self.model_dump(exclude={"content"})
        # Convert datetime objects to ISO strings
        data["created_at"] = self.created_at.isoformat()
        data["updated_at"] = self.updated_at.isoformat()
        # Convert enum values to their string values
        data["collection"] = self.collection.value
        data["entities"] = [
            {"name": e.name, "type": e.type.value} for e in self.entities
        ]
        return data
