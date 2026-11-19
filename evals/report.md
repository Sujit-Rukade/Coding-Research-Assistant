# DevTool Scout Evaluation Report

- Generated at: `2026-11-19T02:05:34.321439+00:00`
- Subset: `smoke`
- Model: `google_genai:gemini-3.8-flash`
- Offline mode: `True`
- Git commit: `363dad17272302fcb97640c6f670dc96a67b3a29`
- Dataset SHA-256: `805fc226ff2098825bd1b8132d7039b7b9ad00b746c886edda2fb76372a1ed27`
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
| Mean duration (ms) | 33.400 |
| p50 duration (ms) | 4.000 |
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
| smoke-vector-db-rag | ok | 4 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-auth-provider | ok | 4 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-observability | ok | 4 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
| smoke-ci-tools | ok | 4 | ToolAlpha, ToolBeta | ToolAlpha, ToolBeta | ToolAlpha | 1.000 | 1.000 | 1.000 | 1.000 | - |
