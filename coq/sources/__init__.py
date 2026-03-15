"""Source adapters for fetching raw documents from various systems."""

from coq.sources.base import RawDocument, SourceAdapter
from coq.sources.local import LocalFileSource
from coq.sources.notion import NotionSource
from coq.sources.web import WebSource

__all__ = [
    "RawDocument",
    "SourceAdapter",
    "LocalFileSource",
    "NotionSource",
    "WebSource",
]
