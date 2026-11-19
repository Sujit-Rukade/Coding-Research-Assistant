import operator
from typing import Annotated, Any, TypedDict

from ..models import ResearchReport, ToolResearchResult


class ResearchGraphState(TypedDict, total=False):
    query: str
    sub_questions: list[str]
    candidate_tools: list[str]

    tool_name: str
    attempt: int
    tool_results: Annotated[list[ToolResearchResult], operator.add]

    llm_calls: Annotated[int, operator.add]
    retrieval_calls: Annotated[int, operator.add]
    github_calls: Annotated[int, operator.add]

    iteration: int
    max_iterations: int
    min_evidence_score: float
    requeue_tools: list[str]

    require_approval: bool
    approved: bool
    report: ResearchReport | None
    metrics: dict[str, Any]
