from typing import Any

import structlog
from ddgs import DDGS
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from ..utils import normalize_url
from .retrieval_types import SearchResponse, SearchResult

logger = structlog.get_logger(__name__)


class DuckDuckGoSearch:
    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = max(1, int(timeout_seconds))

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=0.5, max=5),
        reraise=True,
    )
    def _request(self, query: str, limit: int) -> list[dict[str, Any]]:
        with DDGS(timeout=self.timeout_seconds) as ddgs:
            return list(ddgs.text(query, max_results=limit))

    def search(self, query: str, limit: int = 5) -> SearchResponse:
        try:
            rows = self._request(query, limit)
        except Exception as exc:
            logger.warning("ddg_search_failed", query=query, error=str(exc))
            return SearchResponse(provider="ddgs", error=f"search_provider_error: {exc}")

        results: list[SearchResult] = []
        seen_urls: set[str] = set()
        for row in rows:
            url = str(row.get("href") or row.get("url") or "").strip()
            if not url:
                continue
            normalized = normalize_url(url)
            if normalized in seen_urls:
                continue
            seen_urls.add(normalized)
            results.append(
                SearchResult(
                    title=str(row.get("title") or ""),
                    url=normalized,
                    snippet=str(row.get("body") or row.get("snippet") or ""),
                )
            )
        return SearchResponse(provider="ddgs", results=results)
