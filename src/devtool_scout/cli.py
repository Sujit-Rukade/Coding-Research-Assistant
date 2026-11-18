import sys
from pathlib import Path
from typing import Annotated, Any, Literal, cast

import typer

from .agents.service import ResearchAgent
from .config import get_settings
from .evals.dataset import DEFAULT_DATASET_PATH
from .evals.harness import EvalHarness, gate_report, write_baseline, write_report
from .logging import configure_logging

app = typer.Typer(help="DevTool Scout command line interface")
evals_app = typer.Typer(help="Run DevTool Scout evaluations")
app.add_typer(evals_app, name="evals")

DEFAULT_EVAL_OUTPUT_DIR = Path("evals")
DEFAULT_EVAL_BASELINE_PATH = Path("evals/baseline.json")


@app.callback()
def main() -> None:
    """Research and evaluate developer tools."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _approval_callback(payload: Any) -> bool:
    typer.echo(payload)
    return typer.confirm("Approve report synthesis?", default=False)


@app.command()
def research(
    query: str,
    approve: bool = typer.Option(
        False, "--approve", help="Require human approval before synthesis."
    ),
    thread_id: str | None = typer.Option(
        None, "--thread-id", help="Checkpoint thread ID for resumable runs."
    ),
    checkpoint: str | None = typer.Option(
        None, "--checkpoint", help="SQLite checkpoint database path."
    ),
) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    agent = ResearchAgent(settings=settings)
    report = agent.run(
        query,
        thread_id=thread_id,
        require_approval=approve,
        approval_callback=_approval_callback if approve else None,
        checkpoint_path=checkpoint,
    )
    if report is None:
        typer.echo("Report synthesis was not approved.")
        raise typer.Exit(code=1)
    typer.echo(report.model_dump_json(indent=2))


@app.command()
def serve(
    host: Annotated[str, typer.Option("--host", help="API bind host.")] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port", help="API bind port.")] = 8000,
    reload: Annotated[
        bool,
        typer.Option("--reload", help="Enable Uvicorn auto-reload for development."),
    ] = False,
) -> None:
    import uvicorn

    settings = get_settings()
    configure_logging(settings.log_level)
    uvicorn.run(
        "devtool_scout.api.app:app",
        host=host,
        port=port,
        reload=reload,
    )


@evals_app.command("run")
def evals_run(
    subset: Annotated[
        str,
        typer.Option("--subset", help="Eval subset: smoke or full."),
    ] = "smoke",
    dataset: Annotated[
        Path,
        typer.Option("--dataset", help="Golden dataset JSON path."),
    ] = DEFAULT_DATASET_PATH,
    output_dir: Annotated[
        Path,
        typer.Option("--output-dir", help="Directory for report.json and report.md."),
    ] = DEFAULT_EVAL_OUTPUT_DIR,
    baseline: Annotated[
        Path,
        typer.Option("--baseline", help="Baseline report JSON used by --gate."),
    ] = DEFAULT_EVAL_BASELINE_PATH,
    threshold: Annotated[
        float,
        typer.Option("--threshold", help="Allowed metric drop before the eval gate fails."),
    ] = 0.05,
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Run the eval with deterministic offline fixtures."),
    ] = False,
    judge: Annotated[
        str,
        typer.Option("--judge", help="Judge mode: auto, model, offline, or none."),
    ] = "auto",
    judge_model: Annotated[
        str | None,
        typer.Option(
            "--judge-model",
            help="Model the LLM judge uses (default: same as --model env). "
            "Use a different model to reduce self-grading bias.",
        ),
    ] = None,
    gate: Annotated[
        bool,
        typer.Option(
            "--gate", help="Fail if metrics regress beyond --threshold versus --baseline."
        ),
    ] = False,
    update_baseline: Annotated[
        bool,
        typer.Option("--update-baseline", help="Write the current report to --baseline."),
    ] = False,
) -> None:
    if subset not in {"smoke", "full"}:
        raise typer.BadParameter("--subset must be 'smoke' or 'full'")

    settings = get_settings()
    if offline:
        settings = settings.model_copy(update={"devtool_scout_offline": True})
    configure_logging(settings.log_level)

    harness = EvalHarness(
        settings=settings,
        dataset_path=dataset,
        judge_mode=judge,
        judge_model=judge_model,
        command=" ".join(sys.argv),
    )
    report = harness.run(cast(Literal["smoke", "full"], subset))
    write_report(report, output_dir)
    if update_baseline:
        write_baseline(report, baseline)
        typer.echo(f"Updated eval baseline: {baseline}")

    typer.echo(
        "Eval complete: "
        f"cases={report.summary.cases} "
        f"recall={report.summary.tool_recall:.3f} "
        f"precision={report.summary.tool_precision:.3f} "
        f"citation_coverage={report.summary.citation_coverage:.3f}"
    )

    if gate:
        failures = gate_report(report, baseline, threshold=threshold)
        if failures:
            typer.echo("Eval gate failed:")
            for failure in failures:
                typer.echo(f"- {failure}")
            raise typer.Exit(code=1)
        typer.echo("Eval gate passed.")
