"""Local file system source adapter.

Reads local .md files. If the file has valid YAML frontmatter it is returned
as-is for direct use by the ingest pipeline. If it has no frontmatter, a draft
RawDocument is returned for the Distiller to process.
"""

from __future__ import annotations

import logging
from pathlib import Path

import frontmatter

from coq.sources.base import RawDocument, SourceAdapter

logger = logging.getLogger(__name__)


class LocalFileSource(SourceAdapter):
    """Source adapter for local Markdown files.

    Supports two modes:
    - Structured: file has YAML frontmatter → metadata passed through to RawDocument
    - Unstructured: no frontmatter → content treated as raw L1 input for distillation

    Args:
        root_dir: Optional base directory. If provided, URIs are resolved
            relative to this path.
    """

    source_system = "manual"

    def __init__(self, root_dir: Path | None = None) -> None:
        self.root_dir = root_dir

    async def fetch(self, uri: str) -> RawDocument:
        """Read a local .md file and return a RawDocument.

        Args:
            uri: Absolute or relative path to the Markdown file.

        Returns:
            RawDocument with file content and any parsed frontmatter metadata.

        Raises:
            FileNotFoundError: If the file does not exist.
            ValueError: If the file is not a .md file.
        """
        path = self._resolve_path(uri)

        if not path.exists():
            raise FileNotFoundError(f"Local file not found: {path}")
        if path.suffix.lower() != ".md":
            raise ValueError(f"LocalFileSource only supports .md files, got: {path.suffix}")

        try:
            post = frontmatter.load(str(path))
            has_frontmatter = bool(post.metadata)
        except Exception as exc:
            logger.warning("Could not parse YAML frontmatter in '%s': %s", path, exc)
            has_frontmatter = False
            post = frontmatter.Post(path.read_text(encoding="utf-8"))

        metadata = dict(post.metadata) if has_frontmatter else {}
        metadata["_has_frontmatter"] = has_frontmatter
        metadata["_local_path"] = str(path)

        logger.debug(
            "Loaded local file '%s' (frontmatter=%s, content_len=%d)",
            path,
            has_frontmatter,
            len(post.content),
        )

        return RawDocument(
            content=post.content,
            uri=str(path),
            metadata=metadata,
        )

    def _resolve_path(self, uri: str) -> Path:
        path = Path(uri)
        if not path.is_absolute() and self.root_dir is not None:
            path = self.root_dir / path
        return path
