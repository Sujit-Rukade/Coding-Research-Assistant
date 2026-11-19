import json
import re
from typing import Any, cast

import structlog
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.types import interrupt

from ..config import Settings, get_settings
from ..llm import create_llm
from ..models import (
    Citation,
    CitationExtraction,
    CompanyAnalysis,
    CompanyInfo,
    ResearchPlan,
    ResearchReport,
    RunMetrics,
    ToolResearchResult,
)
from ..prompts import DeveloperToolsPrompts
from ..tools.github import GitHubService, OfflineGitHubService
from ..tools.retrieval import OfflineRetrievalService, RetrievalService
from .state import ResearchGraphState

logger = structlog.get_logger(__name__)


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().lower()


def _quote_grounded(quote: str, normalized_content: str) -> bool:
    normalized_quote = _normalize_text(quote)
    return bool(normalized_quote) and normalized_quote in normalized_content


def _tool_aspect(tool_name: str, sub_questions: list[str]) -> str:
    for question in sub_questions:
        if tool_name.lower() in question.lower():
            return question
    return ""


class AgentNodes:
    def __init__(
        self,
        settings: Settings | None = None,
        llm: Any | None = None,
        retrieval: Any | None = None,
        github: Any | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.llm = llm or create_llm(self.settings)
        self.retrieval = retrieval or self._build_retrieval()
        self.github = github or self._build_github()
        self.prompts = DeveloperToolsPrompts()

    def _build_retrieval(self) -> Any:
        if self.settings.devtool_scout_offline:
            return OfflineRetrievalService()
        return RetrievalService(settings=self.settings)

    def _build_github(self) -> Any:
        if self.settings.devtool_scout_offline:
            return OfflineGitHubService()
        return GitHubService(
            token=self.settings.github_token,
            timeout_seconds=self.settings.request_timeout_seconds,
        )

    @staticmethod
    def _result_value(result: Any, key: str, default: Any = "") -> Any:
        if isinstance(result, dict):
            return result.get(key, default)
        return getattr(result, key, default)

    def _search(self, query: str, limit: int) -> tuple[list[Any], str | None]:
        if hasattr(self.retrieval, "search"):
            response = self.retrieval.search(query, limit)
            if response.error:
                logger.warning("retrieval_search_failed", query=query, error=response.error)
            return response.results, response.error

        raw = self.retrieval.search_companies(query, num_results=limit)
        return list(getattr(raw, "data", []) or []), None

    def _scrape(self, url: str) -> tuple[str, str | None]:
        if hasattr(self.retrieval, "scrape"):
            page = self.retrieval.scrape(url)
            if page.error:
                logger.warning("retrieval_scrape_failed", url=url, error=page.error)
            return page.markdown, page.error

        page = self.retrieval.scrape_company_pages(url)
        markdown = getattr(page, "markdown", "") if page else ""
        return markdown, None if markdown else "empty_content"

    @staticmethod
    def _latest_results(results: list[ToolResearchResult]) -> list[ToolResearchResult]:
        latest: dict[str, ToolResearchResult] = {}
        for result in results:
            # Keep the best attempt per tool — a failed retry must not
            # overwrite a better earlier result.
            if (
                result.tool_name not in latest
                or result.evidence_score >= latest[result.tool_name].evidence_score
            ):
                latest[result.tool_name] = result
        return list(latest.values())

    @staticmethod
    def _slug(value: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
        return slug or "tool"

    def planner(self, state: ResearchGraphState) -> dict[str, Any]:
        logger.info("planner_started", query=state["query"])
        structured_llm = self.llm.with_structured_output(ResearchPlan)
        messages: list[BaseMessage] = [
            SystemMessage(content=self.prompts.PLANNER_SYSTEM),
            HumanMessage(content=self.prompts.planner_user(state["query"])),
        ]

        try:
            plan = cast(ResearchPlan, structured_llm.invoke(messages))
            if not isinstance(plan, ResearchPlan):
                raise ValueError("planner returned no structured plan")
        except Exception as exc:
            logger.warning("planner_failed", error=str(exc))
            plan = ResearchPlan(sub_questions=[state["query"]], candidate_tools=[])

        seen: set[str] = set()
        candidate_tools: list[str] = []
        for tool in plan.candidate_tools:
            cleaned = tool.strip()
            key = cleaned.lower()
            if cleaned and key not in seen:
                seen.add(key)
                candidate_tools.append(cleaned)

        candidate_tools = candidate_tools[:5]
        logger.info("planner_completed", tools=candidate_tools)
        return {
            "sub_questions": plan.sub_questions,
            "candidate_tools": candidate_tools,
            "llm_calls": 1,
            "iteration": 0,
            "requeue_tools": [],
            "approved": False,
            "report": None,
        }

    def _analyze_company_content(
        self, tool_name: str, content: str, context: str = ""
    ) -> CompanyAnalysis:
        structured_llm = self.llm.with_structured_output(CompanyAnalysis)
        messages: list[BaseMessage] = [
            SystemMessage(content=self.prompts.TOOL_ANALYSIS_SYSTEM),
            HumanMessage(
                content=self.prompts.tool_analysis_user(tool_name, content, context)
            ),
        ]
        try:
            analysis = cast(CompanyAnalysis, structured_llm.invoke(messages))
            if not isinstance(analysis, CompanyAnalysis):
                raise ValueError("analysis returned no structured result")
            return analysis
        except Exception as exc:
            logger.warning("analysis_failed", tool=tool_name, error=str(exc))
            return CompanyAnalysis(
                pricing_model="Unknown",
                description="Analysis failed",
            )

    def _extract_citations(
        self,
        tool_name: str,
        content: str,
        source_url: str,
    ) -> list[Citation]:
        structured_llm = self.llm.with_structured_output(CitationExtraction)
        messages: list[BaseMessage] = [
            SystemMessage(content=self.prompts.CITATION_SYSTEM),
            HumanMessage(content=self.prompts.citation_extraction_user(tool_name, content)),
        ]
        try:
            extraction = cast(CitationExtraction, structured_llm.invoke(messages))
            if not isinstance(extraction, CitationExtraction):
                raise ValueError("citation extraction returned no structured result")
        except Exception as exc:
            logger.warning("citation_extraction_failed", tool=tool_name, error=str(exc))
            return []

        slug = self._slug(tool_name)
        normalized_content = _normalize_text(content)
        citations = []
        dropped = 0
        for index, citation in enumerate(extraction.citations[:4], start=1):
            # Grounding check: a citation quote must be a substring of the
            # scraped page (whitespace-normalized). Invented or paraphrased
            # quotes are dropped rather than published as evidence.
            if not _quote_grounded(citation.quote, normalized_content):
                dropped += 1
                continue
            citation.id = f"{slug}-C{index - dropped}"
            if not citation.source_url:
                citation.source_url = source_url
            citations.append(citation)
        if dropped:
            logger.info("ungrounded_citations_dropped", tool=tool_name, count=dropped)
        return citations

    @staticmethod
    def _evidence_score(
        markdown: str,
        analysis: CompanyAnalysis,
        citations: list[Citation],
        github: Any | None,
    ) -> float:
        score = 0.0
        if markdown:
            score += 0.2
        if citations:
            score += min(0.3, len(citations) * 0.1)
        if analysis.description and analysis.description != "Analysis failed":
            score += 0.1
        if analysis.pricing_model != "Unknown":
            score += 0.1
        if analysis.api_available is not None:
            score += 0.1
        if github is not None:
            score += 0.2 if github.stars >= 100 else 0.1
        return min(score, 1.0)

    def research_tool(self, state: ResearchGraphState) -> dict[str, Any]:
        tool_name = state["tool_name"]
        attempt = state.get("attempt", 1)
        logger.info("research_tool_started", tool=tool_name, attempt=attempt)

        # Retry diversity: a second attempt uses a different query so the
        # search cache does not return the same URLs that already failed.
        # When the planner emitted a sub-question naming this tool, that
        # aspect drives the retry query instead of a fixed fallback.
        aspect = _tool_aspect(tool_name, state.get("sub_questions", []))
        query = (
            f"{tool_name} official site"
            if attempt == 1
            else f"{tool_name} {aspect or 'features pricing documentation'}"
        )
        context = (
            f"User query: {state.get('query', '')}"
            + (f"; focus aspect: {aspect}" if aspect else "")
        )
        search_results, search_error = self._search(
            query,
            limit=self.settings.search_results_limit,
        )
        retrieval_calls = 1
        if not search_results:
            return {
                "tool_results": [
                    ToolResearchResult(
                        tool_name=tool_name,
                        company=CompanyInfo(
                            name=tool_name,
                            description="Insufficient evidence",
                            website="",
                        ),
                        attempts=attempt,
                        error=search_error or "no_search_result",
                    )
                ],
            "retrieval_calls": retrieval_calls,
            }

        url = ""
        markdown = ""
        scrape_error: str | None = None
        for result in search_results[:3]:
            candidate_url = str(self._result_value(result, "url", ""))
            if not candidate_url:
                continue
            candidate_markdown, candidate_error = self._scrape(candidate_url)
            retrieval_calls += 1
            if candidate_markdown:
                url = candidate_url
                markdown = candidate_markdown
                scrape_error = None
                break
            scrape_error = candidate_error

        if not markdown:
            fallback_url = str(self._result_value(search_results[0], "url", ""))
            return {
                "tool_results": [
                    ToolResearchResult(
                        tool_name=tool_name,
                        company=CompanyInfo(
                            name=tool_name,
                            description="Insufficient evidence",
                            website=url or fallback_url,
                        ),
                        attempts=attempt,
                        error=scrape_error or "insufficient_evidence",
                    )
                ],
            "retrieval_calls": retrieval_calls,
            }

        analysis = self._analyze_company_content(tool_name, markdown, context)
        citations = self._extract_citations(tool_name, markdown, url)
        try:
            github = self.github.get_repo_signals(tool_name, url, markdown)
        except Exception as exc:
            logger.warning("github_node_failed", tool=tool_name, error=str(exc))
            github = None

        company = CompanyInfo(
            name=tool_name,
            description=analysis.description,
            website=url,
            pricing_model=analysis.pricing_model,
            is_open_source=analysis.is_open_source,
            tech_stack=analysis.tech_stack,
            api_available=analysis.api_available,
            language_support=analysis.language_support,
            integration_capabilities=analysis.integration_capabilities,
        )
        score = self._evidence_score(markdown, analysis, citations, github)
        logger.info(
            "research_tool_completed",
            tool=tool_name,
            attempt=attempt,
            evidence_score=score,
            citation_count=len(citations),
        )
        return {
            "tool_results": [
                ToolResearchResult(
                    tool_name=tool_name,
                    company=company,
                    citations=citations,
                    github=github,
                    evidence_score=score,
                    attempts=attempt,
                    evidence_excerpt=markdown[:1500],
                )
            ],
            "llm_calls": 2,
            "retrieval_calls": retrieval_calls,
            "github_calls": 1,
        }

    def critic(self, state: ResearchGraphState) -> dict[str, Any]:
        latest = self._latest_results(state.get("tool_results", []))
        threshold = state.get("min_evidence_score", self.settings.min_evidence_score)
        max_attempts = state.get("max_iterations", self.settings.max_research_attempts)
        weak_tools = [
            result.tool_name
            for result in latest
            if result.evidence_score < threshold and result.attempts < max_attempts
        ]
        iteration = state.get("iteration", 0) + 1
        logger.info(
            "critic_completed",
            iteration=iteration,
            weak_tools=weak_tools,
            threshold=threshold,
        )
        return {
            "iteration": iteration,
            "requeue_tools": weak_tools,
            "metrics": {"critic_iterations": iteration},
        }

    def approval_gate(self, state: ResearchGraphState) -> dict[str, Any]:
        latest = self._latest_results(state.get("tool_results", []))
        decision = interrupt(
            {
                "type": "approve_report",
                "tools": [result.tool_name for result in latest],
                "iteration": state.get("iteration", 0),
            }
        )
        return {"approved": bool(decision)}

    def synthesizer(self, state: ResearchGraphState) -> dict[str, Any]:
        latest = self._latest_results(state.get("tool_results", []))
        all_citations = [citation for result in latest for citation in result.citations]
        evidence_json = json.dumps(
            [result.model_dump(mode="json") for result in latest],
            ensure_ascii=False,
        )
        structured_llm = self.llm.with_structured_output(ResearchReport)
        messages: list[BaseMessage] = [
            SystemMessage(content=self.prompts.SYNTHESIZER_SYSTEM),
            HumanMessage(content=self.prompts.synthesizer_user(state["query"], evidence_json)),
        ]

        try:
            report = cast(ResearchReport, structured_llm.invoke(messages))
            if not isinstance(report, ResearchReport):
                raise ValueError("synthesizer returned no structured report")
        except Exception as exc:
            logger.warning("synthesizer_failed", error=str(exc))
            best = max(latest, key=lambda item: item.evidence_score, default=None)
            report = ResearchReport(
                query=state["query"],
                recommended_tool=best.tool_name if best else "No recommendation",
                summary="Synthesizer fallback report generated from collected evidence.",
                sections=[],
                citations=all_citations,
            )

        report.query = state["query"]
        # Ground report citations in worker-extracted evidence: keep only
        # synthesized citations whose quote matches an extracted one
        # (substring either direction). Unverified citations are dropped.
        extracted_quotes = {_normalize_text(c.quote) for c in all_citations if c.quote}
        grounded = [
            c
            for c in report.citations
            if _normalize_text(c.quote)
            and any(
                _normalize_text(c.quote) in q or q in _normalize_text(c.quote)
                for q in extracted_quotes
            )
        ]
        report.citations = grounded or all_citations
        # Real counters accumulated through operator.add reducer channels,
        # plus this node's own structured-output call.
        report.metrics = RunMetrics(
            llm_calls=state.get("llm_calls", 0) + 1,
            retrieval_calls=state.get("retrieval_calls", 0),
            github_calls=state.get("github_calls", 0),
            critic_iterations=state.get("iteration", 0),
        )
        logger.info("synthesis_completed", recommended_tool=report.recommended_tool)
        return {"report": report, "approved": True}
