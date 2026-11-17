# DevTool Scout Evaluation Report

- Generated at: `2026-11-17T14:11:35.800046+00:00`
- Subset: `full`
- Model: `google_genai:gemini-3.5-flash-lite`
- Offline mode: `False`
- Git commit: `d1d107696737febb1c5496f872337a9419d7b6e2`
- Dataset SHA-256: `80a9e83efc39adcbbccf09ce82d3d64fee68811cdc510bb1eb68ad6af18b13c4`
- Judge mode: `model`
- Retrieval provider: `auto`

## Summary

| Metric | Score |
|---|---:|
| Cases | 16 |
| Run success rate | 0.125 |
| Tool precision | 0.100 |
| Tool recall | 0.109 |
| Field accuracy | 0.125 |
| Constraint fit | 0.500 |
| Citation coverage | 0.062 |
| Citation valid rate | 1.000 |
| Citation faithfulness (judge) | 0.500 |
| Recommendation quality (judge) | 1.438 |
| Mean duration (ms) | 107020.500 |
| p50 duration (ms) | 101066.000 |
| p95 duration (ms) | 226682.000 |
| Total LLM calls | 261 |
| Total retrieval calls | 232 |
| Cache hits | 108 |
| Provider fallbacks | 9 |
| Critic iterations | 4 |

## Cases

| Case | Status | ms | Expected | Predicted | Recommended | Recall | Precision | Field acc. | Citations | Errors |
|---|---|---:|---|---|---|---:|---:|---:|---:|---|
| smoke-backend-frameworks | fail | 100186 | FastAPI, Django, Flask |  |  | 0.000 | 0.000 | 0.000 | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| smoke-vector-db-rag | fail | 128515 | Qdrant, Weaviate, Pinecone, pgvector |  |  | 0.000 | 0.000 | 0.000 | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| smoke-auth-provider | fail | 9934 | Clerk, Auth0, Supabase Auth, Firebase Auth |  |  | 0.000 | 0.000 | n/a | 1.000 | 'NoneType' object has no attribute 'candidate_tools' |
| smoke-observability | fail | 130577 | Sentry, Grafana, Datadog, Better Stack |  |  | 0.000 | 0.000 | n/a | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| smoke-ci-tools | fail | 110290 | GitHub Actions, CircleCI, Buildkite, GitLab CI |  |  | 0.000 | 0.000 | n/a | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| python-orm | ok | 100761 | SQLAlchemy, Django ORM, Prisma, Tortoise ORM | SQLAlchemy, Django ORM, Tortoise ORM, Prisma Client Python, Pony ORM | SQLAlchemy | 0.750 | 0.600 | 1.000 | 1.000 | - |
| api-gateway | fail | 103981 | Kong, Tyk, NGINX, AWS API Gateway |  |  | 0.000 | 0.000 | n/a | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| testing-framework | fail | 105387 | pytest, Jest, Playwright, Vitest |  |  | 0.000 | 0.000 | 0.000 | 1.000 | 'NoneType' object has no attribute 'citations' |
| message-queue | fail | 89027 | RabbitMQ, Kafka, Redis Streams, Celery |  |  | 0.000 | 0.000 | n/a | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| deployment-platform | ok | 100171 | Vercel, Railway, Fly.io, Render | Vercel, Render, Railway, Fly.io | Render | 1.000 | 1.000 | n/a | 1.000 | - |
| frontend-framework | fail | 108477 | React, Vue, Svelte, Angular |  |  | 0.000 | 0.000 | 0.000 | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| python-package-manager | fail | 226682 | uv, Poetry, pip, PDM |  |  | 0.000 | 0.000 | 0.000 | 1.000 | 'NoneType' object has no attribute 'citations' |
| relational-database | fail | 96243 | PostgreSQL, MySQL, SQLite, CockroachDB |  |  | 0.000 | 0.000 | 0.000 | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| llm-framework | fail | 91784 | LangChain, LlamaIndex, Haystack, DSPy |  |  | 0.000 | 0.000 | n/a | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| logging-stack | fail | 109247 | Grafana Loki, ELK Stack, Datadog, Better Stack |  |  | 0.000 | 0.000 | n/a | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
| mobile-backend | fail | 101066 | Firebase, Supabase, Appwrite, Convex |  |  | 0.000 | 0.000 | 0.000 | 1.000 | 'NoneType' object has no attribute 'query' and no __dict__ for setting new attributes |
