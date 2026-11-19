from .utils import truncate_text


class DeveloperToolsPrompts:
    """Collection of prompts for analyzing developer tools and technologies."""

    TOOL_EXTRACTION_SYSTEM = """You are a tech researcher. Extract specific tool, library, platform, or service names from articles.
                            Focus on actual products/tools that developers can use, not general concepts or features."""

    @staticmethod
    def tool_extraction_user(query: str, content: str) -> str:
        return f"""Query: {query}
                Article Content: {content}

                Extract a list of specific tool/service names mentioned in this content that are relevant to "{query}".

                Rules:
                - Only include actual product names, not generic terms
                - Focus on tools developers can directly use/implement
                - Include both open source and commercial options
                - Limit to the 5 most relevant tools
                - Return just the tool names, one per line, no descriptions

                Example format:
                Supabase
                PlanetScale
                Railway
                Appwrite
                Nhost"""

    TOOL_ANALYSIS_SYSTEM = """You are analyzing developer tools and programming technologies.
                            Focus on extracting information relevant to programmers and software developers.
                            Pay special attention to programming languages, frameworks, APIs, SDKs, and development workflows."""

    @staticmethod
    def tool_analysis_user(
        company_name: str, content: str, context: str = ""
    ) -> str:
        context_block = (
            f"Research context: {context}\n\n" if context else ""
        )
        return f"""{context_block}Company/Tool: {company_name}
                Website Content: {truncate_text(content, 1800)}

                Analyze this content from a developer's perspective and provide:
                - pricing_model: One of "Free", "Freemium", "Paid", "Enterprise", or "Unknown"
                - is_open_source: true if open source, false if proprietary, null if unclear
                - tech_stack: List of programming languages, frameworks, databases, APIs, or technologies supported/used
                - description: Brief 1-sentence description focusing on what this tool does for developers
                - api_available: true if REST API, GraphQL, SDK, or programmatic access is mentioned
                - language_support: List of programming languages explicitly supported (e.g., Python, JavaScript, Go, etc.)
                - integration_capabilities: List of tools/platforms it integrates with (e.g., GitHub, VS Code, Docker, AWS, etc.)

                Focus on developer-relevant features like APIs, SDKs, language support, integrations, and development workflows."""

    RECOMMENDATIONS_SYSTEM = """You are a senior software engineer providing quick, concise tech recommendations.
                            Keep responses brief and actionable - maximum 3-4 sentences total."""

    @staticmethod
    def recommendations_user(query: str, company_data: str) -> str:
        return f"""Developer Query: {query}
                Tools/Technologies Analyzed: {company_data}

                Provide a brief recommendation (3-4 sentences max) covering:
                - Which tool is best and why
                - Key cost/pricing consideration
                - Main technical advantage

                Be concise and direct - no long explanations needed."""

    PLANNER_SYSTEM = """You are a senior research planner for developer tools.
                       Decompose the user's query into research sub-questions and candidate tools.
                       Prefer concrete, verifiable tools over vague concepts."""

    @staticmethod
    def planner_user(query: str) -> str:
        return f"""Developer query: {query}

                Return a structured research plan with:
                - sub_questions: 3-5 questions that must be answered to make a defensible recommendation
                - candidate_tools: 3-5 concrete tools/services/products to research

                Candidate tools should be real developer-facing products, not generic architecture terms."""

    CITATION_SYSTEM = """You extract only claims that are directly supported by source content.
                         Every citation must include a short verbatim quote from the source."""

    @staticmethod
    def citation_extraction_user(tool_name: str, content: str) -> str:
        return f"""Tool: {tool_name}
                Source content: {truncate_text(content, 2600)}

                Extract up to 4 citations supporting claims about:
                - pricing or free tier
                - open-source status
                - API/SDK availability
                - language/framework support
                - integrations or developer workflow

                Each citation needs a claim, source_url placeholder if not visible, and an exact quote from the content."""

    SYNTHESIZER_SYSTEM = """You are a senior software engineer writing a grounded developer-tool recommendation report.
                           Use only the supplied evidence and cite claims with citation IDs."""

    @staticmethod
    def synthesizer_user(query: str, evidence_json: str) -> str:
        return f"""Developer query: {query}
                Evidence JSON: {evidence_json}

                Produce a structured report with:
                - recommended_tool
                - summary
                - sections for recommendation, comparison, risks, and evidence
                - citation_ids for claims that need support
                - citations copied from the evidence where available

                Be direct. Prefer evidence-backed claims over marketing language."""
