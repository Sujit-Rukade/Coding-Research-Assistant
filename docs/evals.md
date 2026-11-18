# DevTool Scout Evaluation Methodology

The evaluation harness answers the question: **how do we know the agent works?**

It is intentionally split into two layers:

1. **Deterministic metrics** that can run in CI without external calls.
2. **Judge metrics** that score higher-level quality, either deterministically offline or through a structured LLM judge.

## Dataset

Golden cases live in:

```text
evals/dataset/golden.json
```

Current dataset size:

- 16 total cases
- 5 deterministic `smoke` cases
- 11 `full` cases intended for live-provider evaluation

Each `GoldenCase` contains:

| Field | Meaning |
|---|---|
| `id` | Stable case identifier |
| `query` | User-facing research query |
| `subset` | `smoke` or `full` |
| `expected_tools` | Tools expected from a real run |
| `offline_expected_tools` | Expected tools for deterministic offline fixtures |
| `must_include` | Tools that must appear in predictions |
| `must_exclude` | Tools that must not appear in predictions |
| `expected_fields` | Labeled `CompanyInfo` fields for selected tools |
| `offline_expected_fields` | Offline fixture field expectations |

The offline fields allow the smoke subset to test scoring logic without pretending fixture outputs represent live recommendation quality.

## Execution path

The harness uses the same compiled agent graph as the CLI:

```text
golden case
   │
   ▼
EvalHarness.run_case()
   │ graph.invoke(initial_state)
   │ extract ToolResearchResult + ResearchReport
   ▼
deterministic metrics
   + judge scores
   ▼
EvalCaseResult
```

It does not run a separate fake pipeline. In offline mode it injects:

- `OfflineChatModel`
- `OfflineRetrievalService`
- `OfflineGitHubService`

Those fixtures make CI deterministic while still exercising planner → worker fan-out → critic → synthesizer.

## Deterministic metrics

### Tool precision

```text
correct predicted tools / all predicted tools
```

Names are normalized by lowercasing and removing non-alphanumeric characters.

Interpretation: how often the planner/result set avoids irrelevant tools.

### Tool recall

```text
correct predicted tools / all expected tools
```

Interpretation: how many expected tools the system finds.

### Lenient tool precision/recall

Same formulas, but tool equivalence uses `tool_names_match`: exact-normalized
equality, OR token-subset either direction, OR a ≥4-char-prefix extension.
This credits tool-family identification when surface forms differ
("GitLab CI" ≡ "GitLab CI/CD", "Chroma" ≡ "ChromaDB", "Traefik" ≡ "Traefik
Proxy"). Both exact and lenient numbers are reported in reports and
`summarize()` — the gap quantifies how much of a strict "miss" is naming
surface-form vs a genuinely wrong or missing tool.

### Valid recommendation rate

```text
completed runs whose recommended_tool is a real tool name / completed runs
```

`None`, empty, and "No recommendation" count as invalid. This is stricter
than run completion: a run can finish without exception yet emit a degraded
fallback, and only the valid-recommendation rate exposes that.

### Field accuracy

```text
correct labeled fields / total labeled fields
```

Compared fields come from `CompanyInfo`, such as:

- `pricing_model`
- `is_open_source`
- `api_available`
- `language_support`
- `integration_capabilities`

If a case has no field labels, `field_accuracy=None` and it is excluded from the aggregate instead of being treated as a perfect score.

### Constraint fit

```text
passed include/exclude checks / total include/exclude checks
```

A check passes when:

- a `must_include` tool is predicted, or
- a `must_exclude` tool is not predicted.

If no constraints are labeled, the score is `1.0` by definition.

### Citation coverage

```text
referenced citation IDs that exist in report.citations / all referenced IDs
```

Interpretation: whether report sections point to real citation objects.

### Citation valid rate

```text
citations with non-empty claim, source_url, and quote / all citations
```

This is a structural validity check. It does not prove the quote semantically supports the claim; that is the judge metric's job.

## Judge metrics

### Citation faithfulness

Range: `0.0–1.0`

Intent: estimate whether report claims are supported by citation quotes and whether every section has usable backing evidence.

### Recommendation quality

Range: `1.0–5.0`

Intent: score whether the recommendation is clear, justified, comparative, and consistent with available evidence.

## Judge modes

`devtool-scout evals run --judge <mode>` supports:

| Mode | Behavior | Intended use |
|---|---|---|
| `offline` | Deterministic rubric/fixed scoring | CI and offline development |
| `model` | Structured LLM judge | Full live-provider evals |
| `none` | Skip judge metrics | Metric-only debugging |
| `auto` | Offline judge when offline, model judge otherwise | Default |

The offline judge validates that the scoring/reporting path works. It should not be interpreted as a strong factual judge.

### Judge model

By default a `model` judge shares the system model (`gemini_model` in settings).
`--judge-model <name>` creates a separate LLM for the judge — useful for
cross-model judging, which reduces self-grading bias (a weaker/different model
judging the system output is less likely to share its failure modes). Judge
calls are excluded from the run's `llm_calls` counter either way. The resolved
judge model is recorded in `manifest.judge_model` — `null` for non-model
judges.

## Commands

```bash
# CI-safe deterministic smoke run
uv run devtool-scout evals run --subset smoke --offline --judge offline --gate

# Full dataset with live providers and a model judge
uv run devtool-scout evals run --subset full --judge model

# Full dataset judged by a different model than the system under test
uv run devtool-scout evals run --subset full --judge model --judge-model gemini-3.5-flash-lite

# Write reports without gating
uv run devtool-scout evals run --subset smoke --offline --judge offline

# Update the committed baseline after an intentional improvement
uv run devtool-scout evals run --subset smoke --offline --judge offline --update-baseline
```

Options include:

- `--dataset`
- `--output-dir`
- `--baseline`
- `--threshold`
- `--offline`
- `--judge`
- `--gate`
- `--update-baseline`

## Report artifacts

The harness writes:

```text
evals/report.json
evals/report.md
evals/baseline.json   # only when updating or committed intentionally
```

`report.json` is the machine-readable artifact. `report.md` is human-reviewable and includes per-case expected/predicted tools, metrics, judge scores, and errors.

## Baseline gate

`--gate` compares the current summary to `evals/baseline.json`.

Default threshold: `0.05`

A gate failure means a gated metric dropped by more than the threshold, for example:

```text
tool_recall: baseline=1.000 current=0.800 drop=0.200 threshold=0.050
```

Metrics included in the gate:

- tool precision
- tool recall
- field accuracy
- constraint fit
- citation coverage
- citation valid rate
- citation faithfulness
- recommendation quality

Metrics that are `None` in either report are skipped for that comparison.

## Current baseline

The committed baseline is an **offline smoke** baseline:

| Metric | Score |
|---|---:|
| Cases | 5 |
| Tool precision | 1.000 |
| Tool recall | 1.000 |
| Field accuracy | 1.000 |
| Constraint fit | 1.000 |
| Citation coverage | 1.000 |
| Citation valid rate | 1.000 |
| Citation faithfulness | 1.000 |
| Recommendation quality | 4.000 |

## Interpretation limits

The current scores mean:

- the dataset loads correctly,
- the graph runs end-to-end offline,
- predicted tool extraction works,
- metrics and judge outputs serialize correctly,
- CI can detect regressions against a committed baseline.

They do **not** mean live recommendations are perfect. Live full-dataset results are published separately in [`benchmarks.md`](benchmarks.md) with per-run manifests (model, provider, dataset hash, git commit, command) under `evals/live/`.

## Planned evaluation improvements

- Add latency, token, and estimated cost per case.
- Add score distributions rather than only averages.
- Separate structural citation validity from semantic claim support.
- Add adversarial cases with insufficient evidence.
- Track score history by model/provider version.
