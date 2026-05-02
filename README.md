# DevTool Scout
**AI-Powered Developer Tool Research Engine** - A multi-stage LLM workflow that turns messy web data into structured technical insights and actionable tool recommendations.

## 🚀 Overview
DevTool Scout is a CLI-based research system for evaluating developer tools from a single natural-language query.  
It automates discovery, comparison, and recommendation by combining web search/scraping with structured LLM analysis.  
The project solves a real workflow pain point: manually comparing tools across blogs, docs, and pricing pages takes too much time.  
It is useful for engineers, startup teams, and technical decision-makers who need fast, defensible shortlists.

## ✨ Key Features
- Multi-stage LangGraph pipeline (`extract -> research -> analyze`) for clear orchestration
- Web discovery and page scraping via Firecrawl
- Structured LLM outputs using Pydantic schemas (not brittle free-text parsing)
- Developer-centric analysis fields (pricing, OSS status, API availability, language support, integrations)
- Query-to-recommendation flow designed for fast technical evaluation
- Typed state management across workflow steps for maintainability and debuggability

## 🧠 How It Works (High-Level Flow)
1. User enters a developer-tool query in CLI.
2. System searches comparison content and extracts relevant tool names.
3. Each tool is researched by finding/scraping official pages.
4. LLM converts unstructured content into typed analysis fields.
5. Workflow synthesizes findings into a concise recommendation.
6. CLI prints tool-by-tool breakdown and final recommendation.

## 🏗️ Architecture
The system is designed as a stateful, multi-node workflow:
- **Workflow Engine:** LangGraph `StateGraph` coordinates stage transitions.
- **LLM Layer:** Gemini (`langchain-google-genai`) handles extraction, analysis, and recommendation.
- **Retrieval Layer:** Firecrawl search + scrape APIs provide external content.
- **State & Data Contracts:** Pydantic models (`ResearchState`, `CompanyInfo`, `CompanyAnalysis`) enforce typed state and structured outputs.

This design separates concerns cleanly: retrieval, reasoning, and final synthesis are modular and independently evolvable.

## 🛠️ Tech Stack
### Languages
- Python 3.13+

### Frameworks / Libraries
- LangGraph
- LangChain
- Pydantic
- python-dotenv

### APIs / Services
- Firecrawl API (search + scraping)
- Google Gemini (via `langchain-google-genai`)

### Tools
- `pip` / `venv` for standard Python setup
- `uv` (optional) for faster dependency sync
- CLI runtime (`python main.py`)

## ⚙️ Setup & Run
### 1) Clone the repository
```bash
git clone https://github.com/Sujit-Rukade/Coding-Research-Assistant.git
cd Coding-Research-Assistant
```

### 2) Install dependencies
#### Option A (standard Python, recommended for GitHub users)
```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
# source .venv/bin/activate
pip install -U pip
pip install -e .
```
Note: `pip install -e .` installs dependencies from `pyproject.toml`, so a separate `requirements.txt` is not required.

#### Option B (`uv`, optional)
```bash
uv sync
```

### 3) Configure environment
Create a `.env` file (copy from `.env.example`) and set:
- `GEMINI_API_KEY`
- `FIRECRAWL_API_KEY`

```bash
cp .env.example .env
```

Fill in your credentials in `.env`.

### 4) Run
With standard Python setup:
```bash
python main.py
```

With `uv`:
```bash
uv run python main.py
```

## 📌 Design Highlights
- **Why LangGraph:** explicit state transitions improve reliability, observability, and extensibility versus monolithic scripts.
- **Why Pydantic structured outputs:** converts LLM responses into typed contracts, reducing downstream parsing failures.
- **Why multi-stage pipeline:** separates extraction, research, and recommendation so each step can be tested, tuned, and retried independently.

These decisions reflect production-style engineering trade-offs, not just prompt chaining.

## 🚧 Challenges & Learnings
- LLM outputs can be inconsistent without strict schemas and fallback handling.
- Scraped web content is noisy; extraction quality depends heavily on filtering and prompt design.
- External APIs introduce latency and failure scenarios (timeouts, empty responses, rate limits).
- Typed state and modular stages make debugging much easier than a single end-to-end prompt.

Key learning: reliable LLM systems require strong software architecture around the model, not just model calls.

## 🔮 Future Improvements
- Parallelize per-tool research to reduce end-to-end latency
- Add caching for repeated queries/tools to lower cost and improve speed
- Build a web UI/API layer for multi-user workflows
- Improve ranking with confidence scoring + evidence attribution
- Add observability (latency, failure rate, parse success, quality signals)
- Introduce robust retry/backoff and typed error taxonomy

## 📂 Project Structure
```text
project-root/
├── main.py
├── pyproject.toml
├── README.md
├── .env.example
├── interview.md
├── src/
│   ├── firecrawl.py
│   ├── models.py
│   ├── prompts.py
│   └── workflow.py
└── uv.lock
```

## 📈 Why This Project Stands Out
- Solves a practical, high-frequency engineering decision problem
- Demonstrates LLM pipeline design beyond simple chat interfaces
- Shows system design thinking: staged workflow, typed state, external API integration
- Highlights scalability awareness through clear optimization paths (parallelism, caching, observability)
- Balances AI flexibility with software-engineering discipline

## 🙋 About the Developer
I am a software engineer focused on building intelligent systems at the intersection of **ML, web development, and backend architecture**.  
I enjoy creating products that combine practical UX with strong engineering foundations - especially systems that turn unstructured data into reliable, decision-ready insights.
