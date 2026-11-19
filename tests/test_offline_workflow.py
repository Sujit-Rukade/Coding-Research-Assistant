from devtool_scout.agents.graph import build_agent_graph
from devtool_scout.config import Settings


def _initial_state() -> dict:
    return {
        "query": "offline developer tool research",
        "iteration": 0,
        "max_iterations": 2,
        "min_evidence_score": 0.6,
        "require_approval": False,
        "approved": True,
        "tool_results": [],
        "llm_calls": 0,
        "retrieval_calls": 0,
        "github_calls": 0,
    }


def test_offline_graph_runs_end_to_end() -> None:
    """Offline end-to-end: planner -> workers -> critic -> synthesizer.

    Replaces the legacy Workflow e2e (removed with workflow.py). The
    offline fixtures must produce a valid report whose counters are real,
    not estimates.
    """
    graph = build_agent_graph(settings=Settings(devtool_scout_offline=True))
    result = graph.invoke(_initial_state())

    report = result["report"]
    assert report is not None
    assert report.recommended_tool
    assert len(result["tool_results"]) >= 1
    assert all(item.error is None for item in result["tool_results"])
    assert report.query == "offline developer tool research"

    # Real counters: 1 planner call + 2 per successful worker + 1 synthesizer.
    tools = result["tool_results"]
    assert report.metrics.llm_calls == 1 + 2 * len(tools) + 1
    assert report.metrics.retrieval_calls >= len(tools)
    assert report.metrics.github_calls == len(tools)
