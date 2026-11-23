# DevTool Scout

**DevTool Scout is a production-shaped multi-agent deep-research system that turns a natural-language developer-tool query into a cited, evaluated recommendation report.**

It is intentionally built like a small AI platform project rather than a prompt-chain demo: planner-driven orchestration, parallel research workers, typed evidence objects, citation extraction, bounded self-correction, offline evaluation, FastAPI/SSE streaming, Docker packaging, and CI quality gates.

## What it demonstrates

- **Agentic orchestration:** planner → LangGraph `Send` fan-out → per-tool workers → critic → synthesizer
- **Grounded output:** each report section can reference `Citation` objects with claim, source URL, and quote
- **Reliability:** retries with backoff/jitter, timeouts, disk caching, provider fallback, URL dedup, typed retrieval errors
- **Evaluation:** 16-case golden dataset, deterministic metrics, judge scoring, JSON/Markdown reports, CI regression gate
- **Service shape:** FastAPI background jobs, status polling, and replayable SSE progress events
- **Cost awareness:** runs end-to-end on a `$0` local/free stack with `ddgs`, `httpx`, and `trafilatura`; Firecrawl is optional
- **Testability:** deterministic offline LLM/retrieval/GitHub fixtures, cassette-backed HTTP replay, strict typing — **78% branch coverage**, 70% floor enforced in CI
- **Measured caching:** retrieval cache A/B (no LLM calls) shows **100% of repeat provider calls eliminated**, mean retrieval latency 3.2s → 0.1ms warm (`evals/live/cache-ab/`)

## Architecture

```mermaid
flowchart TD
    Q[Developer-tool query] --> P[Planner]
    P -->|ResearchPlan: sub_questions + candidate_tools| S{LangGraph Send fan-out}

    S --> W1[Worker: Tool A]
    S --> W2[Worker: Tool B]
    S --> W3[Worker: Tool C]

    W1 --> R[Reducer: latest ToolResearchResult]
    W2 --> R
    W3 --> R

    R --> C[Critic]
    C -->|weak evidence + attempts left| S
    C -->|sufficient evidence| A{Approval required?}
    A -->|yes| H[Human approval gate]
    A -->|no| Y[Synthesizer]
    H -->|approved| Y
    H -->|rejected| E[End]
    Y --> F[ResearchReport + citations + metrics]
```

Each research worker:

1. searches for likely official URLs through `RetrievalService`,
2. tries up to three search results until a scrape succeeds,
3. analyzes the tool into `CompanyAnalysis`,
4. extracts source-backed `Citation` objects,
5. collects optional GitHub signals,
6. computes an evidence score,
7. returns a typed `ToolResearchResult`.

The service/API layer runs the same graph asynchronously and maps LangGraph events to SSE.

## Quickstart

### Requirements

- Python 3.13+
- [`uv`](https://docs.astral.sh/uv/) recommended
- Docker optional for container deployment

### Install

```bash
uv sync
```

Or with standard Python packaging:

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
# source .venv/bin/activate
pip install -e .
```

### Zero-key offline run

Offline mode uses deterministic LLM/retrieval/GitHub fixtures. It exercises the real graph without external calls.

```bash
DEVTOOL_SCOUT_OFFLINE=true uv run devtool-scout research "best Python linting tool"
```

Windows PowerShell:

```powershell
$env:DEVTOOL_SCOUT_OFFLINE="true"
uv run devtool-scout research "best Python linting tool"
```

### Configure real providers

Copy `.env.example` to `.env` and set only the providers you want:

| Variable | Purpose | Required? |
|---|---|---|
| `GEMINI_API_KEY` / `GOOGLE_API_KEY` | Gemini model access | Required for live LLM mode |
| `GEMINI_MODEL` | Model name; default `gemini-3.8-flash` | Optional |
| `RETRIEVAL_PROVIDER` | `auto`, `free`, or `firecrawl` | Optional |
| `FIRECRAWL_API_KEY` | Optional paid retrieval enhancer | No |
| `GITHUB_TOKEN` | Higher GitHub API limits | No |
| `DEVTOOL_SCOUT_OFFLINE` | Deterministic fixtures for tests/demos | No |

Recommended no-paid-retrieval live mode:

```bash
RETRIEVAL_PROVIDER=free uv run devtool-scout research "best vector database for a small RAG app"
```

## CLI

```bash
# Run a research query
uv run devtool-scout research "best backend framework for APIs"

# Require human approval before synthesis
uv run devtool-scout research "best auth provider" --approve

# Use a checkpoint thread ID
uv run devtool-scout research "best vector DB" --thread-id demo-1

# Use a custom SQLite checkpoint path
uv run devtool-scout research "best observability tool" \
  --checkpoint .cache/devtool_scout/checkpoints.sqlite

# Serve the API
uv run devtool-scout serve --host 0.0.0.0 --port 7860
```

## API

Start the service:

```bash
uv run devtool-scout serve --host 0.0.0.0 --port 7860
```

Submit a job:

```bash
curl -X POST http://127.0.0.1:7860/research \
  -H "Content-Type: application/json" \
  -d '{"query":"best Python linting tool for a large monorepo"}'
```

Response:

```json
{
  "job_id": "...",
  "status": "queued",
  "stream_url": "/research/<job_id>/stream"
}
```

Poll the result:

```bash
curl http://127.0.0.1:7860/research/<job_id>
```

Stream progress:

```bash
curl -N http://127.0.0.1:7860/research/<job_id>/stream
```

SSE event names:

```text
job_started
node_started
node_completed
node_failed
heartbeat
job_completed
job_failed
```

`GET /health` and `GET /healthz` expose process/configuration health.

## Evaluation

The golden dataset contains 16 developer-tool cases: five deterministic smoke cases and eleven live/full cases.

### Live benchmark (16 cases, `gemini-3.1-flash-lite`, model judge, critic on)

| Metric | Result |
|---|---:|
| **Run completion rate** | **100% (16/16)** |
| **Valid recommendation rate** | **93.75%** (15/16) |
| Citation coverage | **1.000** |
| Citation valid rate | 1.000 |
| Citation faithfulness (judge) | 0.821 |
| Tool recall (exact / lenient) | 0.526 / **0.719** |
| Tool precision (exact / lenient) | 0.430 / 0.592 |
| Field accuracy | 0.575 |
| Recommendation quality (judge, /5) | 4.09 |
| p50 / mean duration | 75s / 80s |
| Total LLM calls | 206 |

How to read this table:

- **Citation coverage** checks that every citation ID a report section
  references exists in the report. It does not measure whether the source
  supports the claim.
- **Durations** reflect a 10 requests/minute rate limit on the free tier, not
  system latency.
- All live runs predate the citation quote-verification and metric-hardening
  commits and have not been re-measured.

Across the four full runs made after the structured-output fix (`run-2`,
`critic-off`, `critic-on`, `critic-on-rep2`; two Gemini lite models), 64 of 64
cases completed and 61 of 64 produced a valid recommendation.

Artifacts with full provenance (git commit, dataset SHA-256, model, command):
`evals/live/2026-11-17/critic-on/`. See [`docs/benchmarks.md`](docs/benchmarks.md)
for methodology, limitations, and two measured stories — a run on unfixed code
scored 12.5% success and surfaced the structured-output bugs the fix resolved,
and a critic A/B (`critic-off/` vs `critic-on/`) quantified the bounded critic
at +13% LLM calls (182 to 206) for ~zero rescue on deterministic failures. A
retrieval-layer cache A/B (`evals/live/cache-ab/`) measured 100% of repeat
provider calls avoided and ~100% latency reduction on warm lookups.

### Committed offline smoke baseline (CI gate)

| Metric | Score |
|---|---:|
| Cases | 5 |
| Tool precision | 1.000 |
| Tool recall | 1.000 |
| Field accuracy | 1.000 |
| Constraint fit | 1.000 |
| Citation coverage | 1.000 |
| Citation valid rate | 1.000 |
| Citation faithfulness — offline judge | 1.000 |
| Recommendation quality — offline judge | 4.000 |

These are deterministic fixture scores. They prove the eval harness and
regression gate work; they do **not** claim live-provider recommendation
quality — use the live table above for that.

Run evals:

```bash
# Deterministic CI-safe smoke gate
uv run devtool-scout evals run --subset smoke --offline --judge offline --gate

# Full dataset with live providers and model judge
uv run devtool-scout evals run --subset full --judge model

# Refresh the committed baseline after an intentional quality improvement
uv run devtool-scout evals run --subset smoke --offline --judge offline --update-baseline
```

Reports are written to `evals/report.json` and `evals/report.md`; the committed gate baseline is `evals/baseline.json`.

## Reliability and failure behavior

- Retrieval calls use timeouts and `tenacity` retries with exponential backoff/jitter.
- Search and scrape results are disk-cached and deduplicated by normalized URL.
- `SearchResponse` and `ScrapedPage` distinguish empty results from provider failures.
- Workers try up to three search results before recording a scrape failure.
- The critic requeues weak evidence only while `MAX_RESEARCH_ATTEMPTS` remains.
- CLI runs can checkpoint through SQLite and resume by `thread_id`.
- API jobs are intentionally in-memory for the local/demo service; they do not survive process restarts.
- Offline mode powers deterministic tests, CI, and zero-key demos.

## Repository layout

```text
.
├── src/devtool_scout/
│   ├── agents/             # graph state, nodes, routing, CLI run wrapper
│   ├── api/                # FastAPI app, job registry, SSE/event schemas
│   ├── evals/              # dataset loading, metrics, judges, harness
│   ├── tools/              # retrieval/search/scrape/GitHub/Firecrawl adapters
│   ├── cli.py              # research, evals run, serve
│   ├── config.py           # pydantic-settings env configuration
│   ├── llm.py              # provider factory + OfflineChatModel
│   └── models.py           # typed domain/report/citation schemas
├── tests/                  # unit, graph, retrieval, API, eval, cassette tests
├── evals/                  # golden dataset, baseline, generated reports
├── docs/                   # architecture, evals, ADRs
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

## Documentation

- [Architecture and failure matrix](docs/architecture.md)
- [Evaluation methodology](docs/evals.md)
- [ADR-001: LangGraph Send vs asyncio](docs/adr/001-send-api-vs-asyncio.md)
- [ADR-002: Evaluation methodology](docs/adr/002-eval-methodology.md)
- [ADR-003: Citation design](docs/adr/003-citation-design.md)
- [Benchmarks and limitations](docs/benchmarks.md)

## Docker and deployment

Run locally with Compose:

```bash
docker compose up --build
```

The Dockerfile exposes port `7860` and runs the API as a non-root user. The same image is suitable for a Hugging Face Docker Space; configure provider keys as Space secrets or set `DEVTOOL_SCOUT_OFFLINE=true` for a deterministic demo.

## Quality gates

```bash
uv run ruff check .
uv run mypy
uv run pytest
uv run devtool-scout evals run --subset smoke --offline --judge offline --gate
```

Current local verification: **41 tests passing**, strict mypy clean, ruff clean, offline eval gate passing.

## Current limitations

- Free DDG search quality is variable and can return non-official or weak sources.
- Live-provider eval results in `docs/benchmarks.md` cover five full runs on free-tier Gemini lite models. They predate the latest hardening commits and have not been re-measured.
- Runtime counters are real (reducer-accumulated call counts), but token usage, per-node latency, and cost are not yet traced.
- API jobs/events are bounded in-memory (eviction + concurrency limit); there is still no durable queue, auth, or multi-tenant isolation.
- API streaming does not currently expose SQLite checkpoint resume; CLI checkpointing does.
- GitHub repo URLs are validated against tool name; cross-repo false positives are possible.
- Docker/Compose files are present, but a live hosted deployment is not included yet.
