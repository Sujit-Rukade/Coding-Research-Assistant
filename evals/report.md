# DevTool Scout Evaluation Report

- Generated at: `2026-11-19T01:50:48.866182+00:00`
- Subset: `smoke`
- Model: `google_genai:gemini-3.8-flash`
- Offline mode: `True`
- Git commit: `edf098c2a375b7ad0f2356c568bda2a4b0782380`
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
| Mean duration (ms) | 34.200 |
| p50 duration (ms) | 5.000 |
| p95 duration (ms) | 151.000 |
| Total LLM calls | 30 |
| Total retrieval calls | 20 |
| Cache hits | 0 |
| Provider fallbacks | 0 |
| Critic iterations | 5 |

## Cases

| Case | Status | ms | Expected | Predicted | Recommended | Recall | Precision | Field acc. | Citations | Errors |
|---|---|---:|---|---|---|---:|---:|---:|---:|---|
| smoke-backend-frameworks | ok | 151 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-vector-db-rag | ok | 5 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-auth-provider | ok | 5 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-observability | ok | 5 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-ci-tools | ok | 5 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
