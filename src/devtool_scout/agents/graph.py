from typing import Any

from langgraph.graph import END, StateGraph
from langgraph.types import Send

from ..config import Settings, get_settings
from .nodes import AgentNodes
from .state import ResearchGraphState


def _worker_payload(state: ResearchGraphState, tool_name: str, attempt: int) -> dict[str, Any]:
    return {
        "query": state.get("query", ""),
        "sub_questions": state.get("sub_questions", []),
        "tool_name": tool_name,
        "attempt": attempt,
        "max_iterations": state.get("max_iterations", 2),
        "min_evidence_score": state.get("min_evidence_score", 0.6),
    }


def route_from_planner(state: ResearchGraphState) -> Any:
    tools = state.get("candidate_tools", [])
    if not tools:
        return "synthesizer"
    return [
        Send("research_tool", _worker_payload(state, tool_name, attempt=1)) for tool_name in tools
    ]


def route_after_critic(state: ResearchGraphState) -> Any:
    latest = {result.tool_name: result for result in state.get("tool_results", [])}
    sends: list[Send] = []
    for tool_name in state.get("requeue_tools", []):
        result = latest.get(tool_name)
        if result is None:
            continue
        if result.attempts < state.get("max_iterations", 2):
            sends.append(
                Send(
                    "research_tool",
                    _worker_payload(state, tool_name, result.attempts + 1),
                )
            )
    if sends:
        return sends
    if state.get("require_approval"):
        return "approval_gate"
    return "synthesizer"


def route_after_approval(state: ResearchGraphState) -> str:
    if state.get("approved"):
        return "synthesizer"
    return END


def build_agent_graph(
    settings: Settings | None = None,
    llm: Any | None = None,
    retrieval: Any | None = None,
    github: Any | None = None,
    checkpointer: Any | None = None,
) -> Any:
    settings = settings or get_settings()
    nodes = AgentNodes(
        settings=settings,
        llm=llm,
        retrieval=retrieval,
        github=github,
    )

    graph = StateGraph(ResearchGraphState)
    graph.add_node("planner", nodes.planner)
    graph.add_node("research_tool", nodes.research_tool)
    graph.add_node("critic", nodes.critic)
    graph.add_node("approval_gate", nodes.approval_gate)
    graph.add_node("synthesizer", nodes.synthesizer)

    graph.set_entry_point("planner")
    graph.add_conditional_edges(
        "planner",
        route_from_planner,
        ["research_tool", "synthesizer"],
    )
    graph.add_edge("research_tool", "critic")
    graph.add_conditional_edges(
        "critic",
        route_after_critic,
        ["research_tool", "approval_gate", "synthesizer"],
    )
    graph.add_conditional_edges(
        "approval_gate",
        route_after_approval,
        ["synthesizer", END],
    )
    graph.add_edge("synthesizer", END)

    if checkpointer is not None:
        return graph.compile(checkpointer=checkpointer)
    return graph.compile()
