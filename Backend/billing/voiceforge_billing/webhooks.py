from __future__ import annotations

import json
from typing import Any

import stripe

from .invoices import InvoiceService
from .models import BillingStore


class StripeWebhookHandler:
    def __init__(
        self,
        *,
        store: BillingStore,
        invoices: InvoiceService,
        webhook_secret: str,
    ) -> None:
        self._store = store
        self._invoices = invoices
        self._webhook_secret = webhook_secret.strip()

    def parse_event(self, *, body: bytes, signature: str | None) -> dict[str, Any]:
        if self._webhook_secret:
            if not signature:
                raise ValueError("Missing Stripe signature header")
            event = stripe.Webhook.construct_event(
                payload=body.decode("utf-8"),
                sig_header=signature,
                secret=self._webhook_secret,
            )
            return event  # type: ignore[return-value]
        parsed = json.loads(body.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("Invalid webhook payload")
        return parsed

    def handle_event(self, event: dict[str, Any]) -> dict[str, Any]:
        event_type = str(event.get("type") or "").strip()
        data = event.get("data")
        data_object = data.get("object") if isinstance(data, dict) else {}
        if not isinstance(data_object, dict):
            data_object = {}

        if event_type == "customer.subscription.created":
            customer_id = str(data_object.get("customer") or "").strip()
            tier_id = self._tier_from_price_id(str(data_object.get("plan", {}).get("id", "")).strip())
            if customer_id and tier_id:
                self._store.set_subscription_tier(customer_id=customer_id, tier_id=tier_id, status="active")
            return {"ok": True, "event_type": event_type}

        if event_type == "customer.subscription.updated":
            customer_id = str(data_object.get("customer") or "").strip()
            status = str(data_object.get("status") or "active").strip()
            tier_id = self._tier_from_price_id(str(data_object.get("plan", {}).get("id", "")).strip()) or "pro"
            if customer_id:
                self._store.set_subscription_tier(customer_id=customer_id, tier_id=tier_id, status=status)
            return {"ok": True, "event_type": event_type}

        if event_type == "customer.subscription.deleted":
            customer_id = str(data_object.get("customer") or "").strip()
            if customer_id:
                self._store.set_subscription_tier(customer_id=customer_id, tier_id="free", status="canceled")
            return {"ok": True, "event_type": event_type}

        if event_type == "invoice.payment_succeeded":
            invoice_id = str(data_object.get("metadata", {}).get("voiceforge_invoice_id") or "").strip()
            payment_intent = str(data_object.get("payment_intent") or "").strip() or None
            if invoice_id:
                self._invoices.mark_invoice_paid(
                    invoice_id=invoice_id,
                    stripe_payment_intent_id=payment_intent,
                )
            return {"ok": True, "event_type": event_type}

        return {"ok": True, "event_type": event_type or "ignored"}

    @staticmethod
    def _tier_from_price_id(price_id: str) -> str | None:
        normalized = price_id.lower()
        if "enterprise" in normalized:
            return "enterprise"
        if "pro" in normalized:
            return "pro"
        if "free" in normalized:
            return "free"
        return None
