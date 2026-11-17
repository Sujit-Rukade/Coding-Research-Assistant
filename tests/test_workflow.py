import io
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from devtool_scout.models import ResearchState
from devtool_scout.workflow import Workflow


class WorkflowExtractionTests(unittest.TestCase):
    def test_extract_tools_step_passes_scraped_content_to_llm(self):
        firecrawl = Mock()
        firecrawl.search_companies.return_value = SimpleNamespace(
            data=[{"url": "https://example.com/devtools-comparison"}]
        )
        firecrawl.scrape_company_pages.return_value = SimpleNamespace(
            markdown="ToolAlpha comparison content"
        )

        llm = Mock()
        llm.invoke.return_value = SimpleNamespace(content="ToolAlpha\nToolBeta")

        workflow = Workflow(firecrawl=firecrawl, llm=llm)
        with patch("sys.stdout", new_callable=io.StringIO):
            result = workflow._extract_tools_step(ResearchState(query="best backend framework"))

        self.assertEqual(result["extracted_tools"], ["ToolAlpha", "ToolBeta"])
        human_message = llm.invoke.call_args.args[0][1]
        self.assertIn("ToolAlpha comparison content", human_message.content)


if __name__ == "__main__":
    unittest.main()
