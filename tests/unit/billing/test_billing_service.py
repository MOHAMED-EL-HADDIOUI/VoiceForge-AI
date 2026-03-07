from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from voiceforge_billing.main import BillingSettings, create_app


def _app() -> TestClient:
    app = create_app(
        settings=BillingSettings(
            database_url="sqlite:///:memory:",
            stripe_webhook_secret="",
        )
    )
    return TestClient(app)


def test_quota_check_respects_free_tier_limit() -> None:
    with _app() as client:
        customer_id = "kid-free-1"
        for _ in range(100):
            allowed = client.post("/v1/quota/check", json={"customer_id": customer_id, "calls_requested": 1})
            assert allowed.status_code == 200
            assert allowed.json()["allowed"] is True

        denied = client.post("/v1/quota/check", json={"customer_id": customer_id, "calls_requested": 1})
        assert denied.status_code == 200
        assert denied.json()["allowed"] is False
        assert denied.json()["reason"] == "daily_quota_exceeded"


def test_admin_can_upgrade_subscription_tier() -> None:
    with _app() as client:
        set_tier = client.post(
            "/v1/admin/subscriptions/set-tier",
            json={"customer_id": "kid-pro-1", "tier_id": "pro", "status": "active"},
        )
        assert set_tier.status_code == 200
        assert set_tier.json()["tier_id"] == "pro"

        quota = client.post("/v1/quota/check", json={"customer_id": "kid-pro-1", "calls_requested": 200})
        assert quota.status_code == 200
        assert quota.json()["allowed"] is True


def test_usage_ingest_and_invoice_generation() -> None:
    with _app() as client:
        ingest = client.post(
            "/v1/metering/ingest",
            json={
                "customer_id": "kid-bill-1",
                "conversation_id": "conv-1",
                "api_calls": 1,
                "tokens_in": 500,
                "tokens_out": 1000,
                "source": "rest",
            },
        )
        assert ingest.status_code == 200
        assert ingest.json()["ok"] is True
        assert ingest.json()["cost_usd"] > 0

        start = (datetime.now(UTC) - timedelta(days=1)).isoformat()
        end = datetime.now(UTC).isoformat()
        invoice = client.post(
            "/v1/admin/invoices/generate",
            json={"customer_id": "kid-bill-1", "period_start": start, "period_end": end},
        )
        assert invoice.status_code == 200
        assert invoice.json()["invoice_id"]
        invoices = client.get("/v1/customer/invoices", params={"customer_id": "kid-bill-1"})
        assert invoices.status_code == 200
        assert invoices.json()["count"] >= 1


def test_customer_privacy_and_data_delete_flow() -> None:
    with _app() as client:
        privacy = client.get("/v1/customer/privacy", params={"customer_id": "kid-privacy-1"})
        assert privacy.status_code == 200
        assert privacy.json()["do_not_sell"] is False

        updated = client.patch(
            "/v1/customer/privacy",
            json={"customer_id": "kid-privacy-1", "do_not_sell": True},
        )
        assert updated.status_code == 200
        assert updated.json()["do_not_sell"] is True

        ingest = client.post(
            "/v1/metering/ingest",
            json={
                "customer_id": "kid-privacy-1",
                "conversation_id": "conv-delete-1",
                "api_calls": 1,
                "tokens_in": 10,
                "tokens_out": 10,
                "source": "rest",
            },
        )
        assert ingest.status_code == 200

        deleted = client.delete("/v1/customer/data", params={"customer_id": "kid-privacy-1"})
        assert deleted.status_code == 200
        payload = deleted.json()
        assert payload["deleted_usage_events"] >= 1
        assert payload["deleted_privacy_preferences"] >= 1
