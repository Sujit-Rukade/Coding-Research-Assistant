import re
from typing import Any

from ..models import ResearchReport, ToolResearchResult
from .models import CaseMetrics, GoldenCase

_GENERIC_TOKENS = {
    "orm", "ci", "cd", "auth", "api", "cli", "sdk", "db", "ui",
    "rest", "graphql", "http", "web", "app", "dev", "ops", "stack",
    "cloud", "io", "ai", "ml", "sql", "os", "vcs", "gateway", "runner",
}

_GENERIC_SUFFIXES = {"db", "sdk", "api", "ai", "io", "hq", "app", "x", "2", "3"}


def normalize_tool_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def _tool_tokens(value: str) -> set[str]:
    without_parens = re.sub(r"\([^)]*\)", " ", value.lower())
    return {token for token in re.split(r"[^a-z0-9]+", without_parens) if token}


def tool_names_match(expected: str, predicted: str) -> bool:
    """Lenient tool equivalence for surface-form label differences.

    Credits the same underlying tool when names differ by qualifiers,
    suffixes, or parentheticals ("GitLab CI" vs "GitLab CI/CD", "Chroma"
    vs "ChromaDB", "Traefik" vs "Traefik Proxy"). A predicted name that is
    a strict superset or a >=4-char prefix extension of an expected name is
    counted as identifying the correct tool family. Exact-normalized
    equality is checked first, so this only widens matching.
    """
    expected_norm = normalize_tool_name(expected)
    predicted_norm = normalize_tool_name(predicted)
    if expected_norm == predicted_norm:
        return True
    expected_tokens = _tool_tokens(expected)
    predicted_tokens = _tool_tokens(predicted)
    if expected_tokens and predicted_tokens and (
        expected_tokens <= predicted_tokens or predicted_tokens <= expected_tokens
    ):
        smaller = min(expected_tokens, predicted_tokens, key=len)
        # A match made only of generic words ("API", "ORM", "CI") is not a
        # tool match — different products share those words.
        if smaller - _GENERIC_TOKENS:
            return True
    shorter, longer = (
        (expected_norm, predicted_norm)
        if len(expected_norm) <= len(predicted_norm)
        else (predicted_norm, expected_norm)
    )
    # Prefix rule only credits generic product suffixes (chroma -> chromadb).
    # "vite"->vitest, "java"->javascript, "angular"->angularjs must not match.
    return (
        len(shorter) >= 5
        and longer.startswith(shorter)
        and longer[len(shorter):] in _GENERIC_SUFFIXES
    )


def _tool_metrics(expected: list[str], predicted: list[str]) -> tuple[float, float]:
    expected_set = {normalize_tool_name(item) for item in expected if item.strip()}
    predicted_set = {normalize_tool_name(item) for item in predicted if item.strip()}
    recall = 1.0 if not expected_set else len(expected_set & predicted_set) / len(expected_set)
    if not predicted_set:
        precision = 0.0 if expected_set else 1.0
    else:
        precision = len(expected_set & predicted_set) / len(predicted_set)
    return precision, recall


def _tool_metrics_lenient(
    expected: list[str], predicted: list[str]
) -> tuple[float, float]:
    expected_clean = [item for item in expected if item.strip()]
    predicted_clean = [item for item in predicted if item.strip()]
    if not expected_clean:
        return (1.0, 1.0)
    hits = sum(
        any(tool_names_match(exp, pred) for pred in predicted_clean)
        for exp in expected_clean
    )
    recall = hits / len(expected_clean)
    if not predicted_clean:
        return 0.0, recall
    correct = sum(
        any(tool_names_match(exp, pred) for exp in expected_clean)
        for pred in predicted_clean
    )
    return correct / len(predicted_clean), recall


def recommendation_is_valid(recommended_tool: str) -> bool:
    """A run only counts as producing a recommendation when a real tool is named."""
    return recommended_tool.strip().lower() not in {"", "none", "no recommendation"}


def _values_equal(expected: Any, actual: Any) -> bool:
    if isinstance(expected, bool):
        return actual is expected
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return False
        return {str(item).lower() for item in expected} == {str(item).lower() for item in actual}
    if expected is None:
        return actual is None
    return str(actual).strip().lower() == str(expected).strip().lower()


def _field_accuracy(
    results: list[ToolResearchResult], expected_fields: dict[str, dict[str, Any]]
) -> float | None:
    if not expected_fields:
        return None

    companies = {normalize_tool_name(result.tool_name): result.company for result in results}
    correct = 0
    total = 0
    for tool_name, fields in expected_fields.items():
        company = companies.get(normalize_tool_name(tool_name))
        for field_name, expected_value in fields.items():
            total += 1
            if company is None:
                continue
            if _values_equal(expected_value, getattr(company, field_name, None)):
                correct += 1
    return correct / total if total else None


def _constraint_fit(
    predicted: list[str], must_include: list[str], must_exclude: list[str]
) -> float:
    predicted_set = {normalize_tool_name(item) for item in predicted}
    checks = len(must_include) + len(must_exclude)
    if checks == 0:
        return 1.0
    passed = sum(normalize_tool_name(item) in predicted_set for item in must_include) + sum(
        normalize_tool_name(item) not in predicted_set for item in must_exclude
    )
    return passed / checks


def _citation_metrics(report: ResearchReport) -> tuple[float | None, float | None]:
    citation_ids = {citation.id for citation in report.citations}
    referenced_ids = {
        citation_id for section in report.sections for citation_id in section.citation_ids
    }
    if not referenced_ids:
        # Citations that exist but no section references = sections ungrounded.
        # No citations at all = nothing to measure (None, excluded from mean).
        coverage = 0.0 if report.citations else None
    else:
        coverage = len(referenced_ids & citation_ids) / len(referenced_ids)

    if not report.citations:
        valid_rate = 0.0 if referenced_ids else None
    else:
        valid = sum(
            bool(citation.claim.strip() and citation.source_url.strip() and citation.quote.strip())
            for citation in report.citations
        )
        valid_rate = valid / len(report.citations)
    return coverage, valid_rate


def predicted_tools_from_state(state: dict[str, Any]) -> list[str]:
    results = [
        result
        for result in (state.get("tool_results") or [])
        if result.error is None  # failed workers contribute no prediction
    ]
    names = [result.tool_name for result in results]
    if names:
        report = state.get("report")
        rec = report.recommended_tool if isinstance(report, ResearchReport) else ""
        if recommendation_is_valid(rec) and " or " not in rec.lower():
            names.append(rec)
        return list(dict.fromkeys(names))
    report = state.get("report")
    if isinstance(report, ResearchReport) and report.recommended_tool:
        return [report.recommended_tool]
    return list(state.get("candidate_tools", []) or [])


def evaluate_case(
    case: GoldenCase,
    state: dict[str, Any],
    report: ResearchReport,
    *,
    offline: bool,
    success: bool = True,
) -> CaseMetrics:
    expected_tools = case.tools_for(offline)
    expected_fields = case.fields_for(offline)
    predicted = predicted_tools_from_state(state)
    precision, recall = _tool_metrics(expected_tools, predicted)
    lenient_precision, lenient_recall = _tool_metrics_lenient(expected_tools, predicted)
    tool_results = state.get("tool_results") or []
    coverage, valid_rate = _citation_metrics(report) if success else (None, None)
    return CaseMetrics(
        tool_precision=precision,
        tool_recall=recall,
        tool_precision_lenient=lenient_precision,
        tool_recall_lenient=lenient_recall,
        field_accuracy=_field_accuracy(list(tool_results), expected_fields),
        constraint_fit=(
            _constraint_fit(predicted, case.must_include, case.must_exclude)
            if success
            else None
        ),
        citation_coverage=coverage,
        citation_valid_rate=valid_rate,
        recommendation_valid=recommendation_is_valid(report.recommended_tool)
        and bool(tool_results),
    )
