from typing import Any, cast

import structlog
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from .config import Settings, get_settings
from .llm import create_llm
from .models import CompanyAnalysis, CompanyInfo, ResearchState
from .prompts import DeveloperToolsPrompts
from .tools.firecrawl import FirecrawlService, OfflineFirecrawlService

logger = structlog.get_logger(__name__)


class Workflow:
    def __init__(
        self,
        firecrawl: Any | None = None,
        llm: Any | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.firecrawl = firecrawl or self._build_firecrawl()
        self.llm = llm or create_llm(self.settings)
        self.prompts = DeveloperToolsPrompts()
        self.workflow = self._build_workflow()

    def _build_firecrawl(self) -> Any:
        if self.settings.devtool_scout_offline:
            return OfflineFirecrawlService()
        return FirecrawlService(api_key=self.settings.firecrawl_api_key)

    def _build_workflow(self) -> Any:
        graph = StateGraph(ResearchState)
        graph.add_node("extract_tools", self._extract_tools_step)
        graph.add_node("research", self._research_step)
        graph.add_node("analyze", self._analyze_step)

        graph.set_entry_point("extract_tools")
        graph.add_edge("extract_tools", "research")
        graph.add_edge("research", "analyze")
        graph.add_edge("analyze", END)
        return graph.compile()

    @staticmethod
    def _result_value(result: Any, key: str, default: Any = "") -> Any:
        if isinstance(result, dict):
            return result.get(key, default)
        return getattr(result, key, default)

    @classmethod
    def _metadata_value(cls, result: Any, key: str, default: Any = "") -> Any:
        metadata = cls._result_value(result, "metadata", {})
        return cls._result_value(metadata, key, default)

    def _extract_tools_step(self, state: ResearchState) -> dict[str, Any]:
        logger.info("extracting_tools", query=state.query)

        article_query = f"{state.query} tools comparison best alternatives"
        search_results = self.firecrawl.search_companies(article_query, num_results=3)
        search_data = getattr(search_results, "data", []) or []

        all_content = ""
        for result in search_data:
            url = self._result_value(result, "url", "")
            if not url:
                continue
            scraped = self.firecrawl.scrape_company_pages(url=url)
            markdown = getattr(scraped, "markdown", "") if scraped else ""
            if markdown:
                all_content += markdown[:1500] + "\n\n"

        messages: list[BaseMessage] = [
            SystemMessage(content=self.prompts.TOOL_EXTRACTION_SYSTEM),
            HumanMessage(content=self.prompts.tool_extraction_user(state.query, all_content)),
        ]

        try:
            response = self.llm.invoke(messages)
            tool_names = [
                name.strip() for name in str(response.content).strip().split("\n") if name.strip()
            ]
            logger.info("extracted_tools", tools=tool_names[:5])
            return {"extracted_tools": tool_names}
        except Exception as exc:
            logger.warning("tool_extraction_failed", error=str(exc))
            return {"extracted_tools": []}

    def _analyze_company_content(self, company_name: str, content: str) -> CompanyAnalysis:
        structured_llm = self.llm.with_structured_output(CompanyAnalysis)
        messages: list[BaseMessage] = [
            SystemMessage(content=self.prompts.TOOL_ANALYSIS_SYSTEM),
            HumanMessage(content=self.prompts.tool_analysis_user(company_name, content)),
        ]

        try:
            analysis = structured_llm.invoke(messages)
            return cast(CompanyAnalysis, analysis)
        except Exception as exc:
            logger.warning("company_analysis_failed", company=company_name, error=str(exc))
            return CompanyAnalysis(
                pricing_model="Unknown",
                is_open_source=None,
                tech_stack=[],
                description="Analysis failed",
                api_available=None,
                language_support=[],
                integration_capabilities=[],
            )

    def _research_step(self, state: ResearchState) -> dict[str, Any]:
        extracted_tools = getattr(state, "extracted_tools", [])

        if not extracted_tools:
            logger.info("no_extracted_tools_using_fallback", query=state.query)
            search_results = self.firecrawl.search_companies(state.query, num_results=4)
            search_data = getattr(search_results, "data", []) or []
            tool_names = [
                str(self._metadata_value(result, "title", "Unknown")) for result in search_data
            ]
        else:
            tool_names = extracted_tools[:4]

        logger.info("researching_tools", tools=tool_names)

        companies = []
        for tool_name in tool_names:
            tool_search_results = self.firecrawl.search_companies(
                f"{tool_name} official site",
                num_results=1,
            )
            search_data = getattr(tool_search_results, "data", []) or []
            if not search_data:
                continue

            result = search_data[0]
            url = str(self._result_value(result, "url", ""))
            company = CompanyInfo(
                name=tool_name,
                description=str(self._result_value(result, "markdown", "")),
                website=url,
            )

            scraped = self.firecrawl.scrape_company_pages(url)
            markdown = getattr(scraped, "markdown", "") if scraped else ""
            if markdown:
                analysis = self._analyze_company_content(company.name, markdown)
                company.pricing_model = analysis.pricing_model
                company.is_open_source = analysis.is_open_source
                company.tech_stack = analysis.tech_stack
                company.description = analysis.description
                company.api_available = analysis.api_available
                company.language_support = analysis.language_support
                company.integration_capabilities = analysis.integration_capabilities

            companies.append(company)

        return {"companies": companies}

    def _analyze_step(self, state: ResearchState) -> dict[str, Any]:
        logger.info("generating_recommendation", company_count=len(state.companies))
        company_data = ", ".join(company.model_dump_json() for company in state.companies)
        messages: list[BaseMessage] = [
            SystemMessage(content=self.prompts.RECOMMENDATIONS_SYSTEM),
            HumanMessage(content=self.prompts.recommendations_user(state.query, company_data)),
        ]

        try:
            response = self.llm.invoke(messages)
            return {"analysis": str(response.content)}
        except Exception as exc:
            logger.warning("recommendation_failed", error=str(exc))
            fallback = (
                "Recommendation temporarily unavailable because the model API quota "
                "was exceeded. Please retry later, switch to a different model/API key, "
                "or reduce request volume."
            )
            return {"analysis": fallback}

    def run(self, query: str) -> ResearchState:
        initial_state = ResearchState(query=query)
        final_state = self.workflow.invoke(initial_state)
        return ResearchState.model_validate(final_state)
