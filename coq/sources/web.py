"""Web source adapter.

Fetches a URL via httpx and converts the HTML to Markdown using markdownify.
Extracts the page title from <title> or first <h1>.
"""

from __future__ import annotations

import logging
import re

import httpx
from bs4 import BeautifulSoup
from markdownify import markdownify

from coq.sources.base import RawDocument, SourceAdapter

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 30.0
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; CoqKBAgent/0.1; +https://github.com/rushwing/kaigongba-pro)"
    )
}


class WebSource(SourceAdapter):
    """Source adapter for public web pages.

    Fetches HTML, strips boilerplate, and converts to clean Markdown for
    downstream distillation.

    Args:
        timeout: HTTP request timeout in seconds (default: 30).
        headers: HTTP headers to send (default: reasonable User-Agent).
    """

    source_system = "web"

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.timeout = timeout
        self.headers = headers or DEFAULT_HEADERS

    async def fetch(self, uri: str) -> RawDocument:
        """Fetch a web page and convert it to Markdown.

        Args:
            uri: HTTPS/HTTP URL to fetch.

        Returns:
            RawDocument with Markdown content and extracted metadata.

        Raises:
            httpx.HTTPStatusError: If the server returns a non-2xx status.
            httpx.RequestError: On network-level errors.
        """
        logger.info("Fetching web page: %s", uri)
        async with httpx.AsyncClient(
            timeout=self.timeout,
            headers=self.headers,
            follow_redirects=True,
        ) as client:
            response = await client.get(uri)
            response.raise_for_status()

        html = response.text
        soup = BeautifulSoup(html, "html.parser")

        # Extract title
        title = self._extract_title(soup)

        # Remove non-content elements before conversion
        for tag in soup(["script", "style", "nav", "footer", "aside", "form"]):
            tag.decompose()

        # Extract main content if available
        main = soup.find("main") or soup.find("article") or soup.find("body") or soup

        # Convert to Markdown
        markdown = markdownify(str(main), heading_style="ATX", strip=["a"])
        markdown = self._clean_markdown(markdown)

        metadata = {
            "title": title,
            "status_code": response.status_code,
            "content_type": response.headers.get("content-type", ""),
        }

        logger.debug("Fetched '%s' → %d chars Markdown", uri, len(markdown))

        return RawDocument(content=markdown, uri=uri, metadata=metadata)

    @staticmethod
    def _extract_title(soup: BeautifulSoup) -> str:
        """Extract title from <title> tag or first <h1>."""
        title_tag = soup.find("title")
        if title_tag and title_tag.get_text(strip=True):
            return title_tag.get_text(strip=True)
        h1 = soup.find("h1")
        if h1 and h1.get_text(strip=True):
            return h1.get_text(strip=True)
        return ""

    @staticmethod
    def _clean_markdown(text: str) -> str:
        """Remove excessive blank lines from converted Markdown."""
        # Collapse 3+ consecutive blank lines to 2
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()
