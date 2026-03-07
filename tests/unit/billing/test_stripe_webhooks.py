from __future__ import annotations

from fastapi.testclient import TestClient

from voiceforge_billing.main import BillingSettings, create_app


def _client() -> TestClient:
    app = create_app(
        settings=BillingSettings(
            database_url="sqlite:///:memory:",
            stripe_webhook_secret="",
        )
    )
    return TestClient(app)


def test_subscription_created_webhook_sets_pro_tier() -> None:
    payload = {
        "type": "customer.subscription.created",
        "data": {
            "object": {
                "customer": "kid-stripe-1",
                "plan": {"id": "price_pro_monthly"},
            }
        },
    }
    with _client() as client:
        response = client.post("/v1/webhooks/stripe", json=payload)
        assert response.status_code == 200
        subscription = client.get("/v1/customer/subscription", params={"customer_id": "kid-stripe-1"})
        assert subscription.status_code == 200
        assert subscription.json()["tier_id"] == "pro"


def test_subscription_deleted_webhook_falls_back_to_free() -> None:
    with _client() as client:
        client.post(
            "/v1/admin/subscriptions/set-tier",
            json={"customer_id": "kid-stripe-2", "tier_id": "pro"},
        )
        payload = {
            "type": "customer.subscription.deleted",
            "data": {"object": {"customer": "kid-stripe-2"}},
        }
        response = client.post("/v1/webhooks/stripe", json=payload)
        assert response.status_code == 200
        subscription = client.get("/v1/customer/subscription", params={"customer_id": "kid-stripe-2"})
        assert subscription.status_code == 200
        assert subscription.json()["tier_id"] == "free"
