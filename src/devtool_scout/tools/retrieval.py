import hashlib
import threading
from types import SimpleNamespace
from typing import Any, Protocol, cast

import structlog

from ..cache import CacheManager, get_cache
from ..config import Settings, get_settings
from ..utils import normalize_url, url_hash
from .firecrawl import FirecrawlService
from .retrieval_types import ScrapedPage, SearchResponse, SearchResult
from .scraper import TrafilaturaScraper
from .search import DuckDuckGoSearch

logger = structlog.get_logger(__name__)


class RetrievalStats:
    """Thread-safe counters for retrieval observability."""

    _FIELDS = (
        "searches",
        "scrapes",
        "cache_hits",
        "cache_misses",
        "provider_failures",
        "provider_fallbacks",
        "empty_results",
    )

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.searches = 0
        self.scrapes = 0
        self.cache_hits = 0
        self.cache_misses = 0
        self.provider_failures = 0
        self.provider_fallbacks = 0
        self.empty_results = 0

    def incr(self, name: str) -> None:
        with self._lock:
            setattr(self, name, getattr(self, name) + 1)

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return {name: int(getattr(self, name)) for name in self._FIELDS}


class RetrievalProvider(Protocol):
    provider_name: str

    def search(self, query: str, limit: int = 5) -> SearchResponse: ...

    def scrape(self, url: str) -> ScrapedPage: ...


class FreeRetrievalProvider:
    provider_name = "free"

    def __init__(self, search_client: Any, scraper: Any) -> None:
        self.search_client = search_client
        self.scraper = scraper

    def search(self, query: str, limit: int = 5) -> SearchResponse:
        return cast(SearchResponse, self.search_client.search(query, limit))

    def scrape(self, url: str) -> ScrapedPage:
        return cast(ScrapedPage, self.scraper.scrape(url))


class FirecrawlRetrievalProvider:
    provider_name = "firecrawl"

    def __init__(self, client: FirecrawlService) -> None:
        self.client = client

    def search(self, query: str, limit: int = 5) -> SearchResponse:
        return self.client.search_typed(query, limit)

    def scrape(self, url: str) -> ScrapedPage:
        return self.client.scrape_typed(url)


class RetrievalService:
    def __init__(
        self,
        settings: Settings | None = None,
        cache: CacheManager | None = None,
        search_client: Any | None = None,
        scraper: Any | None = None,
        firecrawl: FirecrawlService | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.cache = cache or get_cache(
            self.settings.cache_dir, self.settings.cache_ttl_seconds
        )
        free_provider = FreeRetrievalProvider(
            search_client
            or DuckDuckGoSearch(timeout_seconds=self.settings.request_timeout_seconds),
            scraper or TrafilaturaScraper(timeout_seconds=self.settings.request_timeout_seconds),
        )

        firecrawl_provider: FirecrawlRetrievalProvider | None = None
        if self.settings.retrieval_provider != "free":
            try:
                firecrawl_provider = FirecrawlRetrievalProvider(
                    firecrawl or FirecrawlService(api_key=self.settings.firecrawl_api_key)
                )
            except Exception as exc:
                logger.info("firecrawl_unavailable", error=str(exc))

        providers: list[RetrievalProvider] = [free_provider]
        if firecrawl_provider is not None:
            if self.settings.retrieval_provider == "firecrawl":
                providers.insert(0, firecrawl_provider)
            else:
                providers.append(firecrawl_provider)
        self.providers = providers
        self.stats = RetrievalStats()

    @staticmethod
    def _deduplicate(response: SearchResponse) -> SearchResponse:
        seen_urls: set[str] = set()
        results: list[SearchResult] = []
        for result in response.results:
            normalized = normalize_url(result.url)
            if normalized in seen_urls:
                continue
            seen_urls.add(normalized)
            results.append(result.model_copy(update={"url": normalized}))
        return response.model_copy(update={"results": results})

    def search(self, query: str, limit: int | None = None) -> SearchResponse:
        self.stats.incr("searches")
        result_limit = limit or self.settings.search_results_limit
        key_hash = hashlib.sha256(f"{query}:{result_limit}".encode()).hexdigest()
        cache_key = f"retrieval:search:{key_hash}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            try:
                self.stats.incr("cache_hits")
                return SearchResponse.model_validate(cached)
            except Exception:  # corrupt/stale cache entry: treat as a miss
                self.cache.cache.delete(cache_key)
        self.stats.incr("cache_misses")

        last_error: str | None = None
        for index, provider in enumerate(self.providers):
            response = provider.search(query, result_limit)
            response = self._deduplicate(response)
            if response.results:
                if index > 0:
                    self.stats.incr("provider_fallbacks")
                self.cache.set(cache_key, response.model_dump(mode="json"))
                return response
            if response.error:
                self.stats.incr("provider_failures")
                last_error = response.error

        response = SearchResponse(
            provider="retrieval",
            error=last_error,
        )
        if response.error is None:
            self.stats.incr("empty_results")
            self.cache.set(cache_key, response.model_dump(mode="json"), ttl_seconds=300)
        return response

    def scrape(self, url: str) -> ScrapedPage:
        self.stats.incr("scrapes")
        normalized = normalize_url(url)
        cache_key = f"retrieval:scrape:{url_hash(normalized)}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            try:
                self.stats.incr("cache_hits")
                return ScrapedPage.model_validate(cached)
            except Exception:  # corrupt/stale cache entry: treat as a miss
                self.cache.cache.delete(cache_key)
        self.stats.incr("cache_misses")

        last_error: str | None = None
        for index, provider in enumerate(self.providers):
            page = provider.scrape(normalized)
            page = page.model_copy(update={"url": normalize_url(page.url)})
            if page.markdown:
                if index > 0:
                    self.stats.incr("provider_fallbacks")
                if len(page.markdown.strip()) >= 200:
                    self.cache.set(cache_key, page.model_dump(mode="json"))
                return page
            if page.error:
                self.stats.incr("provider_failures")
                last_error = page.error

        return ScrapedPage(
            provider="retrieval",
            url=normalized,
            error=last_error or "empty_content",
        )

    def search_companies(self, query: str, num_results: int = 5) -> Any:
        response = self.search(query, num_results)
        data = [result.model_dump(mode="json") for result in response.results]
        return SimpleNamespace(data=data)

    def scrape_company_pages(self, url: str) -> Any | None:
        page = self.scrape(url)
        if not page.markdown:
            return None
        return SimpleNamespace(markdown=page.markdown)


class OfflineRetrievalService:
    def __init__(self) -> None:
        self.stats = RetrievalStats()

    def search(self, query: str, limit: int = 5) -> SearchResponse:
        self.stats.incr("searches")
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
        self.stats.incr("scrapes")
        return ScrapedPage(
            provider="offline",
            url=normalize_url(url),
            markdown=(
                "# ToolAlpha\n"
                "Freemium developer tool with a Python SDK, REST API, and GitHub integration."
            ),
        )
