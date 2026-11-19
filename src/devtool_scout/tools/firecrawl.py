from types import SimpleNamespace
from typing import Any

import structlog
from firecrawl import FirecrawlApp, ScrapeOptions
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from ..config import get_settings
from .retrieval_types import ScrapedPage, SearchResponse, SearchResult

logger = structlog.get_logger(__name__)

# Auth/quota errors are not transient — retrying them burns quota and delays
# the provider-fallback path for no benefit.
_NON_RETRYABLE_PATTERNS = ("401", "402", "403", "404", "unauthorized", "forbidden", "api key", "apikey")


def _is_retryable(exc: BaseException) -> bool:
    status = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if status is not None:
        try:
            return int(status) >= 500 or int(status) == 429
        except (TypeError, ValueError):
            pass
    message = str(exc).lower()
    return not any(pattern in message for pattern in _NON_RETRYABLE_PATTERNS)



class FirecrawlService:
    def __init__(self, api_key: str | None = None) -> None:
        resolved_api_key = api_key or get_settings().firecrawl_api_key
        if not resolved_api_key:
            raise ValueError("Missing FIRECRAWL_API_KEY environment variable")
        self.app = FirecrawlApp(api_key=resolved_api_key)
        self._unavailable = False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=0.5, max=5),
        retry=retry_if_exception(_is_retryable),
        reraise=True,
    )
    def search(self, query: str, limit: int = 5) -> Any:
        self._guard()
        try:
            return self.app.search(
                query=query,
                limit=limit,
                scrape_options=ScrapeOptions(formats=["markdown"]),
            )
        except Exception as exc:
            self._mark_dead(exc)
            raise

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=0.5, max=5),
        retry=retry_if_exception(_is_retryable),
        reraise=True,
    )
    def scrape(self, url: str) -> Any:
        self._guard()
        try:
            return self.app.scrape_url(url, formats=["markdown"])
        except Exception as exc:
            self._mark_dead(exc)
            raise

    def _guard(self) -> None:
        if getattr(self, "_unavailable", False):
            raise RuntimeError("firecrawl disabled after non-retryable error")

    def _mark_dead(self, exc: Exception) -> None:
        if not _is_retryable(exc):
            self._unavailable = True
            logger.warning("firecrawl_disabled", error=str(exc))

    def search_companies(self, query: str, num_results: int = 5) -> Any:
        try:
            return self.search(query, num_results)
        except Exception as exc:
            logger.warning("firecrawl_search_failed", query=query, error=str(exc))
            return SimpleNamespace(data=[])

    def scrape_company_pages(self, url: str) -> Any | None:
        try:
            return self.scrape(url)
        except Exception as exc:
            logger.warning("firecrawl_scrape_failed", url=url, error=str(exc))
            return None

    def search_typed(self, query: str, limit: int = 5) -> SearchResponse:
        try:
            raw = self.search(query, limit)
        except Exception as exc:
            return SearchResponse(
                provider="firecrawl",
                error=f"search_provider_error: {exc}",
            )

        data = getattr(raw, "data", raw if isinstance(raw, list) else [])
        results: list[SearchResult] = []
        for item in data or []:
            if isinstance(item, dict):
                url = str(item.get("url") or "")
                metadata = item.get("metadata") or {}
                title = str(metadata.get("title") or item.get("title") or "")
                snippet = str(item.get("description") or item.get("markdown") or "")
            else:
                url = str(getattr(item, "url", "") or "")
                metadata = getattr(item, "metadata", {}) or {}
                title = str(getattr(metadata, "title", "") or getattr(item, "title", ""))
                snippet = str(getattr(item, "description", "") or getattr(item, "markdown", ""))
            if url:
                results.append(SearchResult(title=title, url=url, snippet=snippet))
        return SearchResponse(provider="firecrawl", results=results)

    def scrape_typed(self, url: str) -> ScrapedPage:
        try:
            page = self.scrape(url)
        except Exception as exc:
            return ScrapedPage(
                provider="firecrawl",
                url=url,
                error=f"scrape_provider_error: {exc}",
            )
        markdown = getattr(page, "markdown", "") if page else ""
        if not markdown:
            return ScrapedPage(provider="firecrawl", url=url, error="empty_content")
        return ScrapedPage(provider="firecrawl", url=url, markdown=markdown)


class OfflineFirecrawlService:
    def search_companies(self, query: str, num_results: int = 5) -> Any:
        return SimpleNamespace(
            data=[
                {
                    "url": "https://example.com/toolalpha",
                    "metadata": {"title": "ToolAlpha"},
                    "markdown": "ToolAlpha is a freemium developer tool.",
                }
            ]
        )

    def scrape_company_pages(self, url: str) -> Any:
        return SimpleNamespace(
            markdown=(
                "# ToolAlpha\n"
                "Freemium developer tool with a Python SDK, REST API, and GitHub integration."
            )
        )

    def search(self, query: str, limit: int = 5) -> SearchResponse:
        return SearchResponse(
            provider="offline",
            results=[
                SearchResult(
                    title="ToolAlpha",
                    url="https://example.com/toolalpha",
                    snippet="ToolAlpha is a freemium developer tool.",
                )
            ],
        )

    def scrape(self, url: str) -> ScrapedPage:
        return ScrapedPage(
            provider="offline",
            url=url,
            markdown=(
                "# ToolAlpha\n"
                "Freemium developer tool with a Python SDK, REST API, and GitHub integration."
            ),
        )
