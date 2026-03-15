"""Notion source adapter.

Fetches a Notion page via the official notion-client and converts
the block tree to Markdown for downstream distillation.
"""

from __future__ import annotations

import logging
from typing import Any

from notion_client import AsyncClient

from coq.sources.base import RawDocument, SourceAdapter

logger = logging.getLogger(__name__)


class NotionSource(SourceAdapter):
    """Source adapter for Notion pages.

    Uses the official Notion API to retrieve page content and converts
    blocks to Markdown.

    Args:
        api_key: Notion integration token (NOTION_API_KEY).
    """

    source_system = "notion"

    def __init__(self, api_key: str) -> None:
        self._client = AsyncClient(auth=api_key)

    async def fetch(self, uri: str) -> RawDocument:
        """Fetch a Notion page and return its content as Markdown.

        Args:
            uri: Notion page ID (UUID format) or full Notion page URL.
                 URLs are automatically stripped to the page ID.

        Returns:
            RawDocument with Markdown content and page metadata.

        Raises:
            notion_client.APIResponseError: On Notion API errors.
        """
        page_id = self._extract_page_id(uri)
        logger.info("Fetching Notion page: %s", page_id)

        # Fetch page metadata
        page = await self._client.pages.retrieve(page_id=page_id)

        # Fetch all blocks
        blocks = await self._get_all_blocks(page_id)

        # Extract title
        title = self._extract_title(page)

        # Convert blocks to Markdown
        markdown = self._blocks_to_markdown(blocks)

        metadata: dict[str, Any] = {
            "title": title,
            "notion_page_id": page_id,
            "created_time": page.get("created_time", ""),
            "last_edited_time": page.get("last_edited_time", ""),
        }

        logger.debug(
            "Fetched Notion page '%s' → %d chars Markdown", page_id, len(markdown)
        )

        return RawDocument(content=markdown, uri=uri, metadata=metadata)

    async def _get_all_blocks(self, block_id: str) -> list[dict[str, Any]]:
        """Recursively fetch all blocks for a page, handling pagination."""
        blocks: list[dict[str, Any]] = []
        cursor: str | None = None

        while True:
            kwargs: dict[str, Any] = {"block_id": block_id}
            if cursor:
                kwargs["start_cursor"] = cursor

            response = await self._client.blocks.children.list(**kwargs)
            results = response.get("results", [])
            blocks.extend(results)

            # Recursively fetch children
            for block in results:
                if block.get("has_children"):
                    child_blocks = await self._get_all_blocks(block["id"])
                    block["_children"] = child_blocks

            if not response.get("has_more"):
                break
            cursor = response.get("next_cursor")

        return blocks

    def _blocks_to_markdown(self, blocks: list[dict[str, Any]], depth: int = 0) -> str:
        """Convert a list of Notion blocks to Markdown text."""
        lines: list[str] = []
        indent = "  " * depth

        for block in blocks:
            block_type = block.get("type", "")
            block_data = block.get(block_type, {})

            line = self._block_to_line(block_type, block_data, indent)
            if line is not None:
                lines.append(line)

            # Recurse into children
            children = block.get("_children", [])
            if children:
                child_md = self._blocks_to_markdown(children, depth + 1)
                if child_md:
                    lines.append(child_md)

        return "\n".join(lines)

    @staticmethod
    def _block_to_line(
        block_type: str, block_data: dict[str, Any], indent: str
    ) -> str | None:
        """Convert a single block to a Markdown line."""
        rich_texts = block_data.get("rich_text", [])
        text = "".join(rt.get("plain_text", "") for rt in rich_texts)

        match block_type:
            case "heading_1":
                return f"# {text}"
            case "heading_2":
                return f"## {text}"
            case "heading_3":
                return f"### {text}"
            case "paragraph":
                return text if text else ""
            case "bulleted_list_item":
                return f"{indent}- {text}"
            case "numbered_list_item":
                return f"{indent}1. {text}"
            case "quote":
                return f"> {text}"
            case "code":
                language = block_data.get("language", "")
                return f"```{language}\n{text}\n```"
            case "divider":
                return "---"
            case "callout":
                return f"> **Note:** {text}"
            case "toggle":
                return f"**{text}**"
            case _:
                # Return text content for unknown block types, if any
                return text if text else None

    @staticmethod
    def _extract_title(page: dict[str, Any]) -> str:
        """Extract the page title from Notion page metadata."""
        props = page.get("properties", {})
        for prop_name in ("title", "Title", "Name", "name"):
            prop = props.get(prop_name, {})
            if prop.get("type") == "title":
                title_parts = prop.get("title", [])
                return "".join(rt.get("plain_text", "") for rt in title_parts)
        return ""

    @staticmethod
    def _extract_page_id(uri: str) -> str:
        """Extract Notion page ID from a URL or return the raw ID."""
        # Handle full Notion URLs: strip to last 32-char hex segment
        if "notion.so" in uri:
            # e.g. https://www.notion.so/Title-abc123def456...
            parts = uri.rstrip("/").split("/")
            last_part = parts[-1]
            # Page ID is last 32 hex chars (possibly after a dash)
            segments = last_part.split("-")
            return segments[-1]
        # Assume raw page ID
        return uri.replace("-", "")
