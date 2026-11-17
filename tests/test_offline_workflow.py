from devtool_scout.config import Settings
from devtool_scout.workflow import Workflow


def test_offline_workflow_runs_end_to_end() -> None:
    workflow = Workflow(settings=Settings(devtool_scout_offline=True))
    result = workflow.run("offline developer tool research")

    assert result.extracted_tools == ["ToolAlpha", "ToolBeta"]
    assert len(result.companies) == 2
    assert all(company.pricing_model == "Freemium" for company in result.companies)
    assert result.analysis is not None
    assert "ToolAlpha" in result.analysis
