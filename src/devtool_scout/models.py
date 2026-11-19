from typing import Any

from pydantic import BaseModel, Field


class CompanyAnalysis(BaseModel):
    """Structured output for LLM company analysis focused on developer tools."""

    pricing_model: str  # Free, Freemium, Paid, Enterprise, Unknown
    is_open_source: bool | None = None
    tech_stack: list[str] = Field(default_factory=list)
    description: str = ""
    api_available: bool | None = None
    language_support: list[str] = Field(default_factory=list)
    integration_capabilities: list[str] = Field(default_factory=list)


class CompanyInfo(BaseModel):
    name: str
    description: str
    website: str
    pricing_model: str | None = None
    is_open_source: bool | None = None
    tech_stack: list[str] = Field(default_factory=list)
    competitors: list[str] = Field(default_factory=list)
    api_available: bool | None = None
    language_support: list[str] = Field(default_factory=list)
    integration_capabilities: list[str] = Field(default_factory=list)
    developer_experience_rating: str | None = None  # Poor, Good, Excellent


class Citation(BaseModel):
    # IDs are reassigned deterministically ({tool}-C{n}) after extraction, so
    # tolerate models that omit the field rather than discarding the citation.
    id: str = ""
    claim: str
    source_url: str
    quote: str


class GitHubSignals(BaseModel):
    repo_url: str
    stars: int = 0
    forks: int = 0
    open_issues: int = 0
    last_commit_at: str | None = None
    archived: bool | None = None


class ResearchPlan(BaseModel):
    sub_questions: list[str] = Field(default_factory=list)
    candidate_tools: list[str] = Field(default_factory=list)


class CitationExtraction(BaseModel):
    citations: list[Citation] = Field(default_factory=list)


class ToolResearchResult(BaseModel):
    tool_name: str
    company: CompanyInfo
    citations: list[Citation] = Field(default_factory=list)
    github: GitHubSignals | None = None
    evidence_score: float = 0.0
    attempts: int = 1
    error: str | None = None
    evidence_excerpt: str = ""


class ReportSection(BaseModel):
    title: str
    content: str
    citation_ids: list[str] = Field(default_factory=list)


class RunMetrics(BaseModel):
    llm_calls: int = 0
    retrieval_calls: int = 0
    github_calls: int = 0
    critic_iterations: int = 0


class ResearchReport(BaseModel):
    query: str
    recommended_tool: str
    summary: str
    sections: list[ReportSection] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    metrics: RunMetrics | None = None


class ResearchState(BaseModel):
    query: str
    extracted_tools: list[str] = Field(default_factory=list)  # Tools extracted from articles
    companies: list[CompanyInfo] = Field(default_factory=list)
    search_results: list[dict[str, Any]] = Field(default_factory=list)
    analysis: str | None = None
