from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str | None = None
    google_api_key: str | None = None
    firecrawl_api_key: str | None = None
    github_token: str | None = None

    gemini_model: str = "gemini-3.8-flash"
    llm_provider: str = "google_genai"
    llm_temperature: float = 0.0
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2
    llm_requests_per_minute: float = 0.0

    devtool_scout_offline: bool = False
    log_level: str = "INFO"
    cache_dir: str = ".cache/devtool_scout"
    cache_ttl_seconds: int = 86_400
    request_timeout_seconds: float = 30.0
    retrieval_provider: Literal["auto", "free", "firecrawl"] = "auto"
    search_results_limit: int = 5
    checkpoint_db: str = ".cache/devtool_scout/checkpoints.sqlite"
    max_research_attempts: int = 2
    api_max_jobs: int = 500
    api_max_concurrent_jobs: int = 4
    min_evidence_score: float = 0.6

    @property
    def google_key(self) -> str | None:
        return self.gemini_api_key or self.google_api_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
