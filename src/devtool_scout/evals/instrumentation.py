import hashlib
import math
import subprocess
import threading
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]


class CallCounter:
    """Thread-safe counter for LLM invocations."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._calls = 0

    def incr(self) -> None:
        with self._lock:
            self._calls += 1

    def snapshot(self) -> int:
        with self._lock:
            return self._calls


class CountingStructuredOutput:
    """Structured-output runnable wrapper that counts each invoke."""

    def __init__(self, inner: Any, counter: CallCounter) -> None:
        self._inner = inner
        self._counter = counter

    def invoke(self, messages: Any, **kwargs: Any) -> Any:
        self._counter.incr()
        return self._inner.invoke(messages, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class CountingLLM:
    """Chat-model wrapper that counts plain and structured invokes."""

    def __init__(self, inner: Any, counter: CallCounter) -> None:
        self._inner = inner
        self._counter = counter

    def invoke(self, messages: Any, **kwargs: Any) -> Any:
        self._counter.incr()
        return self._inner.invoke(messages, **kwargs)

    def with_structured_output(self, schema: Any, **kwargs: Any) -> CountingStructuredOutput:
        return CountingStructuredOutput(
            self._inner.with_structured_output(schema, **kwargs),
            self._counter,
        )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def git_commit(root: Path | None = None) -> str | None:
    """Best-effort git HEAD SHA; None when git or the repo is unavailable."""
    repo = root or REPO_ROOT
    commands = [
        ["git", "rev-parse", "HEAD"],
        ["git", "-c", f"safe.directory={repo.as_posix()}", "rev-parse", "HEAD"],
    ]
    for command in commands:
        try:
            result = subprocess.run(
                command,
                cwd=str(repo),
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            )
        except Exception:
            continue
        sha = result.stdout.strip()
        if sha:
            return sha
    return None


def file_sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def percentile(values: list[int], p: float) -> float | None:
    """Nearest-rank percentile of integer samples; None for empty input."""
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(math.ceil(p / 100 * len(ordered)) - 1, len(ordered) - 1))
    return float(ordered[index])
