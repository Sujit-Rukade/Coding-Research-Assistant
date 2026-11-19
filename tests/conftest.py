import os

# Hermetic tests: never let a developer .env (or shell) leak real secrets or
# provider choices into unit tests. Settings() reads env at construction time,
# so clear the risky variables before any test imports build Settings objects.
for _key in (
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "FIRECRAWL_API_KEY",
    "GITHUB_TOKEN",
):
    os.environ.pop(_key, None)
os.environ.setdefault("RETRIEVAL_PROVIDER", "free")
os.environ.setdefault("LLM_REQUESTS_PER_MINUTE", "0")
