"""Re-score stored eval reports with newer metric definitions.

Original `report.json` artifacts stay immutable; derived results are written to
`rescored_metrics.json` alongside each report. Usage:

    uv run python -m devtool_scout.evals.rescore evals/live/2026-11-17/critic-on
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from .metrics import _tool_metrics_lenient, recommendation_is_valid


def rescore_report(report_path: Path) -> dict[str, Any]:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    cases = report.get("cases", [])
    precisions: list[float] = []
    recalls: list[float] = []
    valid_recs = 0
    successful = 0
    per_case: list[dict[str, Any]] = []
    for case in cases:
        precision, recall = _tool_metrics_lenient(
            case.get("expected_tools", []), case.get("predicted_tools", [])
        )
        precisions.append(precision)
        recalls.append(recall)
        success = bool(case.get("run", {}).get("success"))
        valid = success and recommendation_is_valid(case.get("recommended_tool", ""))
        successful += int(success)
        valid_recs += int(valid)
        per_case.append(
            {
                "case_id": case.get("case_id"),
                "tool_precision_lenient": precision,
                "tool_recall_lenient": recall,
                "recommendation_valid": valid,
            }
        )
    n = len(cases) or 1
    return {
        "rescored_with": "tool_names_match (token-subset/>=4-char prefix) + recommendation_is_valid",
        "source_report": report_path.name,
        "cases": len(cases),
        "tool_precision_lenient": sum(precisions) / n,
        "tool_recall_lenient": sum(recalls) / n,
        "valid_recommendation_rate": (valid_recs / successful) if successful else None,
        "successful_cases": successful,
        "per_case": per_case,
    }


def main(argv: list[str]) -> int:
    for arg in argv[1:]:
        report_path = Path(arg) / "report.json" if Path(arg).is_dir() else Path(arg)
        if not report_path.exists():
            print(f"skip (no report): {report_path}")
            continue
        result = rescore_report(report_path)
        out = report_path.parent / "rescored_metrics.json"
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(
            f"{report_path.parent}: lenient_recall={result['tool_recall_lenient']:.3f} "
            f"lenient_precision={result['tool_precision_lenient']:.3f} "
            f"valid_rec={result['valid_recommendation_rate']} -> {out}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
