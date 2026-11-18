"""Cold-vs-warm retrieval cache benchmark (no LLM calls).

Measures the cache exactly where it operates: `RetrievalService.search` and
`RetrievalService.scrape`. Leg A runs against an empty cache dir (all misses,
real provider calls); leg B repeats the identical workload against the same
cache dir (all hits). Because cache state is the only difference, the delta in
latency and provider call counts is attributable to the cache itself.

Usage:
    uv run python -m devtool_scout.evals.cache_bench --output evals/live/cache-ab
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..cache import CacheManager
from ..config import get_settings
from ..tools.retrieval import RetrievalService
from .instrumentation import git_commit, percentile

DEFAULT_TOOLS = [
    "FastAPI", "Qdrant", "Clerk", "Datadog", "GitHub Actions", "SQLAlchemy",
    "Traefik", "Pytest", "Celery", "Render", "React", "PostgreSQL",
]

POLITENESS_SECONDS = 0.4


def _run_leg(service: RetrievalService, queries: list[str], polite: bool) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for query in queries:
        start = time.perf_counter()
        response = service.search(query, limit=5)
        search_ms = (time.perf_counter() - start) * 1000
        calls.append(
            {
                "op": "search",
                "query": query,
                "duration_ms": round(search_ms, 1),
                "results": len(response.results),
            }
        )
        if polite:
            time.sleep(POLITENESS_SECONDS)
        for result in response.results[:2]:
            start = time.perf_counter()
            page = service.scrape(result.url)
            scrape_ms = (time.perf_counter() - start) * 1000
            calls.append(
                {
                    "op": "scrape",
                    "url": result.url,
                    "duration_ms": round(scrape_ms, 1),
                    "success": page.markdown is not None and page.error is None,
                }
            )
            if polite:
                time.sleep(POLITENESS_SECONDS)
    return calls


def _leg_summary(calls: list[dict[str, Any]], stats_before: dict[str, int], stats_after: dict[str, int]) -> dict[str, Any]:
    delta = {key: stats_after.get(key, 0) - stats_before.get(key, 0) for key in stats_after}
    durations = [call["duration_ms"] for call in calls]
    scrape_durations = [call["duration_ms"] for call in calls if call["op"] == "scrape"]
    search_durations = [call["duration_ms"] for call in calls if call["op"] == "search"]
    return {
        "calls": len(calls),
        "cache_hits": delta.get("cache_hits", 0),
        "cache_misses": delta.get("cache_misses", 0),
        "provider_failures": delta.get("provider_failures", 0),
        "provider_fallbacks": delta.get("provider_fallbacks", 0),
        "searches": delta.get("searches", 0),
        "scrapes": delta.get("scrapes", 0),
        "mean_ms": round(sum(durations) / len(durations), 1) if durations else None,
        "p50_ms": percentile(durations, 50),
        "search_mean_ms": round(sum(search_durations) / len(search_durations), 1)
        if search_durations
        else None,
        "scrape_mean_ms": round(sum(scrape_durations) / len(scrape_durations), 1)
        if scrape_durations
        else None,
    }


def run_benchmark(tools: list[str], cache_dir: str, output_dir: Path) -> dict[str, Any]:
    settings = get_settings()
    cache = CacheManager(cache_dir)
    service = RetrievalService(settings=settings, cache=cache)
    queries = [f"{tool} official site" for tool in tools]

    before = service.stats.snapshot()
    cold_calls = _run_leg(service, queries, polite=True)
    mid = service.stats.snapshot()
    warm_calls = _run_leg(service, queries, polite=False)
    after = service.stats.snapshot()

    cold = _leg_summary(cold_calls, before, mid)
    warm = _leg_summary(warm_calls, mid, after)

    # `searches`/`scrapes` count method invocations (incremented before the cache
    # check), so a cache miss — not a method call — is what reaches a provider.
    provider_calls_cold = cold["cache_misses"]
    provider_calls_warm = warm["cache_misses"]
    calls_avoided_pct = (
        round(100.0 * (provider_calls_cold - provider_calls_warm) / provider_calls_cold, 1)
        if provider_calls_cold
        else None
    )
    latency_reduction_pct = (
        round(100.0 * (cold["mean_ms"] - warm["mean_ms"]) / cold["mean_ms"], 1)
        if cold["mean_ms"]
        else None
    )

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "git_commit": git_commit(),
        "cache_dir": cache_dir,
        "retrieval_provider": settings.retrieval_provider,
        "tools": tools,
        "legs": {"cold": cold, "warm": warm},
        "delta": {
            "provider_calls_cold": provider_calls_cold,
            "provider_calls_warm": provider_calls_warm,
            "provider_calls_avoided_pct": calls_avoided_pct,
            "mean_latency_reduction_pct": latency_reduction_pct,
        },
        "calls": {"cold": cold_calls, "warm": warm_calls},
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    md = [
        "# Retrieval cache A/B benchmark",
        "",
        f"- Generated at: `{report['generated_at']}`",
        f"- Git commit: `{report['git_commit']}`",
        f"- Retrieval provider: `{settings.retrieval_provider}`",
        f"- Workload: {len(queries)} searches + up to 2 scrapes each, run twice on one cache dir",
        "",
        "| Metric | Cold | Warm |",
        "|---|---:|---:|",
        f"| Provider calls | {provider_calls_cold} | {provider_calls_warm} |",
        f"| Cache hits | {cold['cache_hits']} | {warm['cache_hits']} |",
        f"| Cache misses | {cold['cache_misses']} | {warm['cache_misses']} |",
        f"| Mean call latency | {cold['mean_ms']}ms | {warm['mean_ms']}ms |",
        f"| p50 call latency | {cold['p50_ms']}ms | {warm['p50_ms']}ms |",
        f"| Search mean | {cold['search_mean_ms']}ms | {warm['search_mean_ms']}ms |",
        f"| Scrape mean | {cold['scrape_mean_ms']}ms | {warm['scrape_mean_ms']}ms |",
        "",
        f"**Provider calls avoided: {calls_avoided_pct}%** — "
        f"**mean latency reduction: {latency_reduction_pct}%**",
    ]
    (output_dir / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    cache.close()
    return report


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Cold-vs-warm retrieval cache benchmark")
    parser.add_argument("--output", default="evals/live/cache-ab")
    parser.add_argument("--tools", type=int, default=len(DEFAULT_TOOLS))
    parser.add_argument(
        "--cache-dir", default=".cache/devtool_scout/cache-bench",
        help="Dedicated bench cache dir (kept for inspection; delete to re-cold).",
    )
    args = parser.parse_args(argv[1:])
    report = run_benchmark(
        DEFAULT_TOOLS[: args.tools], args.cache_dir, Path(args.output)
    )
    delta = report["delta"]
    print(
        f"cold={delta['provider_calls_cold']} calls warm={delta['provider_calls_warm']} "
        f"avoided={delta['provider_calls_avoided_pct']}% "
        f"latency_reduction={delta['mean_latency_reduction_pct']}%"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(__import__("sys").argv))
