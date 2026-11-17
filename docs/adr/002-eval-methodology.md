# ADR-002: Combine deterministic metrics with a judge abstraction

- Status: Accepted
- Date: 2026-11-15

## Context

An LLM agent cannot be evaluated only by "the output looked reasonable." The project needed a way to detect regressions in tool selection, structured fields, constraints, and citation wiring while also leaving room for higher-level quality scoring.

CI also cannot depend on paid APIs, rate limits, or nondeterministic judges.

## Decision

Implement a two-layer evaluation method:

1. deterministic metrics computed from graph state and `ResearchReport`,
2. judge scores behind an `EvalJudge` abstraction with `offline`, `model`, `none`, and `auto` modes.

A committed offline smoke baseline powers the CI regression gate. Live full-dataset runs can use a model judge on demand.

## Alternatives considered

### LLM-as-judge only

Rejected for CI because it is nondeterministic, spends model quota, and can fail independently of the system being tested.

### Unit tests only

Rejected because unit tests prove plumbing, not end-to-end selection/evidence/report quality.

### One monolithic quality score

Rejected because it hides which capability regressed. Separate metrics make failures diagnosable.

## Consequences

Positive:

- CI can run a deterministic smoke gate with no API keys;
- deterministic metrics provide immediate regression signals;
- model judging can evolve independently through the `EvalJudge` interface;
- `field_accuracy=None` avoids treating unlabeled cases as perfect;
- reports are reviewable in JSON and Markdown.

Negative:

- the current offline judge is intentionally simple and should not be treated as a strong factuality evaluator;
- full live-provider results are not yet published;
- there are no latency/token/cost metrics yet;
- citation faithfulness needs validation on a larger labeled set.

## Validation

- Dataset tests verify smoke/full selection and schema behavior.
- Metric tests verify precision, recall, field accuracy, constraints, and citation metrics.
- Harness tests verify report writing and baseline regression detection.
- CI runs `devtool-scout evals run --subset smoke --offline --judge offline --gate`.

## Future work

- Publish live full-dataset reports by model/provider/date.
- Add confidence intervals or repeated-run variance.
- Add latency/token/cost metrics.
- Add adversarial insufficient-evidence cases.
