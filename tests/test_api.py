from collections.abc import AsyncIterator
from typing import Any

from fastapi.testclient import TestClient

from devtool_scout.api.app import create_app
from devtool_scout.api.jobs import ResearchJobManager
from devtool_scout.config import Settings


def _offline_settings(tmp_path: Any) -> Settings:
    return Settings(
        devtool_scout_offline=True,
        checkpoint_db=str(tmp_path / "checkpoints.sqlite"),
        cache_dir=str(tmp_path / "cache"),
    )


def _read_stream(client: TestClient, url: str) -> str:
    with client.stream("GET", url) as response:
        assert response.status_code == 200
        return "".join(response.iter_text())


def test_health_endpoint(tmp_path: Any) -> None:
    app = create_app(settings=_offline_settings(tmp_path))
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["offline"] is True


def test_research_request_validation(tmp_path: Any) -> None:
    app = create_app(settings=_offline_settings(tmp_path))
    with TestClient(app) as client:
        response = client.post("/research", json={"query": ""})
    assert response.status_code == 422


def test_research_job_and_sse_stream_complete_offline(tmp_path: Any) -> None:
    app = create_app(settings=_offline_settings(tmp_path))
    with TestClient(app) as client:
        created = client.post("/research", json={"query": "api offline verification"})
        assert created.status_code == 202
        accepted = created.json()

        stream_body = _read_stream(client, accepted["stream_url"])

        assert "event: job_started" in stream_body
        assert "event: node_started" in stream_body
        assert "event: node_completed" in stream_body
        assert "event: job_completed" in stream_body
        assert "recommended_tool" in stream_body

        status_response = client.get(f"/research/{accepted['job_id']}")
        assert status_response.status_code == 200
        status_body = status_response.json()
        assert status_body["status"] == "completed"
        assert status_body["report"]["recommended_tool"] == "ToolAlpha"
        assert status_body["report"]["citations"]


def test_unknown_research_job_returns_404(tmp_path: Any) -> None:
    app = create_app(settings=_offline_settings(tmp_path))
    with TestClient(app) as client:
        status_response = client.get("/research/missing")
        stream_response = client.get("/research/missing/stream")
    assert status_response.status_code == 404
    assert stream_response.status_code == 404


class _FailingGraph:
    async def astream_events(
        self,
        *_args: Any,
        **_kwargs: Any,
    ) -> AsyncIterator[dict[str, Any]]:
        if False:
            yield {}
        raise RuntimeError("simulated graph failure")


def test_failed_job_emits_terminal_error_event(tmp_path: Any) -> None:
    settings = _offline_settings(tmp_path)
    manager = ResearchJobManager(
        settings=settings,
        graph_builder=lambda **_kwargs: _FailingGraph(),
    )
    app = create_app(job_manager=manager)
    with TestClient(app) as client:
        created = client.post("/research", json={"query": "force failure"})
        assert created.status_code == 202
        accepted = created.json()

        stream_body = _read_stream(client, accepted["stream_url"])
        assert "event: job_failed" in stream_body
        assert "simulated graph failure" in stream_body

        status_body = client.get(f"/research/{accepted['job_id']}").json()
        assert status_body["status"] == "failed"
        assert status_body["error"] == "simulated graph failure"
        assert status_body["report"] is None
