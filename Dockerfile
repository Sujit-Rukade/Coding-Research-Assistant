FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /uvx /usr/local/bin/

RUN useradd --create-home --shell /bin/bash app

COPY pyproject.toml uv.lock README.md ./
COPY src ./src

RUN uv sync --locked --no-dev --no-editable \
    && mkdir -p .cache \
    && chown -R app:app /app

USER app

ENV CACHE_DIR=/app/.cache/devtool_scout \
    CHECKPOINT_DB=/app/.cache/devtool_scout/checkpoints.sqlite

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD /app/.venv/bin/python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/healthz', timeout=3)"

CMD ["/app/.venv/bin/devtool-scout", "serve", "--host", "0.0.0.0", "--port", "7860"]
