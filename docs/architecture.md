# DevTool Scout Architecture

This document describes the current implementation, not a hypothetical target state.

## Goals

- Turn a broad developer-tool query into a cited recommendation report.
- Research candidate tools in parallel rather than sequentially.
- Preserve typed intermediate state and explicit node boundaries.
- Distinguish provider failures from valid empty evidence.
- Support deterministic offline development, tests, and CI.
- Expose the agent through both a scriptable CLI and an HTTP/SSE service.
- Keep the default stack low-cost: free retrieval is the baseline; paid retrieval is optional.

## Non-goals for the current implementation

- Multi-tenant SaaS behavior
- Authentication, authorization, quotas, or rate limiting
- Durable API job/event storage
- Real-time token streaming from the LLM
- Complete factuality guarantees from citations
- Production-grade observability/tracing

## Runtime topology

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Interfaces                                                           │
│                                                                      │
│   Typer CLI                    FastAPI                               │
│   ─ research                   ─ POST /research                      │
│   ─ evals run                  ─ GET /research/{id}                  │
│   ─ serve                      ─ GET /research/{id}/stream (SSE)     │
│                                ─ GET /health[z]                      │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────┐
│ Agent orchestration                                                  │
│                                                                      │
│   planner ──Send──▶ research_tool workers ──▶ critic ──▶ approval?   │
│                                                     │                │
│                                                     ▼                │
│                                                synthesizer           │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────┐
│ Providers and support services                                       │
│                                                                      │
│   LLM factory          RetrievalService           GitHubService      │
│   ─ Gemini live        ─ DDG + trafilatura        ─ REST signals     │
│   ─ OfflineChatModel   ─ optional Firecrawl       ─ offline fixture  │
│                        ─ diskcache / retries                         │
│                                                                      │
│   CLI persistence: SqliteSaver checkpoints                           │
│   API jobs: in-memory ResearchJobManager + event replay              │
└──────────────────────────────────────────────────────────────────────┘
```

## Agent graph

The graph is defined in `src/devtool_scout/agents/graph.py`; node behavior lives in `src/devtool_scout/agents/nodes.py`.

```text
planner
   │
   ├─ Send(research_tool, Tool A)
   ├─ Send(research_tool, Tool B)
   └─ Send(research_tool, Tool C)
          │
          ▼
        critic
          ├─ weak evidence + attempts left ─▶ Send(research_tool, retry)
          ├─ approval required ─▶ approval_gate ─▶ synthesizer | END
          └─ sufficient evidence ─▶ synthesizer
                                      │
                                      ▼
                                    END
```

### Planner

Input: `query`

Output:

- `sub_questions`
- `candidate_tools`

The planner uses a structured `ResearchPlan` output. If the model path fails, the node falls back to an empty plan; the graph can then synthesize an insufficient-evidence response rather than crash.

### Parallel research workers

LangGraph `Send` launches one `research_tool` node per candidate tool. Each worker executes a bounded evidence pipeline:

1. Build a targeted search query.
2. Call `RetrievalService.search`.
3. Try up to three returned URLs.
4. Scrape the first usable page into markdown.
5. Analyze the page into `CompanyAnalysis`.
6. Extract `Citation` objects.
7. Discover and query GitHub signals when possible.
8. Compute `evidence_score`.
9. Return `ToolResearchResult`.

A failed first URL does not end the worker. The worker records provider errors distinctly from valid empty results.

### Reducer

`tool_results` is an append-only reduced field:

```python
tool_results: Annotated[list[ToolResearchResult], operator.add]
```

Parallel workers append results; critic/synthesis logic uses the latest result per tool when retries occur.

### Critic

The critic inspects each latest `ToolResearchResult`. A tool is requeued when:

- `evidence_score < MIN_EVIDENCE_SCORE`, and
- `attempts < MAX_RESEARCH_ATTEMPTS`.

This is deliberately a bounded self-correction loop, not an uncontrolled retry mechanism.

### Approval gate

The CLI can set `require_approval=True`. The graph calls `interrupt()` before synthesis, and `ResearchAgent` resumes with `Command(resume=True|False)` using the same checkpoint thread.

The current API does not expose approval/resume endpoints; API runs use `require_approval=False`.

### Synthesizer

The synthesizer consumes the latest tool results and produces `ResearchReport`:

- `query`
- `recommended_tool`
- `summary`
- `sections`
- `citations`
- `metrics`

Metrics are currently estimated call counts, not traced token/latency/cost measurements.

## Graph state

`ResearchGraphState` is a `TypedDict`, not a monolithic Pydantic object, because LangGraph nodes return partial state updates.

| Field | Purpose |
|---|---|
| `query` | Original user query |
| `sub_questions` | Planner decomposition |
| `candidate_tools` | Tools selected for workers |
| `tool_name` | Current tool for a worker payload |
| `attempt` | Current research attempt |
| `tool_results` | Reduced worker outputs |
| `iteration` | Critic iteration count |
| `max_iterations` | Retry budget |
| `min_evidence_score` | Critic threshold |
| `requeue_tools` | Tools selected for another worker attempt |
| `require_approval` | Whether HITL is enabled |
| `approved` | Approval decision |
| `report` | Final `ResearchReport` |
| `metrics` | Approximate run metrics |

## Retrieval architecture

`RetrievalService` owns provider ordering, caching, retries, normalization, and deduplication.

```text
RETRIEVAL_PROVIDER=auto
   free search/scrape first
   └─ Firecrawl fallback when configured

RETRIEVAL_PROVIDER=free
   DDG + httpx/trafilatura only

RETRIEVAL_PROVIDER=firecrawl
   Firecrawl first
   └─ free provider fallback
```

Provider contracts:

```text
SearchResponse(results: list[SearchResult], error: str | None)
ScrapedPage(markdown: str | None, error: str | None)
```

This avoids conflating:

- provider outage,
- timeout,
- no matching results,
- successfully scraped but empty content.

## API architecture

### Request lifecycle

```text
POST /research
   │ validate ResearchRequest
   │ create ResearchJob(job_id, thread_id, status=queued)
   │ asyncio.create_task(_execute(job))
   ▼
202 Accepted { job_id, status, stream_url }

_execute(job)
   │ emit job_started
   │ graph.astream_events(initial_state)
   │ emit node_started/node_completed/node_failed
   │ extract final report
   │ emit job_completed or job_failed
   ▼
GET /research/{job_id}             → current status + report/error
GET /research/{job_id}/stream      → replay + live SSE events
```

### SSE event contract

Each event is serialized as:

```text
id: <sequence>
event: <event_name>
data: <JSON StreamEvent>
```

`StreamEvent` fields:

- `sequence`
- `event`
- `job_id`
- `data`
- `emitted_at`

Current event names:

- `job_started`
- `node_started`
- `node_completed`
- `node_failed`
- `heartbeat`
- `job_completed`
- `job_failed`

The manager stores events on the job and fans new events out to subscriber queues. A late client gets a replay followed by live events.

### In-memory registry trade-off

`ResearchJobManager` intentionally keeps jobs and subscriber queues in process memory.

Advantages:

- small, readable service boundary;
- no Redis/Postgres dependency;
- sufficient for local development and a single-process demo;
- event replay is straightforward.

Costs:

- jobs disappear on restart;
- no multi-instance deployment;
- no durable resume;
- no backpressure controls beyond unbounded queues.

A production evolution would use a task broker/worker model and persist job/event status in Postgres or Redis.

## Checkpointing and resumability

There are two distinct execution modes:

| Mode | Checkpointed? | Resumable? | Notes |
|---|---:|---:|---|
| CLI `ResearchAgent.run()` | Yes, `SqliteSaver` | Yes, by `thread_id` | Supports interrupt/approval resume |
| API `astream_events()` | No | No | Uses `thread_id` as a correlation ID only |

The first async service implementation exposed a checkpointer compatibility issue. The API path now deliberately uses the async graph without SQLite checkpointing rather than pretending streaming jobs are durable.

## Evaluation integration

`EvalHarness` runs the same agent graph used by the CLI. It does not duplicate the orchestration path.

```text
golden.json ─▶ EvalHarness ─▶ graph.invoke ─▶ metrics + judge ─▶ report.json/md
```

The committed baseline is used by `--gate` to fail CI when gated metrics regress beyond the configured threshold.

See `docs/evals.md` for metric definitions and judge behavior.

## Failure matrix

| Failure | Current behavior | Residual risk |
|---|---|---|
| Search provider fails | Provider error recorded; next provider may be tried in `auto`/`firecrawl` modes | Error taxonomy is still coarse |
| Search returns no results | `no_search_result` recorded; worker returns weak evidence | Planner may propose tools with sparse public docs |
| First scrape fails/times out | Worker tries up to three search URLs | All candidates can still fail |
| Scraped page is empty | Marked `empty_content`; worker degrades gracefully | Search snippets are not used as evidence |
| Analysis LLM fails | Fallback `CompanyAnalysis` | Downstream fields may be unknown |
| Citation extraction fails | Empty citations; lower evidence score | Report can still lack sufficient grounding |
| GitHub API fails | Warning + `github=None` | Objective signals unavailable |
| Critic finds weak evidence | Requeues while attempts remain | Additional API calls/latency |
| Approval rejected | Graph ends without report | API does not expose approval yet |
| Synthesis LLM fails | Fallback report from collected evidence | Narrative quality may be weak |
| API process restarts | In-memory jobs/events are lost | No durable API resume |
| Provider quota exhausted | Node-level fallbacks/weak evidence where implemented | No full model-provider failover chain yet |

## Scaling path

Current bottlenecks are retrieval latency and LLM calls.

Near-term improvements:

- persist job/event state;
- bound worker concurrency;
- add request/job cancellation;
- add real per-node latency and token accounting;
- improve tool→official-site resolution;
- publish live-provider eval metrics.

Production-scale changes:

- move API jobs to a queue/worker topology;
- store reports/events/checkpoints in Postgres;
- use Redis or another broker for SSE fan-out;
- add auth, quotas, rate limits, and tenant isolation;
- add OpenTelemetry/Langfuse tracing and dashboards.

## Design records

- `docs/adr/001-send-api-vs-asyncio.md`
- `docs/adr/002-eval-methodology.md`
- `docs/adr/003-citation-design.md`
