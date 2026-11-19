from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import StreamingResponse

from .. import __version__
from ..config import Settings
from ..logging import configure_logging
from .jobs import JobLimitError, ResearchJob, ResearchJobManager
from .schemas import (
    HealthResponse,
    ResearchAccepted,
    ResearchJobResponse,
    ResearchRequest,
    StreamEvent,
)


def _job_response(job: ResearchJob) -> ResearchJobResponse:
    return ResearchJobResponse(
        job_id=job.job_id,
        status=job.status,
        query=job.query,
        report=job.report,
        error=job.error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _sse(event: StreamEvent) -> str:
    return f"id: {event.sequence}\nevent: {event.event}\ndata: {event.model_dump_json()}\n\n"


def create_app(
    settings: Settings | None = None,
    job_manager: ResearchJobManager | None = None,
) -> FastAPI:
    manager = job_manager or ResearchJobManager(settings=settings)
    configure_logging(manager.settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        await manager.aclose()

    app = FastAPI(
        title="DevTool Scout API",
        version=__version__,
        description="Multi-agent developer tool research service.",
        lifespan=lifespan,
    )
    app.state.job_manager = manager

    @app.get("/health", response_model=HealthResponse)
    @app.get("/healthz", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            version=__version__,
            offline=manager.settings.devtool_scout_offline,
            llm_provider=manager.settings.llm_provider,
            retrieval_provider=manager.settings.retrieval_provider,
        )

    @app.post(
        "/research",
        response_model=ResearchAccepted,
        status_code=status.HTTP_202_ACCEPTED,
    )
    async def create_research(request: ResearchRequest) -> ResearchAccepted:
        try:
            job = manager.start(request)
        except JobLimitError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        return ResearchAccepted(
            job_id=job.job_id,
            status=job.status,
            stream_url=f"/research/{job.job_id}/stream",
        )

    @app.get("/research/{job_id}", response_model=ResearchJobResponse)
    async def get_research(job_id: str) -> ResearchJobResponse:
        job = manager.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="research job not found")
        return _job_response(job)

    @app.get("/research/{job_id}/stream")
    async def stream_research(job_id: str) -> StreamingResponse:
        if manager.get(job_id) is None:
            raise HTTPException(status_code=404, detail="research job not found")

        async def events() -> AsyncIterator[str]:
            async for event in manager.stream_events(job_id):
                yield _sse(event)

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    return app


app = create_app()
