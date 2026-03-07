from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_analytics_summary_requires_read_scope() -> None:
    app = create_app(
        settings=Settings(
            analytics_enabled=True,
            analytics_base_url="http://analytics.test",
            api_key_records="kid-writer:writer-key=write",
        )
    )
    headers = {"x-api-key": "writer-key", "x-api-key-id": "kid-writer"}

    with TestClient(app) as client:
        response = client.get("/v1/analytics/summary", headers=headers)
        assert response.status_code == 403


def test_analytics_summary_returns_aggregated_metrics() -> None:
    app = create_app(
        settings=Settings(
            analytics_enabled=True,
            analytics_base_url="http://analytics.test",
            api_key_records="kid-reader:reader-key=read",
        )
    )
    headers = {"x-api-key": "reader-key", "x-api-key-id": "kid-reader"}
    now = datetime.now(UTC)
    yesterday = now - timedelta(days=1)
    eight_days_ago = now - timedelta(days=8)

    with TestClient(app) as client:
        async def fake_export_owner_metrics(*, owner: str, limit: int = 500) -> list[dict[str, object]]:
            assert owner == "kid-reader"
            assert limit == 5000
            return [
                {
                    "conversation_id": "conv-1",
                    "latency_ms": 120,
                    "status": "ok",
                    "source": "rest",
                    "occurred_at": now.isoformat(),
                    "metadata": {"model_id": "personaplex-7b-v1"},
                },
                {
                    "conversation_id": "conv-1",
                    "latency_ms": 80,
                    "status": "ok",
                    "source": "stream",
                    "occurred_at": yesterday.isoformat(),
                    "metadata": {"model_id": "personaplex-7b-v1"},
                },
                {
                    "conversation_id": "conv-2",
                    "latency_ms": 300,
                    "status": "error",
                    "source": "rest",
                    "occurred_at": eight_days_ago.isoformat(),
                    "metadata": {"model_id": "personaplex-7b-fallback"},
                },
            ]

        client.app.state.analytics_reporter.export_owner_metrics = fake_export_owner_metrics

        response = client.get("/v1/analytics/summary", headers=headers)
        assert response.status_code == 200
        payload = response.json()
        assert payload["totalConversations"] == 2
        assert payload["totalMessages"] == 3
        assert payload["avgResponseTime"] == 166
        assert payload["messagesToday"] == 1
        assert payload["conversationsThisWeek"] == 1
        assert payload["topModels"][0]["model"] == "personaplex-7b-v1"


def test_analytics_reset_requires_write_scope() -> None:
    app = create_app(
        settings=Settings(
            analytics_enabled=True,
            analytics_base_url="http://analytics.test",
            api_key_records="kid-reader:reader-key=read",
        )
    )
    headers = {"x-api-key": "reader-key", "x-api-key-id": "kid-reader"}

    with TestClient(app) as client:
        response = client.delete("/v1/analytics/reset", headers=headers)
        assert response.status_code == 403


def test_analytics_reset_deletes_owner_metrics() -> None:
    app = create_app(
        settings=Settings(
            analytics_enabled=True,
            analytics_base_url="http://analytics.test",
            api_key_records="kid-writer:writer-key=write",
        )
    )
    headers = {"x-api-key": "writer-key", "x-api-key-id": "kid-writer"}

    with TestClient(app) as client:
        async def fake_delete_owner_metrics(*, owner: str) -> int:
            assert owner == "kid-writer"
            return 7

        client.app.state.analytics_reporter.delete_owner_metrics = fake_delete_owner_metrics

        response = client.delete("/v1/analytics/reset", headers=headers)
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "deleted_count": 7}
