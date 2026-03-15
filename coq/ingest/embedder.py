"""Embedder — async OpenAI text embedding with retry and batch processing."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx
from tenacity import (
    AsyncRetrying,
    RetryError,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

# OpenAI embedding API endpoint
OPENAI_EMBED_URL = "https://api.openai.com/v1/embeddings"

# Default batch size for embedding requests
DEFAULT_BATCH_SIZE = 32


class EmbedderError(Exception):
    """Raised when embedding fails after all retries."""


class Embedder:
    """Async text embedder using the OpenAI embeddings API.

    Uses tenacity for exponential-backoff retry on transient errors.

    Args:
        api_key: OpenAI API key.
        model: Embedding model name (default: text-embedding-3-small).
        batch_size: Number of texts per API request (default: 32).
        max_retries: Maximum retry attempts per batch (default: 3).
        timeout: HTTP request timeout in seconds (default: 60).
    """

    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-3-small",
        batch_size: int = DEFAULT_BATCH_SIZE,
        max_retries: int = 3,
        timeout: float = 60.0,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.batch_size = batch_size
        self.max_retries = max_retries
        self.timeout = timeout

    @property
    def vector_size(self) -> int:
        """Return the embedding dimension for the configured model."""
        dimensions: dict[str, int] = {
            "text-embedding-3-small": 1536,
            "text-embedding-3-large": 3072,
            "text-embedding-ada-002": 1536,
        }
        return dimensions.get(self.model, 1536)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of texts, returning one vector per text.

        Processes texts in batches to respect API rate limits. Each batch
        is retried independently on transient errors.

        Args:
            texts: List of strings to embed. Empty strings are replaced with
                a single space to avoid API errors.

        Returns:
            List of embedding vectors, same length as input texts.

        Raises:
            EmbedderError: If a batch fails after all retries.
        """
        if not texts:
            return []

        # Replace empty strings — OpenAI rejects them
        safe_texts = [t if t.strip() else " " for t in texts]

        # Split into batches
        batches = [
            safe_texts[i : i + self.batch_size]
            for i in range(0, len(safe_texts), self.batch_size)
        ]

        all_embeddings: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for batch_idx, batch in enumerate(batches):
                logger.debug(
                    "Embedding batch %d/%d (%d texts) with model '%s'",
                    batch_idx + 1,
                    len(batches),
                    len(batch),
                    self.model,
                )
                batch_embeddings = await self._embed_batch_with_retry(client, batch)
                all_embeddings.extend(batch_embeddings)

        return all_embeddings

    def embed_sync(self, texts: list[str]) -> list[list[float]]:
        """Synchronous wrapper around the async embed method."""
        return asyncio.run(self.embed(texts))

    async def _embed_batch_with_retry(
        self, client: httpx.AsyncClient, batch: list[str]
    ) -> list[list[float]]:
        """Embed a single batch with exponential-backoff retry."""
        try:
            async for attempt in AsyncRetrying(
                retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.RequestError)),
                stop=stop_after_attempt(self.max_retries),
                wait=wait_exponential(multiplier=1, min=2, max=30),
                reraise=True,
            ):
                with attempt:
                    return await self._call_api(client, batch)
        except RetryError as exc:
            raise EmbedderError(
                f"Embedding failed after {self.max_retries} retries"
            ) from exc

        # Should never reach here, but satisfies type checker
        raise EmbedderError("Unexpected retry loop exit")

    async def _call_api(
        self, client: httpx.AsyncClient, texts: list[str]
    ) -> list[list[float]]:
        """Make a single embedding API call."""
        payload: dict[str, Any] = {
            "input": texts,
            "model": self.model,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        response = await client.post(OPENAI_EMBED_URL, json=payload, headers=headers)
        response.raise_for_status()

        data = response.json()

        # Sort by index to preserve input ordering
        sorted_data = sorted(data["data"], key=lambda x: x["index"])
        return [item["embedding"] for item in sorted_data]
