from pathlib import Path
from types import SimpleNamespace
from typing import Any

import vcr

from devtool_scout.cache import CacheManager
from devtool_scout.config import Settings
from devtool_scout.tools.firecrawl import FirecrawlService
from devtool_scout.tools.retrieval import RetrievalService
from devtool_scout.tools.retrieval_types import ScrapedPage, SearchResponse, SearchResult
from devtool_scout.tools.scraper import TrafilaturaScraper
from devtool_scout.tools.search import DuckDuckGoSearch


class FakeSearch:
    def __init__(self, response: SearchResponse) -> None:
        self.response = response
        self.calls = 0

    def search(self, query: str, limit: int = 5) -> SearchResponse:
        self.calls += 1
        return self.response


class FakeScraper:
    def __init__(self, markdown: str = "# Page", error: str | None = None) -> None:
        self.markdown = markdown
        self.error = error
        self.calls = 0

    def scrape(self, url: str) -> ScrapedPage:
        self.calls += 1
        return ScrapedPage(
            provider="fake",
            url=url,
            markdown=self.markdown,
            error=self.error,
        )


def _settings(tmp_path: Any, provider: str = "free") -> Settings:
    return Settings(
        devtool_scout_offline=False,
        retrieval_provider=provider,  # type: ignore[arg-type]
        cache_dir=str(tmp_path / "cache"),
        request_timeout_seconds=1,
    )


def _service(tmp_path: Any, search: Any, scraper: Any, provider: str = "free") -> RetrievalService:
    settings = _settings(tmp_path, provider)
    return RetrievalService(
        settings=settings,
        cache=CacheManager(str(tmp_path / "cache")),
        search_client=search,
        scraper=scraper,
    )


def test_retrieval_search_deduplicates_and_caches(tmp_path: Any) -> None:
    search = FakeSearch(
        SearchResponse(
            provider="fake",
            results=[
                SearchResult(title="A", url="https://example.com/page#top"),
                SearchResult(title="A duplicate", url="https://EXAMPLE.com/page"),
            ],
        )
    )
    service = _service(tmp_path, search, FakeScraper())

    first = service.search("test query", 5)
    second = service.search("test query", 5)

    assert len(first.results) == 1
    assert first.results[0].url == "https://example.com/page"
    assert len(second.results) == 1
    assert search.calls == 1


def test_retrieval_search_preserves_provider_error(tmp_path: Any) -> None:
    search = FakeSearch(SearchResponse(provider="fake", error="search_provider_error: unavailable"))
    service = _service(tmp_path, search, FakeScraper())

    response = service.search("test query", 5)

    assert response.results == []
    assert response.error == "search_provider_error: unavailable"


def test_retrieval_scrape_caches_by_normalized_url(tmp_path: Any) -> None:
    scraper = FakeScraper(markdown="# Cached page" + " body" * 60)
    service = _service(tmp_path, FakeSearch(SearchResponse(provider="fake")), scraper)

    first = service.scrape("https://EXAMPLE.com/page#section")
    second = service.scrape("https://example.com/page")

    assert first.markdown.startswith("# Cached page")
    assert second.markdown == first.markdown
    assert scraper.calls == 1


def test_duckduckgo_search_maps_and_deduplicates(monkeypatch: Any) -> None:
    client = DuckDuckGoSearch(timeout_seconds=1)
    monkeypatch.setattr(
        client,
        "_request",
        lambda query, limit: [
            {"title": "One", "href": "https://example.com/a#x", "body": "first"},
            {"title": "Duplicate", "url": "https://example.com/a", "snippet": "dupe"},
            {"title": "No URL"},
        ],
    )

    response = client.search("query", 5)

    assert response.error is None
    assert len(response.results) == 1
    assert response.results[0].url == "https://example.com/a"
    assert response.results[0].snippet == "first"


def test_scraper_distinguishes_empty_content(monkeypatch: Any) -> None:
    scraper = TrafilaturaScraper(timeout_seconds=1)
    monkeypatch.setattr(scraper, "_request", lambda url: "<html><body></body></html>")
    monkeypatch.setattr("devtool_scout.tools.scraper.trafilatura.extract", lambda *a, **k: "")

    page = scraper.scrape("https://example.com")

    assert page.markdown == ""
    assert page.error == "empty_content"


def test_firecrawl_search_does_not_mutate_query() -> None:
    class FakeFirecrawlApp:
        def __init__(self) -> None:
            self.queries: list[str] = []

        def search(self, query: str, **kwargs: Any) -> Any:
            self.queries.append(query)
            return SimpleNamespace(
                data=[
                    {
                        "url": "https://example.com",
                        "metadata": {"title": "Example"},
                        "markdown": "Example result",
                    }
                ]
            )

    service = FirecrawlService.__new__(FirecrawlService)
    service.app = FakeFirecrawlApp()

    response = service.search_typed("exact query", 1)

    assert service.app.queries == ["exact query"]
    assert response.error is None
    assert response.results[0].url == "https://example.com"


def test_retrieval_stats_track_fallback_and_cache(tmp_path: Any) -> None:
    failing_search = FakeSearch(
        SearchResponse(provider="fake", error="search_provider_error: down")
    )

    class FakeFirecrawl:
        def search_typed(self, query: str, limit: int = 5) -> SearchResponse:
            return SearchResponse(
                provider="firecrawl",
                results=[SearchResult(title="FC", url="https://fc.example.com")],
            )

        def scrape_typed(self, url: str) -> ScrapedPage:
            return ScrapedPage(provider="firecrawl", url=url, markdown="# fc")

    service = RetrievalService(
        settings=_settings(tmp_path, "auto"),
        cache=CacheManager(str(tmp_path / "cache")),
        search_client=failing_search,
        scraper=FakeScraper(),
        firecrawl=FakeFirecrawl(),  # type: ignore[arg-type]
    )

    first = service.search("q", 3)
    second = service.search("q", 3)

    assert first.results[0].url == "https://fc.example.com/"
    assert second.results[0].url == "https://fc.example.com/"
    stats = service.stats.snapshot()
    assert stats["searches"] == 2
    assert stats["cache_misses"] == 1
    assert stats["cache_hits"] == 1
    assert stats["provider_failures"] == 1
    assert stats["provider_fallbacks"] == 1


def test_scraper_replays_recorded_http_response() -> None:
    cassette = Path(__file__).parent / "cassettes" / "example_scrape.yaml"
    with vcr.use_cassette(str(cassette), record_mode="none"):
        page = TrafilaturaScraper(timeout_seconds=10, max_tokens=300).scrape("https://example.com/")

    assert page.error is None
    assert "documentation examples" in page.markdown
