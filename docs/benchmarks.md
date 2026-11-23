# Benchmarks

Live evaluation results on the full 16-case golden dataset. Every number below
comes from a committed artifact under `evals/live/` — report JSON, Markdown
summary, and a `manifest.json` recording the git commit, dataset SHA-256, model,
provider, and exact command.

## Methodology

- **Dataset:** `evals/dataset/golden.json` — 16 cases
  (SHA-256 `80a9e83e…b13c4`, see each run's `manifest.json`)
- **Model:** `gemini-3.5-flash-lite` via `google_genai` (free tier)
- **Retrieval:** `auto` (DDG/trafilatura primary, Firecrawl fallback)
- **Judge:** `--judge model` (LLM-as-judge for faithfulness/quality scores)
- **Pacing:** `LLM_REQUESTS_PER_MINUTE=15`
- **Command:** `uv run devtool-scout evals run --subset full --judge model --output-dir evals/live/<date>/run-N`

## Results

Strict metrics from `report.json`; **lenient** and **valid-rec** values are
re-scored from the same stored cases (`rescored_metrics.json` in each run dir)
using `tool_names_match` — see "Metric definitions" below.

| Metric | run-1 (before fix) | run-2 (after fix) |
|---|---|---|
| Run completion rate | 12.5% (2/16) | 100% (16/16) |
| **Valid recommendation rate** | — | **93.75%** (15/16; 1 case emitted `None`) |
| Tool recall (exact) | 0.109 | 0.464 |
| **Tool recall (lenient)** | 0.125 | **0.562** |
| Tool precision (exact) | 0.100 | 0.484 |
| Tool precision (lenient) | 0.113 | 0.575 |
| Citation coverage | 0.062 | **0.875** |
| Citation valid rate | 1.000 | 1.000 |
| Citation faithfulness (judge) | 0.500 | 0.898 |
| Recommendation quality (judge, /5) | 1.44 | 2.58 |
| Mean duration | 107s | 158s |
| p50 duration | 101s | 126s |
| p95 duration | 227s | 923s |
| Total LLM calls | 261 | 192 |
| Total retrieval calls | 232 | 160 |
| Cache hits | 108 | 42 |
| Provider fallbacks | 9 | 5 |
| Critic iterations | 4 | 26 |

Artifacts: `evals/live/2026-11-17/run-1/`, `evals/live/2026-11-17/run-2/`
(`report.json`, `report.md`, `manifest.json`, `rescored_metrics.json` each).

## Metric definitions

- **Run completion rate** — fraction of cases where the graph finished without
  an exception (includes degraded/fallback reports).
- **Valid recommendation rate** — of completed runs, fraction whose
  `recommended_tool` is a real tool name (not `None`/"No recommendation").
  This is the stricter, more honest "did it actually answer" number.
- **Tool recall/precision (exact)** — set match after alphanumeric
  normalization only.
- **Tool recall/precision (lenient)** — credits tool-family identification:
  token-subset or ≥4-char-prefix equivalence ("GitLab CI" ≡ "GitLab CI/CD",
  "Chroma" ≡ "ChromaDB", "Traefik" ≡ "Traefik Proxy"). Both numbers are
  reported — the exact↔lenient gap quantifies how much of a "miss" is naming
  surface-form vs a genuinely wrong/missing tool.
- **Citation coverage** — referential integrity: of the citation IDs that report
  sections reference, the share that exist in the report's citation list. It
  does not measure whether a claim is supported by its source.
- **Constraint fit** — `passed / checks` over a case's `must_include` and
  `must_exclude` lists, exact-normalized matching. Cases with no constraints
  score 1.0 (see limitations).

## Critic A/B benchmark (`gemini-3.1-flash-lite`, same dataset/config)

Controlled comparison of the bounded critic: `MAX_RESEARCH_ATTEMPTS=1`
(single pass, no requeue) vs `=2` (default, one requeue round).

| Metric | critic-off | critic-on | Delta |
|---|---|---|---|
| Run completion rate | 100% (16/16) | 100% (16/16) | 0 |
| Valid recommendation rate | 93.75% | 93.75% | 0 |
| Tool recall (exact) | 0.526 | 0.526 | 0 |
| Tool recall (lenient) | 0.719 | 0.719 | 0 |
| Tool precision (exact) | 0.424 | 0.430 | +0.006 |
| Tool precision (lenient) | 0.596 | 0.592 | −0.004 |
| Field accuracy | 0.575 | 0.575 | 0 |
| Constraint fit | 0.813 | 0.813 | 0 |
| Citation coverage | 1.000 | 1.000 | 0 |
| Citation faithfulness (judge) | 0.889 | 0.821 | −0.068 |
| Recommendation quality (judge, /5) | 3.94 | 4.09 | +0.16 |
| Mean duration | 70.5s | 80.0s | **+13.5%** |
| p50 duration | 73.2s | 74.5s | +1.8% |
| Total LLM calls | 182 | 206 | **+13.2%** |
| Total retrieval calls | 150 | 174 | +16.0% |
| Critic iterations | 16 | 22 | 6 requeues |

**Verdict:** on this model, the critic's measurable benefit is ~zero —
6 cases triggered requeues and **none of those 6 cases changed on any
deterministic metric** (one other case, `python-orm`, moved precision because
its recommended-tool string changed). Root cause:
retries run at `temperature=0` against the *same* scraped content, so a `None`
structured-output failure deterministically reproduces itself. The critic
rescues *stochastic* failures (run-2's earlier `gemini-3.5-flash-lite` run
showed real rescues: Milvus 0.5→0.8, Pinecone 0.5→0.7), not systematic ones.

**Engineering takeaway:** the bound is what makes this safe — worst case is one
extra worker pass (+13% calls), not an unbounded retry loop. To make retries
*productive*, they need diversity: a different source URL, non-zero
temperature, or a modified prompt — not an identical re-invocation.

Artifacts: `evals/live/2026-11-17/critic-off/`, `evals/live/2026-11-17/critic-on/`.

**Confound to keep in mind:** the two arms did not share cache state. critic-off
ran first (82 cache hits, 68 misses); critic-on ran afterwards on a fully warm
cache (174 hits, 0 misses). Both arms therefore read the same pages, which
isolates the critic's effect on model calls, but the duration deltas above are
not a clean comparison. The LLM-call delta (+13.2%) is the number to trust.
Since this benchmark, second attempts issue a different search query; that
change has not been re-measured.

## Repeat run with a separate judge model (rep-2)

Same system configuration as critic-on (`gemini-3.1-flash-lite`,
`MAX_RESEARCH_ATTEMPTS=2`), run a day later with
`--judge-model gemini-3.5-flash-lite`. Manifest commit: `90d9905`,
published as `fd1371f` (see the provenance note under limitations).

| Metric | critic-on (rep-1) | rep-2 |
|---|---|---|
| Run completion rate | 100% (16/16) | 100% (16/16) |
| Valid recommendation rate | 93.75% (15/16) | 100% (16/16) |
| Tool recall (exact / lenient) | 0.526 / 0.719 | 0.526 / 0.719 |
| Tool precision (exact / lenient) | 0.430 / 0.592 | 0.438 / 0.607 |
| Field accuracy | 0.575 | 0.700 |
| Constraint fit | 0.813 | 0.813 |
| Citation coverage | 1.000 | 1.000 |
| Citation faithfulness (judge) | 0.821 | 0.947 |
| Recommendation quality (judge, /5) | 4.09 | 4.125 |
| Judge model | `gemini-3.1-flash-lite` (system model) | `gemini-3.5-flash-lite` |
| Total LLM calls | 206 | 198 |
| Total retrieval calls | 174 | 166 |
| Cache hits / misses | 174 / 0 | 22 / 144 |
| Provider failures / fallbacks | 0 / 0 | 5 / 5 |
| Critic iterations | 22 | 22 |
| p50 duration | 74.5s | 71.7s |

How to read it:

- Planner candidate sets were identical in 12 of 16 cases and aggregate recall
  was identical. At temperature 0 that is expected; two runs are not a variance
  estimate.
- The final recommended tool differed in 8 of 16 cases (6 substantive changes,
  2 formatting variants). The final answer is not reproducible run to run.
- The recommended tool was inside the labelled set in 10 of 16 cases under
  lenient matching in both runs (8 and 7 under exact matching).
- The two faithfulness scores come from different reports as well as different
  judges, so the 0.821 to 0.947 difference does not isolate judge variance.
  Scoring the same stored reports with both judges would.
- All 5 provider failures in rep-2 were followed by a successful fallback; no
  case failed.

Artifacts: `evals/live/2026-11-18/critic-on-rep2/`.

## Retrieval cache A/B benchmark (no LLM calls)

Measured the cache at the layer where it operates — `RetrievalService.search` /
`.scrape` — rather than end-to-end, so the result is not confounded by LLM
latency. Workload: 12 tool searches + 2 scrapes each, run twice against one
cache dir (`evals/live/cache-ab/`).

| Metric | Cold | Warm |
|---|---:|---:|
| Provider calls (cache misses) | 36 | 0 |
| Cache hits | 0 | 36 |
| Mean call latency | 3184.6 ms | 0.1 ms |
| p50 call latency | 865.9 ms | 0.1 ms |
| Search mean | 7915.4 ms | 0.1 ms |
| Scrape mean | 819.2 ms | 0.1 ms |

**100% of repeat provider calls avoided; mean latency 3.2s → 0.1ms.** The cold
leg also organically captured 1 provider failure rescued by fallback — the
same mechanism that appears in the eval run stats.

Scope note: this measures *repeated* workloads. Real eval runs mix new and
repeat queries; observed end-to-end cache hit rates were 108/232 calls
(run-1), 42/160 (run-2), ~8/case (critic runs) — the per-run manifests carry
those numbers.


## What run-1 found (and why run-2 improved)

Run-1 was executed against code at commit `d1d1076` before the structured-output
robustness fix. The eval harness recorded the failures rather than hiding them —
this is the harness working as intended:

1. **`None` structured output crashed nodes.** The weaker model intermittently
   returns `None` from `with_structured_output` instead of a validated model.
   `planner` (`plan.candidate_tools`), `_extract_citations`
   (`extraction.citations`), and `synthesizer` (`report.query`) each
   dereferenced the result unconditionally. 14/16 cases died on this.
2. **Required `Citation.id` discarded valid citations.** The model omitted the
   `id` field; Pydantic validation rejected the entire `CitationExtraction`,
   so `citation_count=0` and evidence scores stayed below the critic threshold.

Fixes (same uncommitted change, in `agents/nodes.py` and `models.py`):

- `isinstance` guards after every `with_structured_output` call — a `None` or
  wrong-typed result falls back to the node's existing degraded path instead of
  crashing the case.
- `Citation.id: str = ""` — IDs are reassigned deterministically
  (`{tool}-C{n}`) downstream anyway, so a missing field no longer nukes the
  whole extraction.

Result: 14 failed cases → 0, citation coverage 6% → 88%, and the critic now
actually requeues weak tools (4 → 26 requeue events) instead of crashing
before it runs.

## Honest limitations

- **Every live run here predates the post-audit hardening commits** (`435f8ac`
  onward: quote verification for citations, stricter predicted-tool and
  validity rules, retry query diversity, judge payload changes). The numbers
  describe the system and the metric definitions as they were at run time. No
  run on the current code has been published yet.
- **Only 2 repetitions, not the planned 3** — the Gemini free-tier daily quota
  (500 requests/day for this model) was exhausted during rep 2's final case.
  The last case completed via fallback after planner 429s and is counted
  honestly (it scored poorly: recall 0).
- **Judge scores use the same model family** as the system under test — a known
  self-grading bias. `citation_faithfulness` and `recommendation_quality`
  should be read as directional, not absolute. `--judge-model` now supports a
  separate judge model; the four 2026-11-17 runs predate it (their
  `manifest.judge_model` is absent) and rep-2 used it. At run time the judge
  payload also included `expected_tools`, was cut at 4,000 characters with
  citations last, and contained no source text, so treat every judge score
  here as rough.
- **p95 of run-2 (923s) is inflated** by provider retry delays on the final
  quota-degraded case. p50 (126s) is the more representative latency number.
- **Manifest `git_commit` is `d1d1076` for the four 2026-11-17 runs** — the code was
  uncommitted at benchmark time (the repo predates these results). The
  benchmarked code has since been committed as `2d4b57f`; the run-1↔run-2
  delta is described in "What run-1 found". Future manifests will resolve to
  commits that actually contain the benchmarked code (rep-2's manifest
  resolves to `90d9905`, published as `fd1371f`, which does).
- **Lenient metrics are re-scored, not re-run** — `rescored_metrics.json` files
  are derived from the same stored expected/predicted labels, so they share
  each run's provenance exactly. The original `report.json` files are
  immutable.
- **Exact tool recall understates real coverage** — the planner picks free-form
  names ("GitLab CI/CD" vs label "GitLab CI", "ChromaDB" vs "Chroma"). Lenient
  matching re-scores the same cases at 0.56–0.72 recall; the exact↔lenient gap
  is reported rather than choosing one definition silently.
- run-1 and run-2 differ in *both* code and cache warmth — the improvement is
  primarily attributable to the fix (crash elimination), but the artifacts are
  reported as-is without a controlled ablation.
- **Two manifests carry pre-publication commit hashes** — local history was
  rebased before the first public push to drop local notes files. That changed
  commit hashes without changing any source, test or eval file. `90d9905`
  (rep-2) is published as `fd1371f`, and `33cd251` (cache benchmark) as
  `e07eff4`. The artifacts themselves are unchanged.
- **Constraint fit is inflated** — 6 of 16 cases have no constraints and score
  1.0 automatically; on the 10 constrained cases the mean is 0.70 (8 of 11
  must-include tools surfaced).
- **Durations are rate-limit bound** — runs were paced at 10-15 requests/minute,
  so ~12 LLM calls per case is 50-75 s of spacing. They do not measure system
  latency.

## How to reproduce

```bash
export GEMINI_MODEL=gemini-3.5-flash-lite LLM_REQUESTS_PER_MINUTE=15
uv run devtool-scout evals run --subset full --judge model --output-dir evals/live/<today>/run-N

# Critic A/B (used gemini-3.1-flash-lite):
export GEMINI_MODEL=gemini-3.1-flash-lite LLM_REQUESTS_PER_MINUTE=10
MAX_RESEARCH_ATTEMPTS=1 uv run devtool-scout evals run --subset full --judge model --output-dir evals/live/<today>/critic-off
MAX_RESEARCH_ATTEMPTS=2 uv run devtool-scout evals run --subset full --judge model --output-dir evals/live/<today>/critic-on

# Cache A/B (no API keys needed beyond retrieval; ~4 min):
rm -rf .cache/devtool_scout/cache-bench
uv run python -m devtool_scout.evals.cache_bench --output evals/live/cache-ab
```

Requires `GOOGLE_API_KEY` (or `GEMINI_API_KEY`) in `.env`. Free-tier daily quota
is **per model** — `gemini-3.5-flash-lite` allows ~2 full runs/day at ~190-260
LLM calls per run; when it exhausts, another model (e.g. `gemini-3.1-flash-lite`)
has a separate bucket, but results across models are **not** directly
comparable (the A/B used a different model than run-1/run-2 and shows
markedly better structured-output compliance).
