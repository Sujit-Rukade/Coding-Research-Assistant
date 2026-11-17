import time

from langchain_core.messages import HumanMessage

from devtool_scout.config import Settings
from devtool_scout.llm import OfflineChatModel, RateLimiter, ThrottledLLM, create_llm
from devtool_scout.models import CompanyAnalysis


def test_create_llm_returns_offline_model() -> None:
    llm = create_llm(Settings(devtool_scout_offline=True))
    assert isinstance(llm, OfflineChatModel)


def test_offline_llm_structured_output() -> None:
    llm = OfflineChatModel()
    structured = llm.with_structured_output(CompanyAnalysis)
    result = structured.invoke([HumanMessage(content="Analyze ToolAlpha")])
    assert isinstance(result, CompanyAnalysis)
    assert result.pricing_model == "Freemium"
    assert result.api_available is True


def test_throttled_llm_paces_calls() -> None:
    limiter = RateLimiter(min_interval_seconds=0.05)
    llm = ThrottledLLM(OfflineChatModel(), limiter)

    llm.invoke([HumanMessage(content="one")])
    started = time.monotonic()
    llm.invoke([HumanMessage(content="two")])
    result = llm.with_structured_output(CompanyAnalysis).invoke(
        [HumanMessage(content="three")]
    )

    assert time.monotonic() - started >= 0.08
    assert isinstance(result, CompanyAnalysis)
