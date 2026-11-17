# ADR-003: Model citations as claim/source/quote objects

- Status: Accepted
- Date: 2026-11-15

## Context

A recommendation report should not ask users to trust the model's prose alone. The system needed a grounding contract that connects report claims back to retrieved evidence.

## Decision

Use a typed `Citation` schema:

```python
class Citation(BaseModel):
    id: str
    claim: str
    source_url: str
    quote: str
```

Workers extract citations from scraped markdown, normalize IDs to a tool-scoped form, and fill missing source URLs. `ReportSection` stores `citation_ids`, and `ResearchReport` carries the full citation list.

## Alternatives considered

### Inline links only

Rejected because a URL alone does not show which claim is supported or what evidence was used.

### Raw scraped excerpts in the report

Rejected because long excerpts are hard to consume and do not map cleanly to claims.

### Post-hoc citation search

Rejected because asking a model to find sources after writing a report increases the risk of plausible but unsupported links.

## Consequences

Positive:

- reports have an inspectable evidence trail;
- citation coverage and structural validity can be measured;
- citation faithfulness can be judged separately from narrative quality;
- unsupported sections can be detected as missing/invalid references;
- the design supports future quote-to-claim entailment checks.

Negative:

- a citation object can still be semantically weak or misaligned;
- extraction quality depends on scraped content and model behavior;
- free-web retrieval may find non-authoritative sources;
- citation coverage is structural, not proof of correctness.

## Validation

- Graph tests verify citations are extracted and normalized.
- Eval metrics check citation coverage and valid rate.
- The judge abstraction includes citation-faithfulness scoring.
- Offline smoke results validate the citation plumbing deterministically.

## Future work

- Add quote-to-claim entailment checks.
- Deduplicate equivalent claims across workers.
- Score source authority and freshness.
- Publish live citation-faithfulness results on the full dataset.
