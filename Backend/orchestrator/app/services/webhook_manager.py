from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx


LOGGER = logging.getLogger("voiceforge.webhooks")


@dataclass(slots=True)
class WebhookEvent:
    event_type: str
    payload: dict[str, Any]
    timestamp: datetime
    event_id: str


@dataclass(slots=True)
class WebhookEndpoint:
    endpoint_id: str
    url: str
    secret: str
    events: tuple[str, ...]
    owner: str
    org_id: str | None = None
    enabled: bool = True
    retry_count: int = 3
    timeout_seconds: float = 10.0
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class WebhookManager:
    """Manage outgoing webhooks for event notifications"""

    def __init__(self) -> None:
        self._endpoints: dict[str, WebhookEndpoint] = {}
        self._client: httpx.AsyncClient | None = None
        self._lock = asyncio.Lock()
        self._pending_tasks: set[asyncio.Task[Any]] = set()

    @property
    def endpoints(self) -> dict[str, WebhookEndpoint]:
        return self._endpoints

    async def connect(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)

    async def close(self) -> None:
        pending = list(self._pending_tasks)
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
            self._pending_tasks.clear()
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def register_endpoint(
        self,
        *,
        endpoint_id: str,
        url: str,
        secret: str,
        events: list[str],
        owner: str,
        org_id: str | None = None,
        enabled: bool = True,
        retry_count: int = 3,
        timeout_seconds: float = 10.0,
    ) -> WebhookEndpoint:
        normalized_events = tuple(sorted({event.strip() for event in events if event.strip()}))
        if not normalized_events:
            raise ValueError("At least one webhook event is required")
        endpoint = WebhookEndpoint(
            endpoint_id=endpoint_id,
            url=url,
            secret=secret,
            events=normalized_events,
            owner=owner,
            org_id=org_id,
            enabled=enabled,
            retry_count=max(1, min(retry_count, 10)),
            timeout_seconds=max(0.1, min(timeout_seconds, 30.0)),
        )
        async with self._lock:
            self._endpoints[endpoint_id] = endpoint
        return endpoint

    async def list_endpoints(
        self,
        *,
        owner: str,
        org_id: str | None = None,
    ) -> list[WebhookEndpoint]:
        async with self._lock:
            endpoints = [
                endpoint
                for endpoint in self._endpoints.values()
                if endpoint.owner == owner and endpoint.org_id == org_id
            ]
        return sorted(endpoints, key=lambda item: item.created_at, reverse=True)

    async def unregister_endpoint(
        self,
        *,
        endpoint_id: str,
        owner: str,
        org_id: str | None = None,
    ) -> bool:
        async with self._lock:
            endpoint = self._endpoints.get(endpoint_id)
            if endpoint is None:
                return False
            if endpoint.owner != owner or endpoint.org_id != org_id:
                return False
            self._endpoints.pop(endpoint_id, None)
        return True

    def emit_event(
        self,
        *,
        event: WebhookEvent,
        owner: str,
        org_id: str | None = None,
    ) -> None:
        task = asyncio.create_task(self.send_event(event=event, owner=owner, org_id=org_id))
        self._pending_tasks.add(task)

        def _cleanup(completed: asyncio.Task[dict[str, Any]]) -> None:
            self._pending_tasks.discard(completed)
            try:
                completed.result()
            except Exception:
                LOGGER.exception(
                    "webhook_delivery_task_failed event_id=%s event_type=%s",
                    event.event_id,
                    event.event_type,
                )

        task.add_done_callback(_cleanup)

    async def send_event(
        self,
        *,
        event: WebhookEvent,
        owner: str,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        if self._client is None:
            await self.connect()
        if self._client is None:
            return {"sent": 0, "failed": 0}

        async with self._lock:
            endpoints = list(self._endpoints.values())

        relevant = [
            endpoint
            for endpoint in endpoints
            if self._is_endpoint_relevant(
                endpoint=endpoint,
                event_type=event.event_type,
                owner=owner,
                org_id=org_id,
            )
        ]
        if not relevant:
            return {"sent": 0, "failed": 0, "results": []}

        delivery_results = await asyncio.gather(
            *(self._send_to_endpoint(endpoint=endpoint, event=event) for endpoint in relevant),
            return_exceptions=False,
        )
        results = [
            {
                "endpoint_id": endpoint.endpoint_id,
                "success": success,
                "status_code": status_code,
            }
            for endpoint, (success, status_code) in zip(relevant, delivery_results, strict=False)
        ]
        sent = sum(1 for r in results if r["success"])
        failed = len(results) - sent
        return {"sent": sent, "failed": failed, "results": results}

    @staticmethod
    def _is_endpoint_relevant(
        *,
        endpoint: WebhookEndpoint,
        event_type: str,
        owner: str,
        org_id: str | None,
    ) -> bool:
        if not endpoint.enabled:
            return False
        if endpoint.owner != owner or endpoint.org_id != org_id:
            return False
        if event_type not in endpoint.events and "*" not in endpoint.events:
            return False
        return True

    async def _send_to_endpoint(
        self,
        *,
        endpoint: WebhookEndpoint,
        event: WebhookEvent,
    ) -> tuple[bool, int | None]:
        payload = {
            "event_type": event.event_type,
            "event_id": event.event_id,
            "timestamp": event.timestamp.isoformat(),
            "payload": event.payload,
        }

        body = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("utf-8")
        signature = self._generate_signature(body=body, secret=endpoint.secret)
        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Signature": signature,
            "X-Webhook-Event": event.event_type,
            "X-Webhook-Id": event.event_id,
            "X-Webhook-Timestamp": str(int(event.timestamp.timestamp())),
            "User-Agent": "voiceforge-webhooks/1.0",
        }
        assert self._client is not None
        for attempt in range(endpoint.retry_count):
            try:
                response = await self._client.post(
                    endpoint.url,
                    content=body,
                    headers=headers,
                    timeout=endpoint.timeout_seconds,
                )
                if response.status_code < 500:
                    return response.status_code < 400, response.status_code
                LOGGER.warning(
                    "webhook_delivery_retry endpoint_id=%s event_id=%s attempt=%s/%s status_code=%s",
                    endpoint.endpoint_id,
                    event.event_id,
                    attempt + 1,
                    endpoint.retry_count,
                    response.status_code,
                )
            except Exception as exc:
                LOGGER.warning(
                    "webhook_delivery_exception endpoint_id=%s event_id=%s attempt=%s/%s reason=%s",
                    endpoint.endpoint_id,
                    event.event_id,
                    attempt + 1,
                    endpoint.retry_count,
                    exc,
                )
            if attempt < endpoint.retry_count - 1:
                await asyncio.sleep(float(2**attempt))
        return False, None

    @staticmethod
    def _generate_signature(*, body: bytes, secret: str) -> str:
        digest = hmac.new(
            secret.encode("utf-8"),
            body,
            hashlib.sha256,
        ).hexdigest()
        return f"sha256={digest}"

    def verify_signature(self, *, body: bytes, signature: str, secret: str) -> bool:
        expected = self._generate_signature(body=body, secret=secret)
        normalized_signature = signature.strip()
        if "=" not in normalized_signature:
            normalized_signature = f"sha256={normalized_signature}"
        return hmac.compare_digest(expected, normalized_signature)
