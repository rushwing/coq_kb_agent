"""Abstract base class for source adapters.

All source adapters produce a RawDocument (L1), which the Distiller then
converts into a KBDocument (L2). Adapters never write to Qdrant directly.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class RawDocument:
    """L1 raw document fetched from an external source.

    Not yet validated against schema_v1; used as input to the Distiller.
    """

    content: str
    uri: str
    metadata: dict = field(default_factory=dict)
    fetched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SourceAdapter(ABC):
    """Abstract base class for all source adapters.

    Subclasses implement fetch() and to_kb_document() for their specific
    source system (Notion, web, local filesystem, etc.).
    """

    #: Must match an allowed source_system value in schema_v1.md
    source_system: str = ""

    @abstractmethod
    async def fetch(self, uri: str) -> RawDocument:
        """Fetch raw content from the given URI.

        Args:
            uri: Source-system-specific identifier (URL, Notion page ID,
                 local file path, etc.).

        Returns:
            RawDocument containing raw text content and source metadata.
        """
        ...

    def fetch_sync(self, uri: str) -> RawDocument:
        """Synchronous wrapper around fetch()."""
        import asyncio

        return asyncio.run(self.fetch(uri))
