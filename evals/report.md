# DevTool Scout Evaluation Report

- Generated at: `2026-11-19T01:45:17.140468+00:00`
- Subset: `smoke`
- Model: `google_genai:gemini-3.8-flash`
- Offline mode: `True`
- Git commit: `f7e6623da1e9aa4a8578a94bffbf41004876b9e7`
- Dataset SHA-256: `80a9e83efc39adcbbccf09ce82d3d64fee68811cdc510bb1eb68ad6af18b13c4`
- Judge mode: `offline`
- Retrieval provider: `auto`

## Summary

| Metric | Score |
|---|---:|
| Cases | 5 |
| Run success rate | 1.000 |
| Valid recommendation rate | 1.000 |
| Tool precision | 1.000 |
| Tool recall | 1.000 |
| Tool precision (lenient) | 1.000 |
| Tool recall (lenient) | 1.000 |
| Field accuracy | 1.000 |
| Constraint fit | 1.000 |
| Citation coverage | 1.000 |
| Citation valid rate | 1.000 |
| Citation faithfulness (judge) | 1.000 |
| Recommendation quality (judge) | 4.000 |
| Mean duration (ms) | 37.000 |
| p50 duration (ms) | 5.000 |
| p95 duration (ms) | 165.000 |
| Total LLM calls | 30 |
| Total retrieval calls | 20 |
| Cache hits | 0 |
| Provider fallbacks | 0 |
| Critic iterations | 5 |

## Cases

| Case | Status | ms | Expected | Predicted | Recommended | Recall | Precision | Field acc. | Citations | Errors |
|---|---|---:|---|---|---|---:|---:|---:|---:|---|
| smoke-backend-frameworks | ok | 165 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-vector-db-rag | ok | 5 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-auth-provider | ok | 5 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-observability | ok | 5 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-ci-tools | ok | 5 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
