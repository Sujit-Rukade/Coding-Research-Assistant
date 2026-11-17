# DevTool Scout Evaluation Report

- Generated at: `2026-11-17T23:00:38.317563+00:00`
- Subset: `full`
- Model: `google_genai:gemini-3.1-flash-lite`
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
| Tool precision | 0.430 |
| Tool recall | 0.526 |
| Field accuracy | 0.575 |
| Constraint fit | 0.812 |
| Citation coverage | 1.000 |
| Citation valid rate | 1.000 |
| Citation faithfulness (judge) | 0.821 |
| Recommendation quality (judge) | 4.094 |
| Mean duration (ms) | 80040.125 |
| p50 duration (ms) | 74524.000 |
| p95 duration (ms) | 108814.000 |
| Total LLM calls | 206 |
| Total retrieval calls | 174 |
| Cache hits | 174 |
| Provider fallbacks | 0 |
| Critic iterations | 22 |

## Cases

| Case | Status | ms | Expected | Predicted | Recommended | Recall | Precision | Field acc. | Citations | Errors |
|---|---|---:|---|---|---|---:|---:|---:|---:|---|
| smoke-backend-frameworks | ok | 57622 | FastAPI, Django, Flask | FastAPI, Django REST Framework, Flask, Litestar | FastAPI | 0.667 | 0.500 | 0.600 | 1.000 | - |
| smoke-vector-db-rag | ok | 73977 | Qdrant, Weaviate, Pinecone, pgvector | Pinecone, Milvus, Weaviate, ChromaDB, Qdrant | ChromaDB | 0.750 | 0.600 | 1.000 | 1.000 | - |
| smoke-auth-provider | ok | 75144 | Clerk, Auth0, Supabase Auth, Firebase Auth | Auth0, Clerk, Supabase Auth, Firebase Authentication, NextAuth.js | Clerk | 0.750 | 0.600 | n/a | 1.000 | - |
| smoke-observability | ok | 74053 | Sentry, Grafana, Datadog, Better Stack | Datadog, Honeycomb, Sentry, Grafana Cloud, New Relic | Datadog | 0.500 | 0.400 | n/a | 1.000 | - |
| smoke-ci-tools | ok | 63922 | GitHub Actions, CircleCI, Buildkite, GitLab CI | GitHub Actions, GitLab CI/CD, CircleCI, Drone CI | GitHub Actions | 0.500 | 0.500 | n/a | 1.000 | - |
| python-orm | ok | 73750 | SQLAlchemy, Django ORM, Prisma, Tortoise ORM | SQLAlchemy, Django ORM, Tortoise ORM, SQLModel, Pony ORM | SQLModel | 0.750 | 0.600 | 1.000 | 1.000 | - |
| api-gateway | ok | 74833 | Kong, Tyk, NGINX, AWS API Gateway | Kong Gateway (OSS/Enterprise), Traefik Proxy, AWS API Gateway, NGINX Ingress Controller, KrakenD, Traefik Proxy or KrakenD | Traefik Proxy or KrakenD | 0.250 | 0.167 | n/a | 1.000 | - |
| testing-framework | ok | 88946 | pytest, Jest, Playwright, Vitest | Nx, Turborepo, Bazel, Lerna, Pytest | Bazel | 0.250 | 0.200 | 1.000 | 1.000 | - |
| message-queue | ok | 108814 | RabbitMQ, Kafka, Redis Streams, Celery | Celery, RQ (Redis Queue), Huey, Temporal, RabbitMQ | Celery | 0.500 | 0.400 | n/a | 1.000 | - |
| deployment-platform | ok | 97619 | Vercel, Railway, Fly.io, Render | Vercel, Render, Railway, Fly.io, AWS App Runner | Render | 1.000 | 0.800 | n/a | 1.000 | - |
| frontend-framework | ok | 74524 | React, Vue, Svelte, Angular | React (with TanStack Query/Table), Vue.js (with PrimeVue/Vuetify), Next.js (App Router), Refine.dev, SvelteKit | Refine.dev | 0.000 | 0.000 | 0.000 | 1.000 | - |
| python-package-manager | ok | 96487 | uv, Poetry, pip, PDM | uv, Poetry, Pdm, Hatch, None | None | 0.750 | 0.600 | 0.000 | 1.000 | - |
| relational-database | ok | 62379 | PostgreSQL, MySQL, SQLite, CockroachDB | PostgreSQL (managed via AWS RDS or Google Cloud SQL), Supabase, PlanetScale, Neon | PostgreSQL (managed via AWS RDS or Google Cloud SQL) | 0.000 | 0.000 | 0.000 | 1.000 | - |
| llm-framework | ok | 97802 | LangChain, LlamaIndex, Haystack, DSPy | LangChain, LlamaIndex, Haystack, Pinecone, Weaviate | LlamaIndex | 0.750 | 0.600 | n/a | 1.000 | - |
| logging-stack | ok | 98052 | Grafana Loki, ELK Stack, Datadog, Better Stack | ELK Stack (Elasticsearch, Logstash, Kibana), Grafana Loki, Datadog Log Management, Splunk Observability Cloud, Fluentd/Fluent Bit, ELK Stack (Elasticsearch, Logstash, Kibana) combined with Fluent Bit | ELK Stack (Elasticsearch, Logstash, Kibana) combined with Fluent Bit | 0.250 | 0.167 | n/a | 1.000 | - |
| mobile-backend | ok | 62718 | Firebase, Supabase, Appwrite, Convex | Firebase, Supabase, Appwrite, PocketBase | Supabase | 0.750 | 0.750 | 1.000 | 1.000 | - |
