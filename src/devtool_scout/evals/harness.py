import json
import platform
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, cast

import structlog

from ..agents.graph import build_agent_graph
from ..config import Settings, get_settings
from ..llm import create_llm
from ..models import ResearchReport
from ..tools.github import GitHubService, OfflineGitHubService
from ..tools.retrieval import OfflineRetrievalService, RetrievalService
from .dataset import DEFAULT_DATASET_PATH, load_golden_cases, select_cases
from .instrumentation import (
    CallCounter,
    CountingLLM,
    file_sha256,
    git_commit,
    percentile,
)
from .judges import EvalJudge, LLMJudge, build_judge
from .metrics import evaluate_case, predicted_tools_from_state
from .models import (
    EvalCaseResult,
    EvalManifest,
    EvalReport,
    EvalSummary,
    RunStats,
)

logger = structlog.get_logger(__name__)

MetricName = Literal[
    "tool_precision",
    "tool_recall",
    "field_accuracy",
    "constraint_fit",
    "citation_coverage",
    "citation_valid_rate",
    "citation_faithfulness",
    "recommendation_quality",
    "success_rate",
    "valid_recommendation_rate",
    "total_llm_calls",
    "total_retrieval_calls",
]

GATED_METRICS: tuple[MetricName, ...] = (
    "tool_precision",
    "tool_recall",
    "field_accuracy",
    "constraint_fit",
    "citation_coverage",
    "citation_valid_rate",
    "citation_faithfulness",
    "recommendation_quality",
    "success_rate",
    "valid_recommendation_rate",
)

# Absolute floors: the gate must also fire when the run degrades in ways the
# baseline-relative check cannot see (empty metric set, crashed cases).
GATED_ABSOLUTE_FLOORS: dict[str, float] = {
    "success_rate": 0.8,
    "valid_recommendation_rate": 0.8,
}

# Resource ceiling: a change that silently doubles model calls is a
# regression even when metric values hold.
GATED_RESOURCE_FACTOR = 1.5


class EvalHarness:
    def __init__(
        self,
        settings: Settings | None = None,
        dataset_path: Path | str = DEFAULT_DATASET_PATH,
        llm: Any | None = None,
        retrieval: Any | None = None,
        github: Any | None = None,
        judge: EvalJudge | None = None,
        judge_mode: str = "auto",
        judge_model: str | None = None,
        command: str | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.dataset_path = Path(dataset_path)
        self.judge_mode = judge_mode
        self.command = command
        self.llm = llm or create_llm(self.settings)
        self.retrieval = retrieval or self._build_retrieval()
        self.github = github or self._build_github()
        # A separate judge model enables cross-model judging (reduces
        # self-grading bias) and keeps judge calls off the graph's counter.
        judge_llm = (
            create_llm(self.settings, model=judge_model) if judge_model else None
        )
        self.judge = judge or build_judge(
            judge_mode,
            judge_llm or self.llm,
            offline=self.settings.devtool_scout_offline,
        )
        self.effective_judge_model = (
            judge_model or self.settings.gemini_model
            if isinstance(self.judge, LLMJudge)
            else None
        )
        # Only graph LLM calls are counted; judge calls are eval overhead.
        self._counter = CallCounter()
        self.graph = build_agent_graph(
            settings=self.settings,
            llm=CountingLLM(self.llm, self._counter),
            retrieval=self.retrieval,
            github=self.github,
        )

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

    def _initial_state(self, query: str) -> dict[str, Any]:
        return {
            "query": query,
            "iteration": 0,
            "max_iterations": self.settings.max_research_attempts,
            "min_evidence_score": self.settings.min_evidence_score,
            "require_approval": False,
            "approved": True,
            "tool_results": [],
        }

    def _retrieval_stats(self) -> dict[str, int] | None:
        stats = getattr(self.retrieval, "stats", None)
        if stats is None or not hasattr(stats, "snapshot"):
            return None
        return cast(dict[str, int], stats.snapshot())

    def _run_stats(
        self,
        *,
        success: bool,
        duration_ms: int,
        llm_before: int,
        retrieval_before: dict[str, int] | None,
        state: dict[str, Any],
        report: ResearchReport,
    ) -> RunStats:
        retrieval_after = self._retrieval_stats()
        delta: dict[str, int] | None = None
        if retrieval_before is not None and retrieval_after is not None:
            delta = {
                key: retrieval_after.get(key, 0) - retrieval_before.get(key, 0)
                for key in set(retrieval_before) | set(retrieval_after)
            }
        metrics = report.metrics
        critic_iterations = metrics.critic_iterations if metrics else None
        if critic_iterations is None:
            iteration = state.get("iteration")
            critic_iterations = iteration if isinstance(iteration, int) else None
        return RunStats(
            success=success,
            duration_ms=duration_ms,
            llm_calls=self._counter.snapshot() - llm_before,
            retrieval_calls=(
                delta.get("searches", 0) + delta.get("scrapes", 0) if delta else None
            ),
            github_calls=metrics.github_calls if metrics else None,
            critic_iterations=critic_iterations,
            cache_hits=delta.get("cache_hits") if delta else None,
            cache_misses=delta.get("cache_misses") if delta else None,
            provider_failures=delta.get("provider_failures") if delta else None,
            provider_fallbacks=delta.get("provider_fallbacks") if delta else None,
        )

    def run_case(self, case: Any) -> EvalCaseResult:
        llm_before = self._counter.snapshot()
        retrieval_before = self._retrieval_stats()
        started = time.perf_counter()
        try:
            state = cast(dict[str, Any], self.graph.invoke(self._initial_state(case.query)))
            raw_report = state.get("report")
            if isinstance(raw_report, ResearchReport):
                report = raw_report
            elif raw_report is not None:
                report = ResearchReport.model_validate(raw_report)
            else:
                raise ValueError("graph returned no report")
            errors: list[str] = []
            success = True
        except Exception as exc:
            logger.warning("eval_case_failed", case_id=case.id, error=str(exc))
            state = {}
            report = ResearchReport(
                query=case.query,
                recommended_tool="",
                summary="",
            )
            errors = [str(exc)]
            success = False
        duration_ms = max(0, int((time.perf_counter() - started) * 1000))
        run_stats = self._run_stats(
            success=success,
            duration_ms=duration_ms,
            llm_before=llm_before,
            retrieval_before=retrieval_before,
            state=state,
            report=report,
        )

        metrics = evaluate_case(
            case,
            state,
            report,
            offline=self.settings.devtool_scout_offline,
            success=success,
        )
        judge_scores = self.judge.score_case(
            case,
            state,
            report,
            offline=self.settings.devtool_scout_offline,
        )
        return EvalCaseResult(
            case_id=case.id,
            query=case.query,
            expected_tools=case.tools_for(self.settings.devtool_scout_offline),
            predicted_tools=predicted_tools_from_state(state),
            recommended_tool=report.recommended_tool,
            metrics=metrics,
            judge=judge_scores,
            run=run_stats,
            errors=errors,
        )

    @staticmethod
    def _average(values: list[float | None]) -> float | None:
        present = [value for value in values if value is not None]
        if not present:
            return None
        return sum(present) / len(present)

    @staticmethod
    def _sum_optional(values: list[int | None]) -> int | None:
        present = [value for value in values if value is not None]
        if not present:
            return None
        return sum(present)

    def summarize(self, cases: list[EvalCaseResult]) -> EvalSummary:
        durations = [case.run.duration_ms for case in cases]
        return EvalSummary(
            cases=len(cases),
            tool_precision=self._average([case.metrics.tool_precision for case in cases]) or 0.0,
            tool_recall=self._average([case.metrics.tool_recall for case in cases]) or 0.0,
            tool_precision_lenient=self._average(
                [case.metrics.tool_precision_lenient for case in cases]
            ),
            tool_recall_lenient=self._average(
                [case.metrics.tool_recall_lenient for case in cases]
            ),
            valid_recommendation_rate=self._average(
                [
                    1.0 if case.metrics.recommendation_valid else 0.0
                    for case in cases
                ]
            ),
            field_accuracy=self._average([case.metrics.field_accuracy for case in cases]),
            constraint_fit=self._average([case.metrics.constraint_fit for case in cases]) or 0.0,
            citation_coverage=self._average([case.metrics.citation_coverage for case in cases])
            or 0.0,
            citation_valid_rate=self._average([case.metrics.citation_valid_rate for case in cases])
            or 0.0,
            citation_faithfulness=self._average(
                [case.judge.citation_faithfulness for case in cases]
            ),
            recommendation_quality=self._average(
                [case.judge.recommendation_quality for case in cases]
            ),
            success_rate=self._average(
                [1.0 if case.run.success else 0.0 for case in cases]
            )
            or 0.0,
            mean_duration_ms=self._average(
                [float(duration) for duration in durations]
            ),
            p50_duration_ms=percentile(durations, 50),
            p95_duration_ms=percentile(durations, 95),
            total_llm_calls=self._sum_optional([case.run.llm_calls for case in cases]),
            total_retrieval_calls=self._sum_optional(
                [case.run.retrieval_calls for case in cases]
            ),
            total_cache_hits=self._sum_optional([case.run.cache_hits for case in cases]),
            total_provider_fallbacks=self._sum_optional(
                [case.run.provider_fallbacks for case in cases]
            ),
            total_critic_iterations=self._sum_optional(
                [case.run.critic_iterations for case in cases]
            ),
        )

    def _manifest(self, subset: str, generated_at: str) -> EvalManifest:
        return EvalManifest(
            generated_at=generated_at,
            git_commit=git_commit(),
            dataset_path=str(self.dataset_path),
            dataset_sha256=file_sha256(self.dataset_path),
            subset=subset,
            offline=self.settings.devtool_scout_offline,
            model=self.settings.gemini_model,
            model_provider=self.settings.llm_provider,
            judge_mode=self.judge_mode,
            judge_model=self.effective_judge_model,
            retrieval_provider=self.settings.retrieval_provider,
            max_research_attempts=self.settings.max_research_attempts,
            min_evidence_score=self.settings.min_evidence_score,
            llm_requests_per_minute=self.settings.llm_requests_per_minute,
            python_version=platform.python_version(),
            command=self.command,
        )

    def run(self, subset: Literal["smoke", "full"] = "smoke") -> EvalReport:
        cases = select_cases(load_golden_cases(self.dataset_path), subset)
        results = [self.run_case(case) for case in cases]
        generated_at = datetime.now(UTC).isoformat()
        return EvalReport(
            generated_at=generated_at,
            subset=subset,
            model=self.settings.gemini_model,
            model_provider=self.settings.llm_provider,
            offline=self.settings.devtool_scout_offline,
            manifest=self._manifest(subset, generated_at),
            summary=self.summarize(results),
            cases=results,
        )


def _format_metric(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _format_count(value: int | None) -> str:
    return "n/a" if value is None else str(value)


def render_markdown(report: EvalReport) -> str:
    lines = [
        "# DevTool Scout Evaluation Report",
        "",
        f"- Generated at: `{report.generated_at}`",
        f"- Subset: `{report.subset}`",
        f"- Model: `{report.model_provider}:{report.model}`",
        f"- Offline mode: `{report.offline}`",
        f"- Git commit: `{report.manifest.git_commit or 'unknown'}`",
        f"- Dataset SHA-256: `{report.manifest.dataset_sha256}`",
        f"- Judge mode: `{report.manifest.judge_mode}`",
        f"- Retrieval provider: `{report.manifest.retrieval_provider}`",
        "",
        "## Summary",
        "",
        "| Metric | Score |",
        "|---|---:|",
        f"| Cases | {report.summary.cases} |",
        f"| Run success rate | {_format_metric(report.summary.success_rate)} |",
        f"| Valid recommendation rate | {_format_metric(report.summary.valid_recommendation_rate)} |",
        f"| Tool precision | {_format_metric(report.summary.tool_precision)} |",
        f"| Tool recall | {_format_metric(report.summary.tool_recall)} |",
        f"| Tool precision (lenient) | {_format_metric(report.summary.tool_precision_lenient)} |",
        f"| Tool recall (lenient) | {_format_metric(report.summary.tool_recall_lenient)} |",
        f"| Field accuracy | {_format_metric(report.summary.field_accuracy)} |",
        f"| Constraint fit | {_format_metric(report.summary.constraint_fit)} |",
        f"| Citation coverage | {_format_metric(report.summary.citation_coverage)} |",
        f"| Citation valid rate | {_format_metric(report.summary.citation_valid_rate)} |",
        f"| Citation faithfulness (judge) | {_format_metric(report.summary.citation_faithfulness)} |",
        f"| Recommendation quality (judge) | {_format_metric(report.summary.recommendation_quality)} |",
        f"| Mean duration (ms) | {_format_metric(report.summary.mean_duration_ms)} |",
        f"| p50 duration (ms) | {_format_metric(report.summary.p50_duration_ms)} |",
        f"| p95 duration (ms) | {_format_metric(report.summary.p95_duration_ms)} |",
        f"| Total LLM calls | {_format_count(report.summary.total_llm_calls)} |",
        f"| Total retrieval calls | {_format_count(report.summary.total_retrieval_calls)} |",
        f"| Cache hits | {_format_count(report.summary.total_cache_hits)} |",
        f"| Provider fallbacks | {_format_count(report.summary.total_provider_fallbacks)} |",
        f"| Critic iterations | {_format_count(report.summary.total_critic_iterations)} |",
        "",
        "## Cases",
        "",
        "| Case | Status | ms | Expected | Predicted | Recommended | Recall | Precision | Field acc. | Citations | Errors |",
        "|---|---|---:|---|---|---|---:|---:|---:|---:|---|",
    ]
    for case in report.cases:
        lines.append(
            "| {id} | {status} | {ms} | {expected} | {predicted} | {recommended} | {recall:.3f} | {precision:.3f} | {field} | {citation} | {errors} |".format(
                id=case.case_id,
                status="ok" if case.run.success else "fail",
                ms=case.run.duration_ms,
                expected=", ".join(case.expected_tools),
                predicted=", ".join(case.predicted_tools),
                recommended=case.recommended_tool,
                recall=case.metrics.tool_recall,
                precision=case.metrics.tool_precision,
                field=_format_metric(case.metrics.field_accuracy),
                citation=_format_metric(case.metrics.citation_valid_rate),
                errors="; ".join(case.errors) or "-",
            )
        )
    lines.append("")
    return "\n".join(lines)


def write_report(report: EvalReport, output_dir: Path | str = "evals") -> None:
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    (path / "report.json").write_text(
        report.model_dump_json(indent=2),
        encoding="utf-8",
    )
    (path / "report.md").write_text(render_markdown(report), encoding="utf-8")
    (path / "manifest.json").write_text(
        report.manifest.model_dump_json(indent=2),
        encoding="utf-8",
    )


def write_baseline(report: EvalReport, baseline_path: Path | str) -> None:
    Path(baseline_path).write_text(
        report.model_dump_json(indent=2),
        encoding="utf-8",
    )


def gate_report(
    report: EvalReport,
    baseline_path: Path | str,
    threshold: float = 0.05,
) -> list[str]:
    baseline_raw = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    baseline_summary = baseline_raw.get("summary", {})
    current_summary = report.summary.model_dump(mode="json")
    failures: list[str] = []
    for metric in GATED_METRICS:
        baseline_value = baseline_summary.get(metric)
        current_value = current_summary.get(metric)
        if baseline_value is None or current_value is None:
            continue
        drop = float(baseline_value) - float(current_value)
        if drop > threshold:
            failures.append(
                f"{metric}: baseline={baseline_value:.3f} current={current_value:.3f} "
                f"drop={drop:.3f} threshold={threshold:.3f}"
            )
    for floor_metric, floor in GATED_ABSOLUTE_FLOORS.items():
        current_value = current_summary.get(floor_metric)
        if current_value is not None and float(current_value) < floor:
            failures.append(
                f"{floor_metric}: current={float(current_value):.3f} "
                f"below absolute floor {floor:.3f}"
            )
    for counter in ("total_llm_calls", "total_retrieval_calls"):
        baseline_value = baseline_summary.get(counter)
        current_value = current_summary.get(counter)
        if baseline_value is None or current_value is None:
            continue
        ceiling = float(baseline_value) * GATED_RESOURCE_FACTOR
        if float(current_value) > ceiling:
            failures.append(
                f"{counter}: baseline={baseline_value} current={current_value} "
                f"exceeds {GATED_RESOURCE_FACTOR}x ceiling"
            )
    return failures
