import asyncio
import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import structlog
from pydantic import BaseModel

from ..agents.graph import build_agent_graph
from ..config import Settings, get_settings
from ..models import ResearchReport
from .schemas import JobStatus, ResearchRequest, StreamEvent

logger = structlog.get_logger(__name__)


class JobLimitError(RuntimeError):
    pass


_GRAPH_NODE_NAMES = {"planner", "research_tool", "critic", "approval_gate", "synthesizer"}
_TERMINAL_STATUSES = {JobStatus.COMPLETED, JobStatus.FAILED}
_STREAM_HEARTBEAT_SECONDS = 15.0


def _jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if value is None or isinstance(value, str | int | float | bool):
        return value
    return str(value)


def _extract_tool_name(raw_event: dict[str, Any]) -> str | None:
    data = raw_event.get("data", {})
    if not isinstance(data, dict):
        return None
    for key in ("input", "output"):
        value = data.get(key)
        if isinstance(value, dict):
            tool_name = value.get("tool_name")
            if isinstance(tool_name, str):
                return tool_name
    return None


def _node_output_summary(node: str, output: Any) -> dict[str, Any]:
    if not isinstance(output, dict):
        return {}
    if node == "planner":
        return {"candidate_tools": _jsonable(output.get("candidate_tools", []))}
    if node == "critic":
        return {
            "iteration": _jsonable(output.get("iteration")),
            "requeue_tools": _jsonable(output.get("requeue_tools", [])),
        }
    if node == "research_tool":
        results = output.get("tool_results", [])
        if isinstance(results, list) and results:
            latest = results[-1]
            if isinstance(latest, BaseModel):
                latest = latest.model_dump(mode="json")
            if isinstance(latest, dict):
                return {
                    "evidence_score": _jsonable(latest.get("evidence_score")),
                    "citation_count": len(latest.get("citations", []))
                    if isinstance(latest.get("citations"), list)
                    else 0,
                }
    if node == "synthesizer":
        return {"report_available": output.get("report") is not None}
    return {}


@dataclass
class ResearchJob:
    job_id: str
    query: str
    thread_id: str
    status: JobStatus
    created_at: datetime
    updated_at: datetime
    report: ResearchReport | None = None
    error: str | None = None
    events: list[StreamEvent] = field(default_factory=list)
    subscribers: set[asyncio.Queue[StreamEvent]] = field(default_factory=set)


class ResearchJobManager:
    """In-memory research job registry with SSE event fan-out."""

    def __init__(
        self,
        settings: Settings | None = None,
        graph_builder: Callable[..., Any] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._graph_builder = graph_builder or build_agent_graph
        self._jobs: dict[str, ResearchJob] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    def start(self, request: ResearchRequest) -> ResearchJob:
        # Bounded registry: evict oldest terminal jobs once over capacity,
        # and refuse new work while too many jobs are still in flight.
        max_jobs = getattr(self.settings, "api_max_jobs", 500)
        if len(self._jobs) >= max_jobs:
            terminal = sorted(
                (j for j in self._jobs.values() if j.status in _TERMINAL_STATUSES),
                key=lambda j: j.updated_at,
            )
            for old in terminal[: len(self._jobs) - max_jobs + 1]:
                self._jobs.pop(old.job_id, None)
        active = sum(
            1 for j in self._jobs.values() if j.status not in _TERMINAL_STATUSES
        )
        if active >= getattr(self.settings, "api_max_concurrent_jobs", 4):
            raise JobLimitError("too many concurrent research jobs")
        now = datetime.now(UTC)
        job = ResearchJob(
            job_id=uuid.uuid4().hex,
            query=request.query,
            thread_id=request.thread_id or uuid.uuid4().hex,
            status=JobStatus.QUEUED,
            created_at=now,
            updated_at=now,
        )
        self._jobs[job.job_id] = job
        task = asyncio.create_task(self._execute(job))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return job

    def get(self, job_id: str) -> ResearchJob | None:
        return self._jobs.get(job_id)

    async def stream_events(self, job_id: str) -> AsyncIterator[StreamEvent]:
        job = self._jobs[job_id]
        queue: asyncio.Queue[StreamEvent] = asyncio.Queue()
        job.subscribers.add(queue)
        last_sequence = 0
        try:
            while True:
                for event in job.events:
                    if event.sequence > last_sequence:
                        yield event
                        last_sequence = event.sequence
                if job.status in _TERMINAL_STATUSES:
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=_STREAM_HEARTBEAT_SECONDS)
                except TimeoutError:
                    yield StreamEvent(
                        sequence=last_sequence,
                        event="heartbeat",
                        job_id=job.job_id,
                        emitted_at=datetime.now(UTC),
                    )
                    continue
                if event.sequence > last_sequence:
                    yield event
                    last_sequence = event.sequence
        finally:
            job.subscribers.discard(queue)

    async def aclose(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _execute(self, job: ResearchJob) -> None:
        job.status = JobStatus.RUNNING
        job.updated_at = datetime.now(UTC)
        self._emit(job, "job_started", {"query": job.query, "thread_id": job.thread_id})
        final_state: dict[str, Any] = {}
        try:
            config = {"configurable": {"thread_id": job.thread_id}}
            initial_state = {
                "query": job.query,
                "iteration": 0,
                "max_iterations": self.settings.max_research_attempts,
                "min_evidence_score": self.settings.min_evidence_score,
                "require_approval": False,
                "approved": True,
                "tool_results": [],
            "llm_calls": 0,
            "retrieval_calls": 0,
            "github_calls": 0,
            }
            graph = self._graph_builder(settings=self.settings)
            async for raw_event in graph.astream_events(
                initial_state,
                config=config,
                version="v2",
            ):
                if (
                    raw_event.get("event") == "on_chain_end"
                    and raw_event.get("name") == "LangGraph"
                ):
                    output = raw_event.get("data", {}).get("output", {})
                    if isinstance(output, dict):
                        final_state = output
                self._handle_graph_event(job, raw_event)

            report = final_state.get("report")
            if not isinstance(report, ResearchReport):
                raise RuntimeError("research graph completed without a report")
            job.report = report
            job.status = JobStatus.COMPLETED
            self._emit(job, "job_completed", {"report": _jsonable(report)})
        except asyncio.CancelledError:
            job.status = JobStatus.FAILED
            job.error = "job cancelled"
            self._emit(job, "job_failed", {"error": job.error})
            raise
        except Exception as exc:
            logger.exception("research_job_failed", job_id=job.job_id)
            job.status = JobStatus.FAILED
            job.error = str(exc)
            self._emit(job, "job_failed", {"error": job.error})
        finally:
            job.updated_at = datetime.now(UTC)

    def _handle_graph_event(self, job: ResearchJob, raw_event: dict[str, Any]) -> None:
        event_name = raw_event.get("event")
        node_name = raw_event.get("name")
        if event_name == "on_chain_start" and node_name in _GRAPH_NODE_NAMES:
            data: dict[str, Any] = {"node": node_name}
            tool_name = _extract_tool_name(raw_event)
            if tool_name is not None:
                data["tool_name"] = tool_name
            self._emit(job, "node_started", data)
        elif event_name == "on_chain_end" and node_name in _GRAPH_NODE_NAMES:
            output = raw_event.get("data", {}).get("output", {})
            data = {"node": node_name, **_node_output_summary(str(node_name), output)}
            tool_name = _extract_tool_name(raw_event)
            if tool_name is not None:
                data["tool_name"] = tool_name
            self._emit(job, "node_completed", data)
        elif event_name == "on_chain_error" and node_name in _GRAPH_NODE_NAMES:
            error = raw_event.get("data", {}).get("error")
            self._emit(
                job,
                "node_failed",
                {"node": node_name, "error": str(error)},
            )

    def _emit(
        self,
        job: ResearchJob,
        event_name: str,
        data: dict[str, Any] | None = None,
    ) -> None:
        event = StreamEvent(
            sequence=len(job.events) + 1,
            event=event_name,
            job_id=job.job_id,
            data=data or {},
            emitted_at=datetime.now(UTC),
        )
        job.events.append(event)
        for subscriber in job.subscribers:
            subscriber.put_nowait(event)
