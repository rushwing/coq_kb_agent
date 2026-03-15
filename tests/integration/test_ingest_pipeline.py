"""Integration tests for the IngestPipeline.

These tests require a running Qdrant instance (default: http://localhost:6333).
They are automatically skipped if Qdrant is not reachable.

Run: pytest tests/integration/ -v
     (requires ANTHROPIC_API_KEY and OPENAI_API_KEY in environment or .env)
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Qdrant availability check — skip all tests if Qdrant is not reachable
# ---------------------------------------------------------------------------


def _is_qdrant_available() -> bool:
    """Return True if Qdrant is running at the configured URL."""
    try:
        import httpx

        url = os.environ.get("QDRANT_URL", "http://localhost:6333")
        response = httpx.get(f"{url}/healthz", timeout=2.0)
        return response.status_code == 200
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _is_qdrant_available(),
    reason="Qdrant not available at localhost:6333 — skipping integration tests",
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def settings(tmp_path: Path):
    """Settings pointing to a temporary knowledge base and log directory."""
    from coq.config import Settings

    return Settings(
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", "test-key"),
        openai_api_key=os.environ.get("OPENAI_API_KEY", "test-key"),
        qdrant_url=os.environ.get("QDRANT_URL", "http://localhost:6333"),
        kb_root_dir=tmp_path / "knowledge_base",
        ingest_log_dir=tmp_path / "logs",
    )


@pytest.fixture
def sample_md_file(tmp_path: Path) -> Path:
    """Write a valid schema_v1 Markdown file to a temp directory."""
    now = datetime.now(timezone.utc).isoformat()
    collection_dir = tmp_path / "knowledge_base" / "distilled" / "meta-knowledge"
    collection_dir.mkdir(parents=True)
    md_path = collection_dir / "test_integration_doc.md"

    frontmatter = f"""\
---
schema_version: "1.0"
doc_id: "coq-meta-knowledge-test-integration-001"
title: "Integration Test Document"
domain: "meta-knowledge"
subtopic: "testing"
collection: "meta-knowledge"
source_system: "manual"
source_uri: "{md_path}"
author: "pytest"
created_at: "{now}"
updated_at: "{now}"
ingest_run_id: ""
parent_doc_id: null
language: "en"
doc_type: "note"
time_sensitivity: "low"
confidence: "high"
tags:
  - integration-test
  - pytest
  - meta-knowledge
entities:
  - name: "Qdrant"
    type: "tool"
  - name: "pytest"
    type: "tool"
executive_summary: |
  This is an integration test document for the Coq knowledge base agent.
  It verifies the full ingest pipeline from Markdown file to Qdrant.
key_claims:
  - "The ingest pipeline correctly processes schema_v1 documents."
  - "Chunks are upserted to Qdrant with the correct payload structure."
key_questions:
  - "Does the pipeline handle idempotency correctly on re-run?"
related_docs: []
retrieval_scope:
  - meta-knowledge
chunk_strategy: "hybrid"
embedding_status: "pending"
review_status: "draft"
---

## Integration Test Content

This document exists solely for integration testing. It validates that
the IngestPipeline can read, validate, chunk, embed, and upsert a real
Markdown document into Qdrant.

### Key Points

- The pipeline must handle YAML frontmatter correctly.
- Chunks should be stored with doc_id in the payload.
- Re-running should not create duplicate points.
"""
    md_path.write_text(frontmatter, encoding="utf-8")
    return md_path


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestIngestPipelineFull:
    def test_single_file_ingest_succeeds(self, settings, sample_md_file: Path):
        """Full pipeline test: read → validate → chunk → embed → upsert."""
        from coq.ingest.pipeline import IngestPipeline

        pipeline = IngestPipeline(settings)
        log_entry = pipeline.run(sample_md_file)

        assert log_entry.status == "success", (
            f"Expected status='success', got '{log_entry.status}'. "
            f"Error: {log_entry.error_message}"
        )
        assert log_entry.chunks_written > 0, "Expected at least 1 chunk written"
        assert log_entry.doc_id == "coq-meta-knowledge-test-integration-001"
        assert log_entry.collection == "meta-knowledge"

    def test_ingest_writes_back_embedding_status(self, settings, sample_md_file: Path):
        """After successful ingest, embedding_status in the file should be 'done'."""
        import frontmatter

        from coq.ingest.pipeline import IngestPipeline

        pipeline = IngestPipeline(settings)
        pipeline.run(sample_md_file)

        post = frontmatter.load(str(sample_md_file))
        assert post.metadata.get("embedding_status") == "done", (
            f"Expected embedding_status='done', got '{post.metadata.get('embedding_status')}'"
        )

    def test_ingest_writes_log_file(self, settings, sample_md_file: Path):
        """Ingest should create a JSONL log entry in the configured log directory."""
        from coq.ingest.pipeline import IngestPipeline

        pipeline = IngestPipeline(settings)
        pipeline.run(sample_md_file)

        log_file = settings.ingest_log_dir / "ingest_runs.jsonl"
        assert log_file.exists(), f"Log file not found: {log_file}"

        lines = log_file.read_text().strip().splitlines()
        assert len(lines) >= 1, "Expected at least 1 log entry"

        last_entry = json.loads(lines[-1])
        assert last_entry["doc_id"] == "coq-meta-knowledge-test-integration-001"
        assert last_entry["status"] == "success"

    def test_idempotency_second_run_skips(self, settings, sample_md_file: Path):
        """Running the pipeline twice on unchanged content should skip the second run."""
        from coq.ingest.pipeline import IngestPipeline

        pipeline = IngestPipeline(settings)

        first = pipeline.run(sample_md_file)
        assert first.status == "success"

        second = pipeline.run(sample_md_file)
        assert second.status == "skipped", (
            f"Expected second run to be 'skipped', got '{second.status}'"
        )
        assert second.chunks_written == 0

    def test_batch_run_processes_multiple_files(self, settings, sample_md_file: Path, tmp_path: Path):
        """Batch run should process all provided files."""
        # Create a second test file
        collection_dir = tmp_path / "knowledge_base" / "distilled" / "meta-knowledge"
        second_file = collection_dir / "test_integration_doc_2.md"
        now = datetime.now(timezone.utc).isoformat()
        content = f"""\
---
schema_version: "1.0"
doc_id: "coq-meta-knowledge-test-integration-002"
title: "Integration Test Document 2"
domain: "meta-knowledge"
subtopic: "testing"
collection: "meta-knowledge"
source_system: "manual"
source_uri: "{second_file}"
author: "pytest"
created_at: "{now}"
updated_at: "{now}"
ingest_run_id: ""
parent_doc_id: null
language: "en"
doc_type: "note"
time_sensitivity: "low"
confidence: "high"
tags:
  - integration-test
  - batch
entities: []
executive_summary: "Second document for batch ingest testing."
key_claims:
  - "Batch ingest processes multiple files sequentially."
key_questions:
  - "Does batch ingest maintain isolation between files?"
related_docs: []
retrieval_scope:
  - meta-knowledge
chunk_strategy: "hybrid"
embedding_status: "pending"
review_status: "draft"
---

## Batch Test Document 2

Second document for integration testing of batch ingest.
"""
        second_file.write_text(content, encoding="utf-8")

        from coq.ingest.pipeline import IngestPipeline

        pipeline = IngestPipeline(settings)
        results = pipeline.run_batch([sample_md_file, second_file])

        assert len(results) == 2
        statuses = [r.status for r in results]
        # Both should succeed (or first might be skipped if already done above)
        assert all(s in ("success", "skipped") for s in statuses)


class TestIngestPipelineErrorHandling:
    def test_nonexistent_file_returns_failed(self, settings):
        """Pipeline should return a 'failed' entry for non-existent files."""
        from coq.ingest.pipeline import IngestPipeline

        pipeline = IngestPipeline(settings)
        fake_path = Path("/tmp/nonexistent_coq_test_file.md")
        log_entry = pipeline.run(fake_path)

        assert log_entry.status == "failed"
        assert log_entry.error_message is not None

    def test_invalid_schema_returns_failed(self, settings, tmp_path: Path):
        """A file with missing required fields should return 'failed'."""
        from coq.ingest.pipeline import IngestPipeline

        bad_file = tmp_path / "bad_doc.md"
        bad_file.write_text(
            "---\ntitle: Missing Fields\n---\n\nContent here.\n",
            encoding="utf-8",
        )

        pipeline = IngestPipeline(settings)
        log_entry = pipeline.run(bad_file)

        assert log_entry.status == "failed"
        assert log_entry.error_message is not None
