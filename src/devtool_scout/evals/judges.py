import json
from typing import Any, Protocol, cast

import structlog
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from ..models import ResearchReport
from ..utils import truncate_text
from .metrics import normalize_tool_name
from .models import GoldenCase, JudgeScores

logger = structlog.get_logger(__name__)


class EvalJudge(Protocol):
    def score_case(
        self,
        case: GoldenCase,
        state: dict[str, Any],
        report: ResearchReport,
        *,
        offline: bool,
    ) -> JudgeScores: ...


class NoJudge:
    def score_case(
        self,
        case: GoldenCase,
        state: dict[str, Any],
        report: ResearchReport,
        *,
        offline: bool,
    ) -> JudgeScores:
        return JudgeScores()


class OfflineJudge:
    def score_case(
        self,
        case: GoldenCase,
        state: dict[str, Any],
        report: ResearchReport,
        *,
        offline: bool,
    ) -> JudgeScores:
        citation_scores = [
            bool(citation.claim.strip() and citation.source_url.strip() and citation.quote.strip())
            for citation in report.citations
        ]
        faithfulness = sum(citation_scores) / len(citation_scores) if citation_scores else 0.0
        expected = {normalize_tool_name(item) for item in case.tools_for(offline)}
        recommendation_quality = (
            4.0 if normalize_tool_name(report.recommended_tool) in expected else 2.0
        )
        return JudgeScores(
            citation_faithfulness=faithfulness,
            recommendation_quality=recommendation_quality,
            rationale="Deterministic offline judge; validates citation completeness and expected recommendation.",
        )


class LLMJudge:
    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def score_case(
        self,
        case: GoldenCase,
        state: dict[str, Any],
        report: ResearchReport,
        *,
        offline: bool,
    ) -> JudgeScores:
        payload = {
            "query": case.query,
            "recommended_tool": report.recommended_tool,
            "summary": report.summary,
            # Citations first so truncation preserves what is being scored.
            "citations": [citation.model_dump(mode="json") for citation in report.citations],
            # Scraped evidence excerpts let the judge verify grounding against
            # source text rather than judging format alone.
            "evidence_excerpts": [
                {
                    "tool_name": result.tool_name,
                    "excerpt": result.evidence_excerpt[:1200],
                }
                for result in state.get("tool_results", [])
                if getattr(result, "evidence_excerpt", "")
            ],
            "sections": [section.model_dump(mode="json") for section in report.sections],
        }
        messages: list[BaseMessage] = [
            SystemMessage(
                content=(
                    "You are evaluating a developer-tool research report. Score "
                    "citation_faithfulness from 0.0 to 1.0 based on whether each "
                    "claim is directly supported by its quote AND the quote "
                    "appears in evidence_excerpts. Score "
                    "recommendation_quality from 1.0 to 5.0 based on correctness, "
                    "constraint fit, actionability, and evidence use."
                )
            ),
            HumanMessage(
                content=truncate_text(
                    "Evaluate this report JSON:\n" + json.dumps(payload, ensure_ascii=False),
                    8_000,
                )
            ),
        ]
        try:
            structured = self.llm.with_structured_output(JudgeScores)
            return cast(JudgeScores, structured.invoke(messages))
        except Exception as exc:
            logger.warning("eval_judge_failed", case_id=case.id, error=str(exc))
            return JudgeScores(rationale=f"llm_judge_error: {exc}")


def build_judge(mode: str, llm: Any, *, offline: bool) -> EvalJudge:
    normalized = mode.lower().strip()
    if normalized == "none":
        return NoJudge()
    if normalized == "offline" or (normalized == "auto" and offline):
        return OfflineJudge()
    if normalized in {"auto", "model"}:
        return LLMJudge(llm)
    raise ValueError(f"Unknown judge mode: {mode}")
