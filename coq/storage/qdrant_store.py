"""Qdrant vector store — the sole write interface for the knowledge base.

All reads and writes to Qdrant go through this class. Per ingest_contract_v1.md:
only the ingest pipeline may write to Qdrant.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from coq.config import Settings
from coq.ingest.chunker import Chunk
from coq.schemas.document import KBDocument

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """A single result returned from a Qdrant similarity search."""

    doc_id: str
    chunk_index: int
    chunk_type: str
    chunk_text: str
    score: float
    payload: dict = field(default_factory=dict)


class QdrantStore:
    """Manages Qdrant collections and document chunk storage.

    Acts as the sole interface between the ingest pipeline and Qdrant.
    Enforces the payload contract from ingest_contract_v1.md section 10.

    Args:
        settings: Application settings (contains qdrant_url and qdrant_api_key).
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = QdrantClient(
            url=str(settings.qdrant_url),
            api_key=settings.qdrant_api_key,
        )

    def ensure_collection(
        self,
        name: str,
        vector_size: int = 1536,
        distance: qmodels.Distance = qmodels.Distance.COSINE,
    ) -> None:
        """Create a Qdrant collection if it does not already exist.

        Per ingest_contract_v1.md section 11, collection names must exactly
        match the taxonomy_v1.md freeze list. No typo-tolerance.

        Args:
            name: Collection name (must be a valid CollectionName value).
            vector_size: Embedding dimension (default: 1536 for text-embedding-3-small).
            distance: Distance metric (default: COSINE).
        """
        existing = {c.name for c in self._client.get_collections().collections}
        if name in existing:
            logger.debug("Collection '%s' already exists — skipping creation", name)
            return

        logger.info("Creating Qdrant collection '%s' (dim=%d)", name, vector_size)
        self._client.create_collection(
            collection_name=name,
            vectors_config=qmodels.VectorParams(size=vector_size, distance=distance),
        )

    def upsert_chunks(
        self,
        doc: KBDocument,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> int:
        """Upsert all chunks for a document into Qdrant.

        Point IDs follow the contract: ``{doc_id}_{chunk_index}``.
        Payloads include all doc metadata plus per-chunk fields.

        Args:
            doc: The source KBDocument (provides metadata for all payloads).
            chunks: Chunk objects from the Chunker.
            embeddings: Parallel list of embedding vectors (same length as chunks).

        Returns:
            Number of points successfully upserted.

        Raises:
            ValueError: If chunks and embeddings have different lengths.
        """
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"chunks ({len(chunks)}) and embeddings ({len(embeddings)}) must have equal length"
            )
        if not chunks:
            return 0

        collection_name = doc.collection.value
        self.ensure_collection(collection_name, vector_size=len(embeddings[0]))

        # Build base metadata payload (shared across all chunks for this doc)
        base_payload: dict = {
            "doc_id": doc.doc_id,
            "title": doc.title,
            "collection": doc.collection.value,
            "domain": doc.domain,
            "subtopic": doc.subtopic,
            "source_system": doc.source_system,
            "source_uri": doc.source_uri,
            "author": doc.author,
            "created_at": doc.created_at.isoformat(),
            "updated_at": doc.updated_at.isoformat(),
            "language": doc.language,
            "doc_type": doc.doc_type,
            "time_sensitivity": doc.time_sensitivity,
            "confidence": doc.confidence,
            "tags": doc.tags,
            # Entities simplified to name array per ingest_contract_v1.md section 10
            "entities": [e.name for e in doc.entities],
            "content_hash": doc.content_hash,
            "ingest_run_id": doc.ingest_run_id,
            "review_status": doc.review_status,
        }

        points: list[qmodels.PointStruct] = []
        for chunk, embedding in zip(chunks, embeddings):
            # Point ID: deterministic from doc_id + chunk_index
            point_id = self._make_point_id(doc.doc_id, chunk.chunk_index)
            payload = {
                **base_payload,
                "chunk_index": chunk.chunk_index,
                "chunk_type": chunk.chunk_type,
                "chunk_text": chunk.text,
            }
            points.append(
                qmodels.PointStruct(id=point_id, vector=embedding, payload=payload)
            )

        self._client.upsert(collection_name=collection_name, points=points, wait=True)
        logger.info(
            "Upserted %d chunks for doc '%s' into collection '%s'",
            len(points),
            doc.doc_id,
            collection_name,
        )
        return len(points)

    def search(
        self,
        collection: str,
        query_embedding: list[float],
        top_k: int = 5,
        filter_payload: dict | None = None,
    ) -> list[SearchResult]:
        """Search a collection for semantically similar chunks.

        Args:
            collection: Target Qdrant collection name.
            query_embedding: Query vector (same dimension as stored vectors).
            top_k: Number of results to return.
            filter_payload: Optional Qdrant filter dict (match conditions).

        Returns:
            List of SearchResult objects sorted by descending similarity score.
        """
        qdrant_filter = None
        if filter_payload:
            must_conditions = [
                qmodels.FieldCondition(
                    key=k, match=qmodels.MatchValue(value=v)
                )
                for k, v in filter_payload.items()
            ]
            qdrant_filter = qmodels.Filter(must=must_conditions)

        results = self._client.search(
            collection_name=collection,
            query_vector=query_embedding,
            limit=top_k,
            query_filter=qdrant_filter,
            with_payload=True,
        )

        search_results: list[SearchResult] = []
        for hit in results:
            payload = hit.payload or {}
            search_results.append(
                SearchResult(
                    doc_id=payload.get("doc_id", ""),
                    chunk_index=payload.get("chunk_index", 0),
                    chunk_type=payload.get("chunk_type", ""),
                    chunk_text=payload.get("chunk_text", ""),
                    score=hit.score,
                    payload=payload,
                )
            )

        return search_results

    def delete_doc(self, collection: str, doc_id: str) -> int:
        """Delete all chunks belonging to a document from a collection.

        Args:
            collection: Target Qdrant collection name.
            doc_id: The doc_id whose chunks should be deleted.

        Returns:
            Number of points deleted (may be 0 if doc was not in collection).
        """
        result = self._client.delete(
            collection_name=collection,
            points_selector=qmodels.FilterSelector(
                filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="doc_id", match=qmodels.MatchValue(value=doc_id)
                        )
                    ]
                )
            ),
            wait=True,
        )
        deleted = getattr(result, "deleted", 0) or 0
        logger.info(
            "Deleted %s points for doc '%s' from collection '%s'",
            deleted,
            doc_id,
            collection,
        )
        return int(deleted)

    def doc_exists(self, collection: str, doc_id: str, content_hash: str) -> bool:
        """Check if a document with the given content_hash already exists in Qdrant.

        Used for idempotency: if True, the document does not need re-indexing.

        Args:
            collection: Target collection name.
            doc_id: Document identifier.
            content_hash: SHA-256 hash of the document content.

        Returns:
            True if at least one chunk for this doc_id + content_hash exists.
        """
        try:
            results = self._client.scroll(
                collection_name=collection,
                scroll_filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="doc_id", match=qmodels.MatchValue(value=doc_id)
                        ),
                        qmodels.FieldCondition(
                            key="content_hash", match=qmodels.MatchValue(value=content_hash)
                        ),
                    ]
                ),
                limit=1,
                with_payload=False,
                with_vectors=False,
            )
            points, _ = results
            return len(points) > 0
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _make_point_id(doc_id: str, chunk_index: int) -> str:
        """Generate a stable, deterministic point ID.

        Format: ``{doc_id}_{chunk_index}``
        """
        return f"{doc_id}_{chunk_index}"
