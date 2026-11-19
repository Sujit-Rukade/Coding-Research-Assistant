import threading
import time
from typing import Any

from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel

from .config import Settings, get_settings


class RateLimiter:
    """Thread-safe pacing that enforces a minimum interval between calls."""

    def __init__(self, min_interval_seconds: float) -> None:
        self._interval = max(0.0, min_interval_seconds)
        self._lock = threading.Lock()
        self._last = 0.0

    def wait(self) -> None:
        if self._interval <= 0:
            return
        with self._lock:
            delay = self._interval - (time.monotonic() - self._last)
            if delay > 0:
                time.sleep(delay)
            self._last = time.monotonic()


_RATE_LIMITERS: dict[float, "RateLimiter"] = {}
_RATE_LIMITERS_LOCK = threading.Lock()


def get_rate_limiter(requests_per_minute: float) -> "RateLimiter":
    """Process-wide limiter keyed by RPM — all agents/jobs share one bucket."""
    with _RATE_LIMITERS_LOCK:
        limiter = _RATE_LIMITERS.get(requests_per_minute)
        if limiter is None:
            limiter = RateLimiter(60.0 / requests_per_minute)
            _RATE_LIMITERS[requests_per_minute] = limiter
        return limiter


class ThrottledStructuredOutput:
    """Structured-output wrapper that paces invokes through a shared limiter."""

    def __init__(self, inner: Any, limiter: RateLimiter) -> None:
        self._inner = inner
        self._limiter = limiter

    def invoke(self, messages: list[BaseMessage], **kwargs: Any) -> Any:
        self._limiter.wait()
        return self._inner.invoke(messages, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class ThrottledLLM:
    """Chat-model wrapper that paces all calls through a shared rate limiter."""

    def __init__(self, inner: Any, limiter: RateLimiter) -> None:
        self._inner = inner
        self._limiter = limiter

    def invoke(self, messages: list[BaseMessage], **kwargs: Any) -> Any:
        self._limiter.wait()
        return self._inner.invoke(messages, **kwargs)

    def with_structured_output(self, schema: type[BaseModel], **kwargs: Any) -> Any:
        return ThrottledStructuredOutput(
            self._inner.with_structured_output(schema, **kwargs),
            self._limiter,
        )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class OfflineStructuredOutput:
    def __init__(self, schema: type[BaseModel]) -> None:
        self.schema = schema

    def invoke(self, messages: list[BaseMessage]) -> BaseModel:
        fields = set(self.schema.model_fields)
        prompt_text = "\n".join(str(message.content) for message in messages)

        if {"sub_questions", "candidate_tools"}.issubset(fields):
            return self.schema(
                sub_questions=[
                    "What problem does the tool solve?",
                    "What is the pricing or free-tier model?",
                    "What developer integrations and APIs does it provide?",
                ],
                candidate_tools=["ToolAlpha", "ToolBeta"],
            )

        if fields == {"citations"}:
            return self.schema(
                citations=[
                    {
                        "id": "C1",
                        "claim": "ToolAlpha has developer-facing API and GitHub integration.",
                        "source_url": "https://example.com/toolalpha",
                        "quote": "Freemium developer tool with a Python SDK, REST API, and GitHub integration.",
                    }
                ]
            )

        if {"recommended_tool", "summary", "sections"}.issubset(fields):
            query = "offline query"
            for line in prompt_text.splitlines():
                if line.startswith("Developer query:"):
                    query = line.split(":", 1)[1].strip()
                    break
            return self.schema(
                query=query,
                recommended_tool="ToolAlpha",
                summary="ToolAlpha is the strongest offline fixture recommendation because it has the clearest developer-facing evidence.",
                sections=[
                    {
                        "title": "Recommendation",
                        "content": "Choose ToolAlpha for the canned offline workflow.",
                        "citation_ids": ["C1"],
                    },
                    {
                        "title": "Evidence",
                        "content": "The fixture cites API and GitHub integration support.",
                        "citation_ids": ["C1"],
                    },
                ],
                citations=[
                    {
                        "id": "C1",
                        "claim": "ToolAlpha has developer-facing API and GitHub integration.",
                        "source_url": "https://example.com/toolalpha",
                        "quote": "Freemium developer tool with a Python SDK, REST API, and GitHub integration.",
                    }
                ],
                metrics={
                    "llm_calls": 4,
                    "retrieval_calls": 3,
                    "github_calls": 2,
                    "critic_iterations": 1,
                },
            )

        values = {
            "pricing_model": "Freemium",
            "is_open_source": True,
            "tech_stack": ["Python", "REST API"],
            "description": "Offline analysis fixture for deterministic runs.",
            "api_available": True,
            "language_support": ["Python"],
            "integration_capabilities": ["GitHub"],
        }
        return self.schema(**{key: value for key, value in values.items() if key in fields})


class OfflineChatModel:
    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        prompt_text = "\n".join(str(message.content) for message in messages)
        if "Extract a list of specific tool/service names" in prompt_text:
            return AIMessage(content="ToolAlpha\nToolBeta")
        return AIMessage(
            content=(
                "ToolAlpha is the safest offline recommendation because it has the "
                "clearest developer fit in the canned fixture."
            )
        )

    def with_structured_output(
        self,
        schema: type[BaseModel],
        **kwargs: Any,
    ) -> OfflineStructuredOutput:
        return OfflineStructuredOutput(schema)


def create_llm(
    settings: Settings | None = None,
    *,
    offline: bool | None = None,
    model: str | None = None,
) -> Any:
    settings = settings or get_settings()
    use_offline = settings.devtool_scout_offline if offline is None else offline
    if use_offline:
        return OfflineChatModel()

    model = (model or settings.gemini_model).removeprefix("models/")
    kwargs: dict[str, Any] = {
        "temperature": settings.llm_temperature,
        "timeout": settings.llm_timeout_seconds,
        "max_retries": settings.llm_max_retries,
    }
    if settings.llm_provider == "google_genai" and settings.google_key:
        kwargs["google_api_key"] = settings.google_key
    llm = init_chat_model(model=model, model_provider=settings.llm_provider, **kwargs)
    if settings.llm_requests_per_minute > 0:
        return ThrottledLLM(llm, get_rate_limiter(settings.llm_requests_per_minute))
    return llm
