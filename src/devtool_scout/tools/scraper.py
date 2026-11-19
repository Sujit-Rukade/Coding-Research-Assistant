import httpx
import structlog
import trafilatura
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from ..utils import is_safe_fetch_url, normalize_url, truncate_text
from .retrieval_types import ScrapedPage

logger = structlog.get_logger(__name__)


class TrafilaturaScraper:
    def __init__(self, timeout_seconds: float = 30.0, max_tokens: int = 6_000) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125 Safari/537.36"
            )
        }

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=0.5, max=5),
        reraise=True,
    )
    def _request(self, url: str) -> str:
        if not is_safe_fetch_url(url):
            raise ValueError(f"refused unsafe fetch target: {url}")
        response = httpx.get(
            url,
            timeout=self.timeout_seconds,
            headers=self.headers,
            follow_redirects=True,
        )
        if not is_safe_fetch_url(str(response.url)):
            raise ValueError(f"redirect landed on unsafe host: {response.url}")
        response.raise_for_status()
        content = response.content
        if len(content) > 4_000_000:
            raise ValueError("response body exceeds 4MB cap")
        return content.decode(response.encoding or "utf-8", errors="replace")

    def scrape(self, url: str) -> ScrapedPage:
        normalized_url = normalize_url(url)
        try:
            html = self._request(normalized_url)
            extracted = trafilatura.extract(
                html,
                output_format="markdown",
                include_links=True,
                include_images=False,
                favor_precision=True,
            )
        except Exception as exc:
            logger.warning("free_scrape_failed", url=normalized_url, error=str(exc))
            return ScrapedPage(
                provider="trafilatura",
                url=normalized_url,
                error=f"scrape_provider_error: {exc}",
            )

        markdown = truncate_text(extracted or "", self.max_tokens).strip()
        if not markdown:
            return ScrapedPage(
                provider="trafilatura",
                url=normalized_url,
                error="empty_content",
            )
        return ScrapedPage(provider="trafilatura", url=normalized_url, markdown=markdown)
