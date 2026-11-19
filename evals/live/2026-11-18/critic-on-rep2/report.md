# DevTool Scout Evaluation Report

- Generated at: `2026-11-19T00:03:25.618092+00:00`
- Subset: `full`
- Model: `google_genai:gemini-3.1-flash-lite`
- Offline mode: `False`
- Git commit: `90d990546855756554e5ab7b6f9f9bda901435e6`
- Dataset SHA-256: `80a9e83efc39adcbbccf09ce82d3d64fee68811cdc510bb1eb68ad6af18b13c4`
- Judge mode: `model`
- Retrieval provider: `auto`

## Summary

| Metric | Score |
|---|---:|
| Cases | 16 |
| Run success rate | 1.000 |
| Valid recommendation rate | 1.000 |
| Tool precision | 0.438 |
| Tool recall | 0.526 |
| Tool precision (lenient) | 0.607 |
| Tool recall (lenient) | 0.719 |
| Field accuracy | 0.700 |
| Constraint fit | 0.812 |
| Citation coverage | 1.000 |
| Citation valid rate | 1.000 |
| Citation faithfulness (judge) | 0.947 |
| Recommendation quality (judge) | 4.125 |
| Mean duration (ms) | 73846.625 |
| p50 duration (ms) | 71695.000 |
| p95 duration (ms) | 94037.000 |
| Total LLM calls | 198 |
| Total retrieval calls | 166 |
| Cache hits | 22 |
| Provider fallbacks | 5 |
| Critic iterations | 22 |

## Cases

| Case | Status | ms | Expected | Predicted | Recommended | Recall | Precision | Field acc. | Citations | Errors |
|---|---|---:|---|---|---|---:|---:|---:|---:|---|
| smoke-backend-frameworks | ok | 62773 | FastAPI, Django, Flask | FastAPI, Django REST Framework, Flask, Litestar | FastAPI | 0.667 | 0.500 | 0.600 | 1.000 | - |
| smoke-vector-db-rag | ok | 70652 | Qdrant, Weaviate, Pinecone, pgvector | Pinecone, Milvus, Weaviate, ChromaDB, Qdrant | ChromaDB | 0.750 | 0.600 | 1.000 | 1.000 | - |
| smoke-auth-provider | ok | 75210 | Clerk, Auth0, Supabase Auth, Firebase Auth | Auth0, Clerk, Supabase Auth, Firebase Authentication, NextAuth.js | NextAuth.js | 0.750 | 0.600 | n/a | 1.000 | - |
| smoke-observability | ok | 70013 | Sentry, Grafana, Datadog, Better Stack | Datadog, Honeycomb, Sentry, Grafana Cloud, New Relic | Grafana Cloud | 0.500 | 0.400 | n/a | 1.000 | - |
| smoke-ci-tools | ok | 58522 | GitHub Actions, CircleCI, Buildkite, GitLab CI | GitHub Actions, GitLab CI/CD, CircleCI, Drone CI | GitHub Actions | 0.500 | 0.500 | n/a | 1.000 | - |
| python-orm | ok | 72708 | SQLAlchemy, Django ORM, Prisma, Tortoise ORM | SQLAlchemy, Django ORM, Tortoise ORM, SQLModel, Pony ORM, SQLAlchemy / SQLModel | SQLAlchemy / SQLModel | 0.750 | 0.500 | 1.000 | 1.000 | - |
| api-gateway | ok | 71400 | Kong, Tyk, NGINX, AWS API Gateway | Kong Gateway (OSS/Enterprise), Traefik Proxy, AWS API Gateway, NGINX Ingress Controller, KrakenD | Traefik Proxy | 0.250 | 0.200 | n/a | 1.000 | - |
| testing-framework | ok | 80926 | pytest, Jest, Playwright, Vitest | Nx, Turborepo, Bazel, Lerna, Pytest | Bazel | 0.250 | 0.200 | 1.000 | 1.000 | - |
| message-queue | ok | 84529 | RabbitMQ, Kafka, Redis Streams, Celery | Celery, RQ (Redis Queue), Huey, Temporal, RabbitMQ | RQ (Redis Queue) | 0.500 | 0.400 | n/a | 1.000 | - |
| deployment-platform | ok | 82286 | Vercel, Railway, Fly.io, Render | Vercel, Render, Railway, Fly.io, AWS App Runner | Railway | 1.000 | 0.800 | n/a | 1.000 | - |
| frontend-framework | ok | 71695 | React, Vue, Svelte, Angular | React (with TanStack Query/Table), Vue.js (with PrimeVue/Vuetify), Next.js (App Router), Refine.dev, SvelteKit | Refine.dev | 0.000 | 0.000 | 0.000 | 1.000 | - |
| python-package-manager | ok | 86108 | uv, Poetry, pip, PDM | uv, Poetry, Pdm, Hatch | uv | 0.750 | 0.750 | 1.000 | 1.000 | - |
| relational-database | ok | 57686 | PostgreSQL, MySQL, SQLite, CockroachDB | PostgreSQL (managed via AWS RDS or Google Cloud SQL), Supabase, PlanetScale, Neon | PostgreSQL (managed via AWS RDS or Google Cloud SQL) | 0.000 | 0.000 | 0.000 | 1.000 | - |
| llm-framework | ok | 94037 | LangChain, LlamaIndex, Haystack, DSPy | LangChain, LlamaIndex, Haystack, Pinecone, Weaviate | LlamaIndex | 0.750 | 0.600 | n/a | 1.000 | - |
| logging-stack | ok | 85725 | Grafana Loki, ELK Stack, Datadog, Better Stack | ELK Stack (Elasticsearch, Logstash, Kibana), Grafana Loki, Datadog Log Management, Splunk Observability Cloud, Fluentd/Fluent Bit | Grafana Loki | 0.250 | 0.200 | n/a | 1.000 | - |
| mobile-backend | ok | 57276 | Firebase, Supabase, Appwrite, Convex | Firebase, Supabase, Appwrite, PocketBase | Supabase | 0.750 | 0.750 | 1.000 | 1.000 | - |
