import json
import re
import urllib.request
from typing import Any

import structlog

from ..config import get_settings
from ..models import GitHubSignals

logger = structlog.get_logger(__name__)


class GitHubService:
    def __init__(self, token: str | None = None, timeout_seconds: float = 10.0) -> None:
        settings = get_settings()
        self.token = token or settings.github_token
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def extract_repo_url(text: str, tool_name: str = "") -> str | None:
        match = re.search(
            r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",
            text,
        )
        if not match:
            return None
        owner, repo = match.groups()
        repo = repo.removesuffix(".git")
        # Validate against the tool name: a footer/nav github link for an
        # unrelated repo must not count as this tool's repository.
        if tool_name:
            tool_tokens = {
                tok for tok in re.split(r"[^a-z0-9]+", tool_name.lower()) if len(tok) >= 4
            }
            repo_tokens = set(re.split(r"[^a-z0-9]+", f"{owner} {repo}".lower()))
            if tool_tokens and tool_tokens.isdisjoint(repo_tokens):
                return None
        return f"https://github.com/{owner}/{repo}"

    def get_repo_signals(
        self,
        tool_name: str,
        homepage: str,
        content: str,
    ) -> GitHubSignals | None:
        repo_url = self.extract_repo_url(f"{homepage}\n{content}")
        if not repo_url:
            return None

        api_url = repo_url.replace("https://github.com/", "https://api.github.com/repos/")
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "devtool-scout",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            request = urllib.request.Request(api_url, headers=headers)
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                payload: dict[str, Any] = json.loads(response.read().decode("utf-8"))
            return GitHubSignals(
                repo_url=repo_url,
                stars=int(payload.get("stargazers_count", 0)),
                forks=int(payload.get("forks_count", 0)),
                open_issues=int(payload.get("open_issues_count", 0)),
                last_commit_at=payload.get("pushed_at"),
                archived=payload.get("archived"),
            )
        except Exception as exc:
            logger.warning("github_signals_failed", tool=tool_name, error=str(exc))
            return None


class OfflineGitHubService:
    def get_repo_signals(
        self,
        tool_name: str,
        homepage: str,
        content: str,
    ) -> GitHubSignals:
        return GitHubSignals(
            repo_url=f"https://github.com/example/{tool_name.lower()}",
            stars=4200,
            forks=240,
            open_issues=18,
            last_commit_at="2026-11-01T00:00:00Z",
            archived=False,
        )
