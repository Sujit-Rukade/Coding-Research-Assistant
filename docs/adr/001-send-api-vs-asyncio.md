# ADR-001: Use LangGraph `Send` for parallel research workers

- Status: Accepted
- Date: 2026-11-15

## Context

The original workflow researched tools sequentially inside one graph node. That made latency scale linearly with candidate tools and hid per-tool failures inside a loop.

The new system needs:

- one isolated research task per candidate tool,
- a shared state reducer for results,
- visible per-tool progress for API streaming,
- bounded retry behavior through the critic,
- checkpoint-friendly orchestration on the CLI path.

## Decision

Use LangGraph `Send` to fan out one `research_tool` node per candidate tool.

Each `Send` receives a small worker payload containing:

- `query`
- `sub_questions`
- `tool_name`
- `attempt`
- retry/evidence thresholds

Worker outputs are appended through the `tool_results` reducer.

## Alternatives considered

### `asyncio.gather` inside a single node

This would be simpler but weaker:

- per-tool execution is not a graph-visible unit;
- retries and checkpoint boundaries are harder to inspect;
- SSE progress would expose only the parent node;
- failures would need custom per-task bookkeeping.

### One sequential `for` loop

This is the original design. It is simple but has poor latency and does not model the natural map-reduce structure of per-tool research.

### A separate task queue

This is more production-scalable but too heavy for the current local/demo scope. It also adds operational dependencies before the core agent behavior is proven.

## Consequences

Positive:

- per-tool research runs in parallel;
- each worker has explicit input/output boundaries;
- critic retries can target only weak tools;
- LangGraph event streaming can report worker progress;
- the architecture is easier to explain and test.

Negative:

- graph routing is more complex than a linear workflow;
- reducer ordering means downstream logic must use the latest result per tool;
- unbounded candidate counts could still create too much concurrency, so production would need a worker cap.

## Validation

- Graph tests verify `Send` fan-out produces one result per candidate tool.
- Critic tests verify weak tools can be requeued without exceeding the attempt budget.
- API tests verify node-level events are emitted through SSE.

## Future work

- Add a configurable maximum worker concurrency limit.
- Add per-worker cancellation/timeouts at the graph boundary.
- Record per-worker latency and provider-call counts in traced metrics.
