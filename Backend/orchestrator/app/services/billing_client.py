from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import Request, WebSocket


@dataclass(frozen=True, slots=True)
class BillingDecision:
    allowed: bool
    customer_id: str
    tier_id: str | None = None
    reason: str | None = None
    remaining_calls_today: int | None = None


class BillingClient:
    def __init__(
        self,
        *,
        enabled: bool,
        base_url: str,
        timeout_seconds: float = 1.5,
        fail_open: bool = True,
    ) -> None:
        self._enabled = enabled and bool(base_url.strip())
        self._base_url = base_url.strip().rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._fail_open = fail_open
        self._client: httpx.AsyncClient | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def connect(self) -> None:
        if not self._enabled:
            return
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout_seconds)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def resolve_customer_id_from_request(self, request: Request | WebSocket) -> str:
        explicit = request.headers.get("x-customer-id", "").strip()
        if explicit:
            return explicit

        key_id = request.headers.get("x-api-key-id", "").strip()
        if key_id:
            return key_id

        api_key = request.headers.get("x-api-key", "").strip()
        if api_key:
            digest = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]
            return f"key:{digest}"

        user_email = getattr(request.state, "auth_user_email", None)
        if isinstance(user_email, str) and user_email:
            return user_email.strip().lower()

        client_ip = request.client.host if request.client else "unknown"
        return f"anonymous:{client_ip}"

    async def check_quota(self, *, customer_id: str, calls_requested: int = 1) -> BillingDecision:
        if not self._enabled:
            return BillingDecision(allowed=True, customer_id=customer_id)
        client = await self._ensure_client()
        if client is None:
            return BillingDecision(allowed=self._fail_open, customer_id=customer_id, reason="billing_unavailable")

        try:
            response = await client.post(
                f"{self._base_url}/v1/quota/check",
                json={
                    "customer_id": customer_id,
                    "calls_requested": calls_requested,
                },
            )
            response.raise_for_status()
            payload = response.json()
            return BillingDecision(
                allowed=bool(payload.get("allowed")),
                customer_id=str(payload.get("customer_id") or customer_id),
                tier_id=str(payload.get("tier_id")) if payload.get("tier_id") is not None else None,
                reason=str(payload.get("reason")) if payload.get("reason") else None,
                remaining_calls_today=(
                    int(payload["remaining_calls_today"])
                    if payload.get("remaining_calls_today") is not None
                    else None
                ),
            )
        except Exception:
            return BillingDecision(allowed=self._fail_open, customer_id=customer_id, reason="billing_unavailable")

    async def check_subscription_status(self, *, customer_id: str) -> bool:
        if not self._enabled:
            return True
        client = await self._ensure_client()
        if client is None:
            return self._fail_open

        try:
            response = await client.get(
                f"{self._base_url}/v1/customer/subscription",
                params={"customer_id": customer_id},
            )
            response.raise_for_status()
            payload = response.json()
            status = str(payload.get("status") or "active").lower()
            return status in {"active", "trialing", "past_due"}
        except Exception:
            return self._fail_open

    async def ingest_usage(
        self,
        *,
        customer_id: str,
        conversation_id: str,
        api_calls: int,
        tokens_in: int,
        tokens_out: int,
        source: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        if not self._enabled:
            return
        client = await self._ensure_client()
        if client is None:
            return
        try:
            await client.post(
                f"{self._base_url}/v1/metering/ingest",
                json={
                    "customer_id": customer_id,
                    "conversation_id": conversation_id,
                    "api_calls": max(0, api_calls),
                    "tokens_in": max(0, tokens_in),
                    "tokens_out": max(0, tokens_out),
                    "source": source,
                    "metadata": metadata or {},
                },
            )
        except Exception:
            return

    async def list_usage(self, *, customer_id: str, limit: int = 500) -> list[dict[str, Any]]:
        if not self._enabled:
            return []
        client = await self._ensure_client()
        if client is None:
            return []
        try:
            response = await client.get(
                f"{self._base_url}/v1/customer/usage",
                params={"customer_id": customer_id, "limit": max(1, min(limit, 5000))},
                headers={"x-customer-id": customer_id},
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("items")
            if isinstance(items, list):
                return [item for item in items if isinstance(item, dict)]
            return []
        except Exception:
            return []

    async def list_invoices(self, *, customer_id: str, limit: int = 200) -> list[dict[str, Any]]:
        if not self._enabled:
            return []
        client = await self._ensure_client()
        if client is None:
            return []
        try:
            response = await client.get(
                f"{self._base_url}/v1/customer/invoices",
                params={"customer_id": customer_id, "limit": max(1, min(limit, 5000))},
                headers={"x-customer-id": customer_id},
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("items")
            if isinstance(items, list):
                return [item for item in items if isinstance(item, dict)]
            return []
        except Exception:
            return []

    async def delete_customer_data(self, *, customer_id: str) -> dict[str, int]:
        if not self._enabled:
            return {
                "deleted_usage_events": 0,
                "deleted_invoices": 0,
                "deleted_privacy_preferences": 0,
                "deleted_subscriptions": 0,
            }
        client = await self._ensure_client()
        if client is None:
            return {
                "deleted_usage_events": 0,
                "deleted_invoices": 0,
                "deleted_privacy_preferences": 0,
                "deleted_subscriptions": 0,
            }
        try:
            response = await client.delete(
                f"{self._base_url}/v1/customer/data",
                params={"customer_id": customer_id},
                headers={"x-customer-id": customer_id},
            )
            response.raise_for_status()
            payload = response.json()
            return {
                "deleted_usage_events": int(payload.get("deleted_usage_events", 0)),
                "deleted_invoices": int(payload.get("deleted_invoices", 0)),
                "deleted_privacy_preferences": int(payload.get("deleted_privacy_preferences", 0)),
                "deleted_subscriptions": int(payload.get("deleted_subscriptions", 0)),
            }
        except Exception:
            return {
                "deleted_usage_events": 0,
                "deleted_invoices": 0,
                "deleted_privacy_preferences": 0,
                "deleted_subscriptions": 0,
            }

    async def _ensure_client(self) -> httpx.AsyncClient | None:
        if not self._enabled:
            return None
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout_seconds)
        return self._client
