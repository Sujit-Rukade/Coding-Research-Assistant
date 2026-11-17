QUERY ?= "vector databases for RAG"

.PHONY: install lint format typecheck test check run serve docker

install:
	uv sync

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run mypy

test:
	uv run pytest

check: lint typecheck test

run:
	uv run devtool-scout research "$(QUERY)"

serve:
	uv run devtool-scout serve --host 0.0.0.0 --port 7860

docker:
	docker compose up --build
