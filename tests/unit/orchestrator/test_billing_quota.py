from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_billing_fail_closed_blocks_conversation_requests() -> None:
    app = create_app(
        settings=Settings(
            billing_enabled=True,
            billing_base_url="http://127.0.0.1:9",
            billing_timeout_seconds=0.1,
            billing_fail_open=False,
        )
    )
    with TestClient(app) as client:
        response = client.post("/v1/conversations/turn", json={"message": "hello"})
        assert response.status_code == 402
        assert response.json()["detail"] == "Billing account is not active"


def test_billing_fail_open_allows_conversation_requests() -> None:
    app = create_app(
        settings=Settings(
            billing_enabled=True,
            billing_base_url="http://127.0.0.1:9",
            billing_timeout_seconds=0.1,
            billing_fail_open=True,
        )
    )
    with TestClient(app) as client:
        response = client.post("/v1/conversations/turn", json={"message": "hello"})
        assert response.status_code == 200
