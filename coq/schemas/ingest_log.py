"""Ingest log entry schema for tracking pipeline runs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class IngestLogEntry(BaseModel):
    """Records the outcome of processing a single document through the ingest pipeline."""

    ingest_run_id: str = Field(..., description="UUID identifying the ingest run batch")
    doc_id: str = Field(..., description="Document identifier that was processed")
    collection: str = Field(..., description="Target collection the document was routed to")
    status: Literal["success", "failed", "skipped"] = Field(
        ..., description="Outcome of the ingest attempt"
    )
    error_message: str | None = Field(
        None, description="Error details if status is 'failed'"
    )
    processed_at: datetime = Field(
        ..., description="Timestamp when this document was processed"
    )
    chunks_written: int = Field(
        0, ge=0, description="Number of chunks successfully upserted to Qdrant"
    )
    source_file: str = Field("", description="Path to the source Markdown file")
    embedding_model: str = Field(
        "", description="Name of the embedding model used"
    )
