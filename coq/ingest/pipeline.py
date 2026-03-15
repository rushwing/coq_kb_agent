"""IngestPipeline — the main entry point for ingesting documents into Qdrant.

Orchestrates: read → validate → idempotency check → chunk → embed → upsert →
write-back → log. Implements the contract defined in specs/ingest_contract_v1.md.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import frontmatter

from coq.config import Settings
from coq.ingest.chunker import Chunker
from coq.ingest.embedder import Embedder
from coq.ingest.validator import DocumentValidator, ValidationError
from coq.schemas.document import KBDocument
from coq.schemas.ingest_log import IngestLogEntry
from coq.storage.qdrant_store import QdrantStore

logger = logging.getLogger(__name__)


class IngestPipeline:
    """Full ingest pipeline for knowledge base documents.

    Reads a Markdown file with YAML frontmatter, validates it, checks
    idempotency, chunks and embeds it, upserts to Qdrant, writes back
    the embedding status, and logs the result.

    Args:
        settings: Application configuration.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._validator = DocumentValidator()
        self._chunker = Chunker()
        self._embedder = Embedder(
            api_key=settings.openai_api_key or "",
            model=settings.embedding_model,
        )
        self._store = QdrantStore(settings)
        self._ingest_run_id = str(uuid4())

    def run(self, path: Path) -> IngestLogEntry:
        """Run the full ingest pipeline for a single Markdown file.

        Steps:
            1. Parse YAML frontmatter + Markdown body
            2. Validate against schema_v1
            3. Check idempotency (skip if content_hash matches Qdrant)
            4. Chunk by chunk_strategy
            5. Embed chunks
            6. Upsert to Qdrant
            7. Write back embedding_status + ingest_run_id to file
            8. Write log entry

        Args:
            path: Path to the .md file to ingest.

        Returns:
            IngestLogEntry describing the outcome.
        """
        return asyncio.run(self._run_async(path))

    async def run_async(self, path: Path) -> IngestLogEntry:
        """Async version of run()."""
        return await self._run_async(path)

    def run_batch(self, paths: list[Path]) -> list[IngestLogEntry]:
        """Run the pipeline over a batch of files.

        Failures in individual files are caught and recorded; they do not
        abort the batch. Per ingest_contract_v1.md section 15, non-retryable
        errors are recorded and skipped.

        Args:
            paths: List of .md file paths to process.

        Returns:
            List of IngestLogEntry, one per file.
        """
        return asyncio.run(self._run_batch_async(paths))

    async def run_batch_async(self, paths: list[Path]) -> list[IngestLogEntry]:
        """Async version of run_batch()."""
        return await self._run_batch_async(paths)

    # ------------------------------------------------------------------
    # Internal async implementation
    # ------------------------------------------------------------------

    async def _run_async(self, path: Path) -> IngestLogEntry:
        processed_at = datetime.now(timezone.utc)
        log_entry = IngestLogEntry(
            ingest_run_id=self._ingest_run_id,
            doc_id="",
            collection="",
            status="failed",
            error_message=None,
            processed_at=processed_at,
            source_file=str(path),
            embedding_model=self._settings.embedding_model,
        )

        try:
            # Step 1: Parse frontmatter + body
            doc = self._parse_file(path)
            log_entry.doc_id = doc.doc_id
            log_entry.collection = doc.collection.value

            # Step 2: Validate
            try:
                self._validator.validate_strict(doc)
            except ValidationError as exc:
                logger.error("Validation failed for '%s': %s", path, exc)
                log_entry.status = "failed"
                log_entry.error_message = str(exc)
                self._write_log(log_entry)
                return log_entry

            # Step 3: Idempotency check
            if self._store.doc_exists(doc.collection.value, doc.doc_id, doc.content_hash):
                logger.info(
                    "Skipping '%s' — content hash unchanged in Qdrant", doc.doc_id
                )
                log_entry.status = "skipped"
                self._write_log(log_entry)
                return log_entry

            # Step 4: Chunk
            chunks = self._chunker.chunk(doc)
            if not chunks:
                logger.warning("No chunks produced for '%s' — skipping", doc.doc_id)
                log_entry.status = "skipped"
                log_entry.error_message = "Chunker produced 0 chunks"
                self._write_log(log_entry)
                return log_entry

            # Step 5: Embed
            texts = [c.text for c in chunks]
            embeddings = await self._embedder.embed(texts)

            # Step 6: Upsert — set ingest_run_id before writing
            doc = doc.model_copy(update={"ingest_run_id": self._ingest_run_id})
            n_written = self._store.upsert_chunks(doc, chunks, embeddings)

            # Step 7: Write back status
            self._write_back_status(path, doc.doc_id, "done", self._ingest_run_id)

            # Step 8: Log
            log_entry.status = "success"
            log_entry.chunks_written = n_written
            logger.info(
                "Ingested '%s' → %d chunks into '%s'",
                doc.doc_id,
                n_written,
                doc.collection.value,
            )

        except ValidationError as exc:
            log_entry.status = "failed"
            log_entry.error_message = str(exc)
            logger.error("Validation error for '%s': %s", path, exc)

        except Exception as exc:  # noqa: BLE001
            log_entry.status = "failed"
            log_entry.error_message = f"{type(exc).__name__}: {exc}"
            logger.exception("Unexpected error ingesting '%s'", path)
            # Attempt to write back failed status
            try:
                if log_entry.doc_id:
                    self._write_back_status(
                        path, log_entry.doc_id, "failed", self._ingest_run_id
                    )
            except Exception:  # noqa: BLE001
                pass

        self._write_log(log_entry)
        return log_entry

    async def _run_batch_async(self, paths: list[Path]) -> list[IngestLogEntry]:
        results: list[IngestLogEntry] = []
        for path in paths:
            entry = await self._run_async(path)
            results.append(entry)
        return results

    # ------------------------------------------------------------------
    # File I/O helpers
    # ------------------------------------------------------------------

    def _parse_file(self, path: Path) -> KBDocument:
        """Parse a Markdown file with YAML frontmatter into a KBDocument.

        Args:
            path: Path to the .md file.

        Returns:
            KBDocument with content set to the Markdown body.

        Raises:
            ValidationError: If the frontmatter is invalid or missing required fields.
        """
        if not path.exists():
            raise ValidationError(f"File not found: {path}")
        if path.suffix.lower() != ".md":
            raise ValidationError(f"Expected a .md file, got: {path.suffix}")

        try:
            post = frontmatter.load(str(path))
        except Exception as exc:
            raise ValidationError(f"Failed to parse YAML frontmatter: {exc}") from exc

        metadata = dict(post.metadata)
        content = post.content

        # Use validate_frontmatter for combined parse + validate
        doc = self._validator.validate_frontmatter(metadata)
        # Attach the Markdown body
        return doc.model_copy(update={"content": content})

    def _write_back_status(
        self, path: Path, doc_id: str, status: str, run_id: str
    ) -> None:
        """Write embedding_status and ingest_run_id back into the file's frontmatter.

        Per ingest_contract_v1.md section 14. Modifies the file in-place.

        Args:
            path: Path to the .md file.
            doc_id: Document identifier (for logging).
            status: New embedding_status value ('done' or 'failed').
            run_id: The current ingest_run_id.
        """
        try:
            post = frontmatter.load(str(path))
            post.metadata["embedding_status"] = status
            post.metadata["ingest_run_id"] = run_id
            post.metadata["updated_at"] = datetime.now(timezone.utc).isoformat()

            frontmatter.dump(post, str(path))
            logger.debug("Wrote back status '%s' for doc '%s'", status, doc_id)
        except Exception as exc:
            logger.warning(
                "Could not write back status for '%s': %s", path, exc
            )

    def _write_log(self, entry: IngestLogEntry) -> None:
        """Append an IngestLogEntry to the JSONL log file."""
        log_dir = self._settings.ingest_log_dir
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "ingest_runs.jsonl"

        try:
            with log_file.open("a", encoding="utf-8") as f:
                f.write(entry.model_dump_json() + "\n")
        except OSError as exc:
            logger.warning("Failed to write log entry: %s", exc)
