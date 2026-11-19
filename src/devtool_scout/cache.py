from functools import lru_cache
from typing import Any

from diskcache import Cache

from .config import get_settings


class CacheManager:
    def __init__(self, cache_dir: str, default_ttl_seconds: int = 86_400) -> None:
        self.default_ttl_seconds = default_ttl_seconds
        self.cache = Cache(cache_dir)

    def get(self, key: str) -> Any | None:
        return self.cache.get(key)

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        expire = ttl_seconds if ttl_seconds is not None else self.default_ttl_seconds
        self.cache.set(key, value, expire=expire)

    def clear(self) -> None:
        self.cache.clear()

    def close(self) -> None:
        self.cache.close()


@lru_cache
def get_cache(
    cache_dir: str | None = None, ttl_seconds: int | None = None
) -> CacheManager:
    settings = get_settings()
    return CacheManager(
        cache_dir or settings.cache_dir,
        ttl_seconds or settings.cache_ttl_seconds,
    )
