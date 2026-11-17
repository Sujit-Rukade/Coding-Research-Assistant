# DevTool Scout Evaluation Report

- Generated at: `2026-11-17T14:59:08.621094+00:00`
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
| Run success rate | 1.000 |
| Tool precision | 0.484 |
| Tool recall | 0.464 |
| Field accuracy | 0.700 |
| Constraint fit | 0.844 |
| Citation coverage | 0.875 |
| Citation valid rate | 1.000 |
| Citation faithfulness (judge) | 0.897 |
| Recommendation quality (judge) | 2.581 |
| Mean duration (ms) | 158467.250 |
| p50 duration (ms) | 125631.000 |
| p95 duration (ms) | 922858.000 |
| Total LLM calls | 192 |
| Total retrieval calls | 160 |
| Cache hits | 42 |
| Provider fallbacks | 5 |
| Critic iterations | 26 |

## Cases

| Case | Status | ms | Expected | Predicted | Recommended | Recall | Precision | Field acc. | Citations | Errors |
|---|---|---:|---|---|---|---:|---:|---:|---:|---|
| smoke-backend-frameworks | ok | 76682 | FastAPI, Django, Flask | FastAPI, Django REST Framework, Flask, Litestar | FastAPI | 0.667 | 0.500 | 0.600 | 1.000 | - |
| smoke-vector-db-rag | ok | 116293 | Qdrant, Weaviate, Pinecone, pgvector | Chroma, FAISS, Pinecone, Qdrant, Milvus | Qdrant | 0.500 | 0.400 | 1.000 | 1.000 | - |
| smoke-auth-provider | ok | 14913 | Clerk, Auth0, Supabase Auth, Firebase Auth | None | None | 0.000 | 0.000 | n/a | 1.000 | - |
| smoke-observability | ok | 71830 | Sentry, Grafana, Datadog, Better Stack | Datadog, New Relic, Sentry, Grafana Cloud | Datadog | 0.500 | 0.500 | n/a | 1.000 | - |
| smoke-ci-tools | ok | 922858 | GitHub Actions, CircleCI, Buildkite, GitLab CI | GitHub Actions, GitLab CI/CD, CircleCI, Travis CI | GitHub Actions | 0.500 | 0.500 | n/a | 1.000 | - |
| python-orm | ok | 125631 | SQLAlchemy, Django ORM, Prisma, Tortoise ORM | SQLAlchemy, Django ORM, Tortoise ORM, Prisma Client Python | SQLAlchemy | 0.750 | 0.750 | 1.000 | 1.000 | - |
| api-gateway | ok | 132884 | Kong, Tyk, NGINX, AWS API Gateway | Kong Gateway, Traefik, Tyk, Envoy | Traefik | 0.250 | 0.250 | n/a | 1.000 | - |
| testing-framework | ok | 67547 | pytest, Jest, Playwright, Vitest | Jest, Pytest, Turborepo, Nx | Pytest | 0.500 | 0.500 | 1.000 | 1.000 | - |
| message-queue | ok | 137005 | RabbitMQ, Kafka, Redis Streams, Celery | Celery, RQ (Redis Queue), Dramatiq, Huey | Dramatiq | 0.250 | 0.250 | n/a | 1.000 | - |
| deployment-platform | ok | 166572 | Vercel, Railway, Fly.io, Render | Vercel, Render, Fly.io, Railway | Render | 1.000 | 1.000 | n/a | 1.000 | - |
| frontend-framework | ok | 133054 | React, Vue, Svelte, Angular | React, Next.js, Vue.js, Refine, Mantine | Vue.js | 0.250 | 0.200 | 1.000 | 1.000 | - |
| python-package-manager | ok | 115827 | uv, Poetry, pip, PDM | uv, poetry, pdm, hatch | pdm | 0.750 | 0.750 | 0.000 | 1.000 | - |
| relational-database | ok | 147060 | PostgreSQL, MySQL, SQLite, CockroachDB | PostgreSQL, Neon, Supabase, PlanetScale, Amazon Aurora | Supabase | 0.250 | 0.200 | 1.000 | 1.000 | - |
| llm-framework | ok | 153396 | LangChain, LlamaIndex, Haystack, DSPy | LangChain, LlamaIndex, Haystack, Pinecone | Pinecone | 0.750 | 0.750 | n/a | 1.000 | - |
| logging-stack | ok | 145872 | Grafana Loki, ELK Stack, Datadog, Better Stack | Grafana Loki, Elasticsearch (ELK), Fluentbit, Vector, Promtail | Elasticsearch (ELK) | 0.250 | 0.200 | n/a | 1.000 | - |
| mobile-backend | ok | 8052 | Firebase, Supabase, Appwrite, Convex | Firebase | Firebase | 0.250 | 1.000 | 0.000 | 1.000 | - |
