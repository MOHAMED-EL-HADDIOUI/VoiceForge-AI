from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.webhook_manager import WebhookEvent, WebhookManager


def test_webhook_manager_retries_delivery_and_verifies_signature() -> None:
    async def scenario() -> None:
        attempts = {"count": 0, "signature": "", "body": b""}

        def handler(request: httpx.Request) -> httpx.Response:
            attempts["count"] += 1
            attempts["signature"] = request.headers.get("X-Webhook-Signature", "")
            attempts["body"] = request.content
            if attempts["count"] == 1:
                return httpx.Response(500, json={"detail": "retry"})
            return httpx.Response(200, json={"ok": True})

        manager = WebhookManager()
        manager._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        await manager.register_endpoint(
            endpoint_id="whk_test",
            url="https://hooks.example.com/voiceforge",
            secret="super-secret-signing-key",
            events=["conversation.turn.completed"],
            owner="kid:web",
        )

        result = await manager.send_event(
            event=WebhookEvent(
                event_type="conversation.turn.completed",
                payload={"conversation_id": "c1"},
                timestamp=datetime.now(UTC),
                event_id="evt_1",
            ),
            owner="kid:web",
        )
        assert attempts["count"] == 2
        assert result["sent"] == 1
        assert manager.verify_signature(
            body=attempts["body"],
            signature=attempts["signature"],
            secret="super-secret-signing-key",
        )
        await manager.close()

    asyncio.run(scenario())


def test_webhook_endpoint_crud_is_scoped_by_owner() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-owner:owner-key=read|write,"
                "kid-other:other-key=read|write"
            ),
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}
    other_headers = {"x-api-key": "other-key", "x-api-key-id": "kid-other"}

    with TestClient(app) as client:
        created = client.post(
            "/v1/webhooks/endpoints",
            json={
                "url": "https://hooks.example.com/voiceforge",
                "secret": "super-secret-signing-key",
                "events": ["conversation.turn.completed"],
            },
            headers=owner_headers,
        )
        assert created.status_code == 200
        endpoint_id = created.json()["endpoint_id"]
        assert endpoint_id.startswith("whk_")

        listed = client.get("/v1/webhooks/endpoints", headers=owner_headers)
        assert listed.status_code == 200
        assert listed.json()["count"] == 1
        assert listed.json()["endpoints"][0]["endpoint_id"] == endpoint_id

        denied_delete = client.delete(f"/v1/webhooks/endpoints/{endpoint_id}", headers=other_headers)
        assert denied_delete.status_code == 404

        deleted = client.delete(f"/v1/webhooks/endpoints/{endpoint_id}", headers=owner_headers)
        assert deleted.status_code == 200
        assert deleted.json()["ok"] is True


def test_conversation_turn_emits_webhook_event() -> None:
    app = create_app(settings=Settings(api_key_records="kid-hook:hook-key=write|read"))
    headers = {
        "x-api-key": "hook-key",
        "x-api-key-id": "kid-hook",
        "x-request-id": "req-webhook-1",
    }

    with TestClient(app) as client:
        emitted: list[dict[str, object]] = []

        def fake_emit_event(*, event: WebhookEvent, owner: str, org_id: str | None = None) -> None:
            emitted.append({"event": event, "owner": owner, "org_id": org_id})

        client.app.state.webhook_manager.emit_event = fake_emit_event

        response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello webhook"},
            headers=headers,
        )
        assert response.status_code == 200
        assert len(emitted) == 1
        event = emitted[0]["event"]
        assert isinstance(event, WebhookEvent)
        assert event.event_type == "conversation.turn.completed"
        assert event.payload["request_id"] == "req-webhook-1"
        assert emitted[0]["owner"] == "billing:kid-hook"


def test_advanced_analytics_usage_endpoint_requires_auth_and_returns_payload() -> None:
    app = create_app(settings=Settings(api_key_records="kid-reader:reader-key=read"))

    with TestClient(app) as client:
        unauthorized = client.get("/v1/analytics/usage")
        assert unauthorized.status_code == 401

        authorized = client.get(
            "/v1/analytics/usage",
            headers={"x-api-key": "reader-key", "x-api-key-id": "kid-reader"},
        )
        assert authorized.status_code == 200
        payload = authorized.json()
        assert payload["total_conversations"] >= 0
        assert isinstance(payload["top_models"], dict)
