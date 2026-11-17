from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from ..models import ResearchReport


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ResearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    thread_id: str | None = Field(default=None, max_length=128)


class ResearchAccepted(BaseModel):
    job_id: str
    status: JobStatus
    stream_url: str


class ResearchJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    query: str
    report: ResearchReport | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class HealthResponse(BaseModel):
    status: str
    version: str
    offline: bool
    llm_provider: str
    retrieval_provider: str


class StreamEvent(BaseModel):
    sequence: int
    event: str
    job_id: str
    data: dict[str, Any] = Field(default_factory=dict)
    emitted_at: datetime
