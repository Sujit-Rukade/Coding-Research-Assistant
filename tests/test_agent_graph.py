from types import SimpleNamespace
from typing import Any

from devtool_scout.agents.graph import build_agent_graph
from devtool_scout.agents.service import ResearchAgent
from devtool_scout.config import Settings
from devtool_scout.tools.retrieval_types import ScrapedPage, SearchResponse, SearchResult


class FlakyRetrieval:
    def __init__(self) -> None:
        self.scrape_counts: dict[str, int] = {}

    def search_companies(self, query: str, num_results: int = 5) -> Any:
        tool_name = query.replace(" official site", "")
        return SimpleNamespace(
            data=[
                {
                    "url": f"https://example.com/{tool_name.lower()}",
                    "metadata": {"title": tool_name},
                }
            ]
        )

    def scrape_company_pages(self, url: str) -> Any:
        self.scrape_counts[url] = self.scrape_counts.get(url, 0) + 1
        if "toolalpha" in url and self.scrape_counts[url] == 1:
            return SimpleNamespace(markdown="")
        return SimpleNamespace(
            markdown=(
                "Freemium developer tool with a Python SDK, REST API, and GitHub integration."
            )
        )


class FallbackRetrieval:
    def __init__(self) -> None:
        self.scraped_urls: list[str] = []

    def search(self, query: str, limit: int = 5) -> SearchResponse:
        tool_name = query.replace(" official site", "")
        return SearchResponse(
            provider="fake",
            results=[
                SearchResult(
                    title=f"{tool_name} blocked",
                    url="https://blocked.example.com/",
                ),
                SearchResult(
                    title=tool_name,
                    url=f"https://example.com/{tool_name.lower()}",
                ),
            ],
        )

    def scrape(self, url: str) -> ScrapedPage:
        self.scraped_urls.append(url)
        if "blocked" in url:
            return ScrapedPage(provider="fake", url=url, error="scrape_provider_error")
        return ScrapedPage(
            provider="fake",
            url=url,
            markdown=(
                "Freemium developer tool with a Python SDK, REST API, and GitHub integration."
            ),
        )


def _initial_state() -> dict[str, Any]:
    return {
        "query": "test agent graph",
        "iteration": 0,
        "max_iterations": 2,
        "min_evidence_score": 0.6,
        "require_approval": False,
        "approved": True,
        "tool_results": [],
    }


def test_agent_graph_offline_fanout_and_report() -> None:
    settings = Settings(devtool_scout_offline=True)
    graph = build_agent_graph(settings=settings)

    result = graph.invoke(_initial_state())

    assert result["sub_questions"]
    assert result["candidate_tools"] == ["ToolAlpha", "ToolBeta"]
    assert len(result["tool_results"]) == 2
    assert result["report"].recommended_tool == "ToolAlpha"
    assert result["report"].citations


def test_agent_graph_bounded_critic_requeue() -> None:
    settings = Settings(devtool_scout_offline=True)
    retrieval = FlakyRetrieval()
    graph = build_agent_graph(settings=settings, retrieval=retrieval)

    result = graph.invoke(_initial_state())

    toolalpha_results = [item for item in result["tool_results"] if item.tool_name == "ToolAlpha"]
    assert [item.attempts for item in toolalpha_results] == [1, 2]
    assert result["iteration"] == 2
    assert result["requeue_tools"] == []
    assert result["report"].recommended_tool == "ToolAlpha"


def test_research_tool_falls_back_to_next_url_on_scrape_error() -> None:
    settings = Settings(devtool_scout_offline=True)
    retrieval = FallbackRetrieval()
    graph = build_agent_graph(settings=settings, retrieval=retrieval)

    result = graph.invoke(_initial_state())

    assert "https://blocked.example.com/" in retrieval.scraped_urls
    assert "https://example.com/toolalpha" in retrieval.scraped_urls
    assert all(item.error is None for item in result["tool_results"])
    assert result["report"].recommended_tool == "ToolAlpha"


def test_research_agent_sqlite_checkpoint_and_approval(tmp_path: Any) -> None:
    checkpoint = tmp_path / "agent-checkpoints.sqlite"
    settings = Settings(
        devtool_scout_offline=True,
        checkpoint_db=str(checkpoint),
    )
    agent = ResearchAgent(settings=settings)

    report = agent.run(
        "checkpoint approval test",
        thread_id="phase2-test-thread",
        require_approval=True,
        approval_callback=lambda payload: True,
    )

    assert report is not None
    assert report.recommended_tool == "ToolAlpha"
    assert checkpoint.exists()


class NullStructuredLLM:
    """LLM stub that returns None for chosen structured-output schemas.

    Live runs showed weaker models can return None instead of a populated
    model; the graph must degrade gracefully rather than crash.
    """

    def __init__(self, null_for: set[type[Any]] | None = None) -> None:
        self.null_for = null_for or set()

    def invoke(self, messages: Any) -> Any:
        from langchain_core.messages import AIMessage

        return AIMessage(content="stub")

    def with_structured_output(self, schema: type[Any], **kwargs: Any) -> Any:
        if schema in self.null_for:
            return SimpleNamespace(invoke=lambda messages: None)
        from devtool_scout.llm import OfflineStructuredOutput

        return OfflineStructuredOutput(schema)


def test_agent_graph_tolerates_none_planner_output() -> None:
    from devtool_scout.models import ResearchPlan

    settings = Settings(devtool_scout_offline=True)
    graph = build_agent_graph(
        settings=settings,
        llm=NullStructuredLLM(null_for={ResearchPlan}),
    )

    result = graph.invoke(_initial_state())

    assert result["candidate_tools"] == []
    assert result["report"] is not None


def test_agent_graph_tolerates_none_worker_and_synthesizer_output() -> None:
    from devtool_scout.models import (
        Citation,
        CitationExtraction,
        CompanyAnalysis,
        ResearchReport,
    )

    # Missing-id citations must still validate; ids are reassigned downstream.
    assert Citation(claim="c", source_url="u", quote="q").id == ""

    settings = Settings(devtool_scout_offline=True)
    graph = build_agent_graph(
        settings=settings,
        llm=NullStructuredLLM(
            null_for={CompanyAnalysis, CitationExtraction, ResearchReport}
        ),
    )

    result = graph.invoke(_initial_state())

    assert result["report"] is not None
    assert result["report"].recommended_tool
    assert all(item.error is None for item in result["tool_results"])
