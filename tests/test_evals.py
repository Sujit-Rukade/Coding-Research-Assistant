from pathlib import Path
from typing import Any

from devtool_scout.config import Settings
from devtool_scout.evals.dataset import load_golden_cases, select_cases
from devtool_scout.evals.harness import EvalHarness, gate_report, write_baseline, write_report
from devtool_scout.evals.instrumentation import CallCounter, CountingLLM, percentile
from devtool_scout.evals.metrics import evaluate_case
from devtool_scout.evals.models import GoldenCase
from devtool_scout.llm import OfflineChatModel
from devtool_scout.models import (
    Citation,
    CompanyInfo,
    ReportSection,
    ResearchPlan,
    ResearchReport,
    ToolResearchResult,
)


def test_golden_dataset_loads() -> None:
    cases = load_golden_cases()
    smoke_cases = select_cases(cases, "smoke")

    assert len(cases) == 16
    assert len(smoke_cases) == 5
    assert all(case.offline_expected_tools for case in smoke_cases)


def test_evaluate_case_computes_deterministic_metrics() -> None:
    case = GoldenCase(
        id="metric-test",
        query="test query",
        expected_tools=["FastAPI", "Django"],
        must_include=["FastAPI"],
        must_exclude=["BadTool"],
        expected_fields={
            "FastAPI": {
                "pricing_model": "Free",
                "is_open_source": True,
                "api_available": True,
            }
        },
    )
    result = ToolResearchResult(
        tool_name="FastAPI",
        company=CompanyInfo(
            name="FastAPI",
            description="API framework",
            website="https://fastapi.tiangolo.com",
            pricing_model="Free",
            is_open_source=True,
            api_available=True,
        ),
    )
    noise = ToolResearchResult(
        tool_name="NoiseTool",
        company=CompanyInfo(name="NoiseTool", description="", website=""),
    )
    report = ResearchReport(
        query="test query",
        recommended_tool="FastAPI",
        summary="FastAPI is the recommendation.",
        sections=[
            ReportSection(
                title="Recommendation",
                content="Use FastAPI.",
                citation_ids=["C1"],
            )
        ],
        citations=[
            Citation(
                id="C1",
                claim="FastAPI supports APIs.",
                source_url="https://fastapi.tiangolo.com",
                quote="FastAPI framework",
            )
        ],
    )
    state: dict[str, Any] = {"tool_results": [result, noise], "report": report}

    metrics = evaluate_case(case, state, report, offline=False)

    assert metrics.tool_recall == 0.5
    assert metrics.tool_precision == 0.5
    assert metrics.field_accuracy == 1.0
    assert metrics.constraint_fit == 1.0
    assert metrics.citation_coverage == 1.0
    assert metrics.citation_valid_rate == 1.0


def test_offline_smoke_eval_writes_reports(tmp_path: Path) -> None:
    settings = Settings(devtool_scout_offline=True)
    harness = EvalHarness(settings=settings, judge_mode="offline")

    report = harness.run("smoke")
    write_report(report, tmp_path)

    assert report.summary.cases == 5
    assert report.summary.tool_recall == 1.0
    assert report.summary.tool_precision == 1.0
    assert report.summary.field_accuracy == 1.0
    assert report.summary.citation_faithfulness == 1.0
    assert (tmp_path / "report.json").exists()
    assert "Tool precision" in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_eval_gate_detects_metric_regression(tmp_path: Path) -> None:
    settings = Settings(devtool_scout_offline=True)
    report = EvalHarness(settings=settings, judge_mode="offline").run("smoke")
    baseline = tmp_path / "baseline.json"
    write_baseline(report, baseline)

    degraded = report.model_copy(
        update={"summary": report.summary.model_copy(update={"tool_recall": 0.5})}
    )
    failures = gate_report(degraded, baseline, threshold=0.05)

    assert failures
    assert "tool_recall" in failures[0]


def test_eval_records_run_stats_and_manifest(tmp_path: Path) -> None:
    settings = Settings(devtool_scout_offline=True)
    harness = EvalHarness(settings=settings, judge_mode="offline", command="pytest eval")

    report = harness.run("smoke")
    write_report(report, tmp_path / "out")

    assert all(case.run.success for case in report.cases)
    assert all(case.run.duration_ms >= 0 for case in report.cases)
    assert all((case.run.llm_calls or 0) > 0 for case in report.cases)
    assert all((case.run.retrieval_calls or 0) > 0 for case in report.cases)
    assert report.summary.success_rate == 1.0
    assert report.summary.p50_duration_ms is not None
    assert report.summary.p95_duration_ms is not None
    assert report.summary.total_llm_calls == sum(
        case.run.llm_calls or 0 for case in report.cases
    )

    manifest = report.manifest
    assert len(manifest.dataset_sha256) == 64
    assert manifest.offline is True
    assert manifest.judge_mode == "offline"
    assert manifest.command == "pytest eval"

    assert (tmp_path / "out" / "manifest.json").exists()
    md = (tmp_path / "out" / "report.md").read_text(encoding="utf-8")
    assert "Run success rate" in md
    assert "p95" in md
    assert "Git commit" in md


def test_failed_eval_case_is_marked_unsuccessful() -> None:
    class FailingGraph:
        def invoke(self, state: Any) -> Any:
            raise RuntimeError("boom")

    settings = Settings(devtool_scout_offline=True)
    harness = EvalHarness(settings=settings, judge_mode="offline")
    harness.graph = FailingGraph()

    case = GoldenCase(
        id="failing",
        query="q",
        subset="smoke",
        expected_tools=["X"],
        offline_expected_tools=["X"],
    )
    result = harness.run_case(case)

    assert result.run.success is False
    assert result.errors == ["boom"]
    assert result.run.duration_ms >= 0


def test_counting_llm_and_percentile() -> None:
    counter = CallCounter()
    llm = CountingLLM(OfflineChatModel(), counter)

    llm.invoke([])
    llm.with_structured_output(ResearchPlan).invoke([])

    assert counter.snapshot() == 2
    assert percentile([10, 20, 30, 40], 50) == 20.0
    assert percentile([10, 20, 30, 40], 95) == 40.0
    assert percentile([], 50) is None


def test_tool_names_match_lenient_equivalences() -> None:
    from devtool_scout.evals.metrics import tool_names_match

    # Same tool family, different surface form -> match
    assert tool_names_match("GitLab CI", "GitLab CI/CD")
    assert tool_names_match("Chroma", "ChromaDB")
    assert tool_names_match("Traefik", "Traefik Proxy")
    assert tool_names_match("Elasticsearch", "Elasticsearch (ELK)")
    assert tool_names_match("React", "React (with TanStack Query/Table)")
    assert tool_names_match("Django", "Django REST Framework")

    # Genuinely different tools -> no match
    assert not tool_names_match("Flask", "FastAPI")
    assert not tool_names_match("Jest", "Pytest")
    assert not tool_names_match("Go", "Google Cloud Run")
    assert not tool_names_match("Nx", "Next.js")


def test_recommendation_is_valid() -> None:
    from devtool_scout.evals.metrics import recommendation_is_valid

    assert recommendation_is_valid("FastAPI")
    assert not recommendation_is_valid("")
    assert not recommendation_is_valid("None")
    assert not recommendation_is_valid("No recommendation")


def test_eval_judge_model_recorded_in_manifest() -> None:
    settings = Settings(devtool_scout_offline=True)
    harness = EvalHarness(
        settings=settings, judge_mode="model", judge_model="gemini-other-judge"
    )
    report = harness.run("smoke")

    from devtool_scout.evals.judges import LLMJudge

    assert isinstance(harness.judge, LLMJudge)
    assert report.manifest.judge_model == "gemini-other-judge"


def test_eval_judge_model_defaults_to_system_model() -> None:
    settings = Settings(devtool_scout_offline=True)
    harness = EvalHarness(settings=settings, judge_mode="model")
    report = harness.run("smoke")

    assert report.manifest.judge_model == settings.gemini_model


def test_eval_judge_model_none_for_non_model_judges() -> None:
    settings = Settings(devtool_scout_offline=True)
    harness = EvalHarness(settings=settings, judge_mode="offline")
    report = harness.run("smoke")

    assert report.manifest.judge_model is None


def test_lenient_matching_rejects_false_positives() -> None:
    from devtool_scout.evals.metrics import tool_names_match

    # Same tool family — must still match
    assert tool_names_match("Chroma", "ChromaDB")
    assert tool_names_match("GitLab CI", "GitLab CI/CD")
    assert tool_names_match("Traefik", "Traefik Proxy")
    # Different products sharing substrings/generic tokens — must NOT match
    assert not tool_names_match("Vite", "Vitest")
    assert not tool_names_match("Java", "JavaScript")
    assert not tool_names_match("Angular", "AngularJS")
    assert not tool_names_match("AWS API Gateway", "Gateway API")
    assert not tool_names_match("Django ORM", "ORM")


def test_predicted_tools_skips_failed_workers() -> None:
    from devtool_scout.evals.metrics import predicted_tools_from_state
    from devtool_scout.models import ToolResearchResult, CompanyInfo, ResearchReport

    ok = ToolResearchResult(tool_name="FastAPI", company=CompanyInfo.model_construct())
    failed = ToolResearchResult(
        tool_name="GhostTool", company=CompanyInfo.model_construct(), error="scrape failed"
    )
    report = ResearchReport(
        query="q", recommended_tool="FastAPI or Flask", summary="s"
    )
    state = {"tool_results": [ok, failed], "report": report}
    predicted = predicted_tools_from_state(state)
    assert "FastAPI" in predicted
    assert "GhostTool" not in predicted
    assert "FastAPI or Flask" not in predicted  # multi-name junk excluded
