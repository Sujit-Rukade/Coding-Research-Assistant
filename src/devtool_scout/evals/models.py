from typing import Any, Literal

from pydantic import BaseModel, Field


class GoldenCase(BaseModel):
    id: str
    query: str
    subset: Literal["smoke", "full"] = "full"
    expected_tools: list[str] = Field(default_factory=list)
    offline_expected_tools: list[str] | None = None
    must_include: list[str] = Field(default_factory=list)
    must_exclude: list[str] = Field(default_factory=list)
    expected_fields: dict[str, dict[str, Any]] = Field(default_factory=dict)
    offline_expected_fields: dict[str, dict[str, Any]] | None = None

    def tools_for(self, offline: bool) -> list[str]:
        if offline and self.offline_expected_tools is not None:
            return self.offline_expected_tools
        return self.expected_tools

    def fields_for(self, offline: bool) -> dict[str, dict[str, Any]]:
        if offline and self.offline_expected_fields is not None:
            return self.offline_expected_fields
        return self.expected_fields


class CaseMetrics(BaseModel):
    tool_precision: float
    tool_recall: float
    tool_precision_lenient: float | None = None
    tool_recall_lenient: float | None = None
    field_accuracy: float | None
    constraint_fit: float | None
    citation_coverage: float | None
    citation_valid_rate: float | None
    recommendation_valid: bool | None = None


class JudgeScores(BaseModel):
    citation_faithfulness: float | None = None
    recommendation_quality: float | None = None
    rationale: str = ""


class RunStats(BaseModel):
    """Measured runtime stats for one eval case (graph execution only, judge excluded)."""

    success: bool = True
    duration_ms: int = 0
    llm_calls: int | None = None
    retrieval_calls: int | None = None
    github_calls: int | None = None
    critic_iterations: int | None = None
    cache_hits: int | None = None
    cache_misses: int | None = None
    provider_failures: int | None = None
    provider_fallbacks: int | None = None


class EvalCaseResult(BaseModel):
    case_id: str
    query: str
    expected_tools: list[str] = Field(default_factory=list)
    predicted_tools: list[str] = Field(default_factory=list)
    recommended_tool: str = ""
    metrics: CaseMetrics
    judge: JudgeScores = Field(default_factory=JudgeScores)
    run: RunStats = Field(default_factory=RunStats)
    errors: list[str] = Field(default_factory=list)


class EvalSummary(BaseModel):
    cases: int
    tool_precision: float
    tool_recall: float
    tool_precision_lenient: float | None = None
    tool_recall_lenient: float | None = None
    valid_recommendation_rate: float | None = None
    field_accuracy: float | None
    constraint_fit: float | None
    citation_coverage: float | None
    citation_valid_rate: float | None
    citation_faithfulness: float | None = None
    recommendation_quality: float | None = None
    success_rate: float = 0.0
    mean_duration_ms: float | None = None
    p50_duration_ms: float | None = None
    p95_duration_ms: float | None = None
    total_llm_calls: int | None = None
    total_retrieval_calls: int | None = None
    total_cache_hits: int | None = None
    total_provider_fallbacks: int | None = None
    total_critic_iterations: int | None = None


class EvalManifest(BaseModel):
    """Provenance for an eval report: what ran, on which code/data, and how."""

    generated_at: str
    git_commit: str | None = None
    dataset_path: str
    dataset_sha256: str
    subset: str
    offline: bool
    model: str
    model_provider: str
    judge_mode: str
    judge_model: str | None = None
    retrieval_provider: str
    max_research_attempts: int | None = None
    min_evidence_score: float | None = None
    llm_requests_per_minute: float | None = None
    python_version: str
    command: str | None = None


class EvalReport(BaseModel):
    generated_at: str
    subset: str
    model: str
    model_provider: str
    offline: bool
    manifest: EvalManifest
    summary: EvalSummary
    cases: list[EvalCaseResult] = Field(default_factory=list)
