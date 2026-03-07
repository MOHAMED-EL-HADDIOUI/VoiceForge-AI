from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[3]
ANALYTICS_SERVICE_PATH = ROOT / "services" / "analytics"
if str(ANALYTICS_SERVICE_PATH) not in sys.path:
    sys.path.insert(0, str(ANALYTICS_SERVICE_PATH))

from voiceforge_analytics.main import AnalyticsSettings, create_app  # noqa: E402


def test_analytics_ingest_and_recent_in_memory() -> None:
    app = create_app(
        settings=AnalyticsSettings(
            database_url="",
            fail_open=True,
        )
    )
    with TestClient(app) as client:
        ingest = client.post(
            "/v1/metrics/conversations",
            json={
                "conversation_id": "conv-1",
                "source": "web",
                "latency_ms": 120,
                "tokens_in": 12,
                "tokens_out": 24,
                "status": "ok",
                "trace_id": "trace-1",
                "metadata": {"replayed": False},
            },
        )
        assert ingest.status_code == 200
        assert ingest.json()["ok"] is True
        assert ingest.json()["backend"] == "memory"

        recent = client.get("/v1/metrics/conversations/recent?limit=10")
        assert recent.status_code == 200
        payload = recent.json()
        assert payload["backend"] == "memory"
        assert payload["count"] == 1
        assert payload["items"][0]["conversation_id"] == "conv-1"


def test_analytics_readiness_fail_open_memory() -> None:
    app = create_app(
        settings=AnalyticsSettings(
            database_url="",
            fail_open=True,
        )
    )
    with TestClient(app) as client:
        response = client.get("/health/ready")
        assert response.status_code == 200
        assert response.json()["status"] == "ready"
        assert response.json()["backend"] == "memory"


def test_analytics_owner_export_and_delete_flow() -> None:
    app = create_app(
        settings=AnalyticsSettings(
            database_url="",
            fail_open=True,
        )
    )
    with TestClient(app) as client:
        ingest = client.post(
            "/v1/metrics/conversations",
            json={
                "conversation_id": "conv-owner-1",
                "source": "web",
                "latency_ms": 80,
                "tokens_in": 10,
                "tokens_out": 20,
                "status": "ok",
                "metadata": {"owner": "owner@voiceforge.ai"},
            },
        )
        assert ingest.status_code == 200

        owner_rows = client.get("/v1/metrics/conversations/owner/owner@voiceforge.ai")
        assert owner_rows.status_code == 200
        assert owner_rows.json()["count"] >= 1

        deleted = client.delete("/v1/metrics/conversations/owner/owner@voiceforge.ai")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] >= 1
