import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import structlog
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from ..config import Settings, get_settings
from ..models import ResearchReport
from .graph import build_agent_graph

logger = structlog.get_logger(__name__)


class ResearchAgent:
    def __init__(
        self,
        settings: Settings | None = None,
        llm: Any | None = None,
        retrieval: Any | None = None,
        github: Any | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.llm = llm
        self.retrieval = retrieval
        self.github = github

    def run(
        self,
        query: str,
        *,
        thread_id: str | None = None,
        require_approval: bool = False,
        approval_callback: Callable[[Any], bool] | None = None,
        checkpoint_path: str | None = None,
    ) -> ResearchReport | None:
        checkpoint = checkpoint_path or self.settings.checkpoint_db
        Path(checkpoint).parent.mkdir(parents=True, exist_ok=True)
        config = {
            "configurable": {
                "thread_id": thread_id or uuid.uuid4().hex,
            }
        }
        initial_state = {
            "query": query,
            "iteration": 0,
            "max_iterations": self.settings.max_research_attempts,
            "min_evidence_score": self.settings.min_evidence_score,
            "require_approval": require_approval,
            "approved": not require_approval,
            "tool_results": [],
        }

        with SqliteSaver.from_conn_string(checkpoint) as checkpointer:
            graph = build_agent_graph(
                settings=self.settings,
                llm=self.llm,
                retrieval=self.retrieval,
                github=self.github,
                checkpointer=checkpointer,
            )
            existing = graph.get_state(config).values
            if existing:
                # run() is always a fresh run — resume only happens via
                # Command(resume=...) inside this call. Re-invoking on a
                # thread that already has state would merge prior evidence
                # into this run through the operator.add reducers.
                fresh = f"{config['configurable']['thread_id']}-{uuid.uuid4().hex[:8]}"
                logger.warning(
                    "thread_query_mismatch_fresh_id",
                    requested=config["configurable"]["thread_id"],
                    assigned=fresh,
                )
                config["configurable"]["thread_id"] = fresh
            result = graph.invoke(initial_state, config=config)
            while "__interrupt__" in result:
                decision = (
                    approval_callback(result["__interrupt__"])
                    if approval_callback is not None
                    else False
                )
                result = graph.invoke(Command(resume=decision), config=config)

        report = result.get("report")
        if report is None:
            return None
        if isinstance(report, ResearchReport):
            return report
        return ResearchReport.model_validate(report)
