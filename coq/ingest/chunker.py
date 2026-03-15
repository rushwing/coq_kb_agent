"""Strategy-based document chunker.

Implements the three chunking strategies defined in ingest_contract_v1.md section 9:
- summary_first: executive_summary → key_claims → content sections
- claims_first: key_claims → executive_summary → content sections
- hybrid: summary + claims interleaved + content sections
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from coq.schemas.document import KBDocument

ChunkType = Literal["summary", "claim", "content"]

# Rough character-to-token ratio estimate (1 token ≈ 4 chars for mixed zh/en)
CHARS_PER_TOKEN = 4


@dataclass
class Chunk:
    """A single indexable chunk derived from a KBDocument."""

    text: str
    chunk_index: int
    chunk_type: ChunkType
    doc_id: str = ""
    metadata: dict = field(default_factory=dict)

    @property
    def estimated_tokens(self) -> int:
        return len(self.text) // CHARS_PER_TOKEN


class Chunker:
    """Splits a KBDocument into indexable chunks using the doc's chunk_strategy.

    Args:
        max_chunk_tokens: Approximate maximum token count per chunk (default 800).
            Content chunks exceeding this limit are split at paragraph boundaries.
    """

    def __init__(self, max_chunk_tokens: int = 800) -> None:
        self.max_chunk_tokens = max_chunk_tokens
        self._max_chars = max_chunk_tokens * CHARS_PER_TOKEN

    def chunk(self, doc: KBDocument) -> list[Chunk]:
        """Chunk a document according to its chunk_strategy.

        Args:
            doc: The validated KBDocument to chunk.

        Returns:
            Ordered list of Chunk objects ready for embedding.
        """
        strategy = doc.chunk_strategy
        if strategy == "summary_first":
            chunks = self._summary_first(doc)
        elif strategy == "claims_first":
            chunks = self._claims_first(doc)
        else:  # hybrid
            chunks = self._hybrid(doc)

        # Assign sequential indices and doc_id
        for i, chunk in enumerate(chunks):
            chunk.chunk_index = i
            chunk.doc_id = doc.doc_id

        return chunks

    # ------------------------------------------------------------------
    # Strategy implementations
    # ------------------------------------------------------------------

    def _summary_first(self, doc: KBDocument) -> list[Chunk]:
        """summary_first: executive_summary → key_claims batch → content paragraphs.

        Best for: architecture docs, method guides, stable knowledge.
        """
        chunks: list[Chunk] = []
        idx = 0

        # 1. Executive summary as a high-weight anchor chunk
        if doc.executive_summary.strip():
            summary_text = f"[Summary] {doc.title}\n\n{doc.executive_summary.strip()}"
            chunks.append(Chunk(text=summary_text, chunk_index=idx, chunk_type="summary"))
            idx += 1

        # 2. Key claims — batch into chunks up to max size
        if doc.key_claims:
            for claim_chunk_text in self._batch_claims(doc.key_claims):
                chunks.append(Chunk(text=claim_chunk_text, chunk_index=idx, chunk_type="claim"))
                idx += 1

        # 3. Content body paragraphs
        for content_chunk in self._split_content(doc.content):
            chunks.append(Chunk(text=content_chunk, chunk_index=idx, chunk_type="content"))
            idx += 1

        return chunks

    def _claims_first(self, doc: KBDocument) -> list[Chunk]:
        """claims_first: each key_claim individually → summary → content paragraphs.

        Best for: research docs, dense argument docs, comparison analyses.
        """
        chunks: list[Chunk] = []
        idx = 0

        # 1. Each key claim as its own chunk for high recall
        for claim in doc.key_claims:
            claim_text = f"[Claim] {claim.strip()}"
            chunks.append(Chunk(text=claim_text, chunk_index=idx, chunk_type="claim"))
            idx += 1

        # 2. Executive summary as a overview/context chunk
        if doc.executive_summary.strip():
            summary_text = f"[Summary] {doc.title}\n\n{doc.executive_summary.strip()}"
            chunks.append(Chunk(text=summary_text, chunk_index=idx, chunk_type="summary"))
            idx += 1

        # 3. Content body paragraphs
        for content_chunk in self._split_content(doc.content):
            chunks.append(Chunk(text=content_chunk, chunk_index=idx, chunk_type="content"))
            idx += 1

        return chunks

    def _hybrid(self, doc: KBDocument) -> list[Chunk]:
        """hybrid: summary → claims batched → content paragraphs.

        Best for: mixed content with both overview and detailed arguments.
        """
        chunks: list[Chunk] = []
        idx = 0

        # 1. Summary chunk
        if doc.executive_summary.strip():
            summary_text = f"[Summary] {doc.title}\n\n{doc.executive_summary.strip()}"
            chunks.append(Chunk(text=summary_text, chunk_index=idx, chunk_type="summary"))
            idx += 1

        # 2. Claims batched (not individually as in claims_first)
        if doc.key_claims:
            for claim_chunk_text in self._batch_claims(doc.key_claims):
                chunks.append(Chunk(text=claim_chunk_text, chunk_index=idx, chunk_type="claim"))
                idx += 1

        # 3. Content sections
        for content_chunk in self._split_content(doc.content):
            chunks.append(Chunk(text=content_chunk, chunk_index=idx, chunk_type="content"))
            idx += 1

        return chunks

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _batch_claims(self, claims: list[str]) -> list[str]:
        """Group claims into batches that fit within max_chunk_tokens."""
        batches: list[str] = []
        current_lines: list[str] = ["[Key Claims]"]
        current_len = len("[Key Claims]")

        for claim in claims:
            line = f"- {claim.strip()}"
            if current_len + len(line) > self._max_chars and len(current_lines) > 1:
                batches.append("\n".join(current_lines))
                current_lines = ["[Key Claims (continued)]"]
                current_len = len(current_lines[0])
            current_lines.append(line)
            current_len += len(line)

        if len(current_lines) > 1:
            batches.append("\n".join(current_lines))

        return batches

    def _split_content(self, content: str) -> list[str]:
        """Split Markdown content body at paragraph/heading boundaries.

        Returns chunks that respect the max_chunk_tokens limit.
        """
        if not content.strip():
            return []

        # Split on double newline (paragraph breaks) or headings
        paragraphs = re.split(r"\n{2,}|(?=\n#{1,6} )", content)
        paragraphs = [p.strip() for p in paragraphs if p.strip()]

        chunks: list[str] = []
        current_parts: list[str] = []
        current_len = 0

        for para in paragraphs:
            if current_len + len(para) > self._max_chars and current_parts:
                chunks.append("\n\n".join(current_parts))
                current_parts = []
                current_len = 0

            # Single paragraph exceeds limit — include it as its own chunk
            if len(para) > self._max_chars:
                if current_parts:
                    chunks.append("\n\n".join(current_parts))
                    current_parts = []
                    current_len = 0
                # Split oversized paragraph at sentence boundaries
                chunks.extend(self._split_oversized(para))
                continue

            current_parts.append(para)
            current_len += len(para)

        if current_parts:
            chunks.append("\n\n".join(current_parts))

        return chunks

    def _split_oversized(self, text: str) -> list[str]:
        """Split a single oversized paragraph at sentence boundaries."""
        # Split on Chinese/English sentence terminators
        sentences = re.split(r"(?<=[。！？.!?])\s*", text)
        chunks: list[str] = []
        current_parts: list[str] = []
        current_len = 0

        for sentence in sentences:
            if not sentence.strip():
                continue
            if current_len + len(sentence) > self._max_chars and current_parts:
                chunks.append(" ".join(current_parts))
                current_parts = []
                current_len = 0
            current_parts.append(sentence)
            current_len += len(sentence)

        if current_parts:
            chunks.append(" ".join(current_parts))

        return chunks if chunks else [text[: self._max_chars]]
