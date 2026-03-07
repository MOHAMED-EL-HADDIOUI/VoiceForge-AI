from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx

from .models import BillingStore


class UsageMetering:
    def __init__(
        self,
        *,
        store: BillingStore,
        analytics_base_url: str,
        analytics_timeout_seconds: float = 2.0,
    ) -> None:
        self._store = store
        self._analytics_base_url = analytics_base_url.strip().rstrip("/")
        self._analytics_timeout_seconds = analytics_timeout_seconds
        self._client: httpx.Client | None = None

    def connect(self) -> None:
        if self._client is None:
            self._client = httpx.Client(timeout=self._analytics_timeout_seconds)

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def ingest(
        self,
        *,
        customer_id: str,
        conversation_id: str,
        api_calls: int,
        tokens_in: int,
        tokens_out: int,
        source: str,
        metadata: dict[str, Any] | None = None,
        occurred_at: datetime | None = None,
    ) -> dict[str, Any]:
        return self._store.ingest_usage_event(
            customer_id=customer_id,
            conversation_id=conversation_id,
            api_calls=api_calls,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            source=source,
            metadata=metadata,
            occurred_at=occurred_at,
        )

    def sync_recent_from_analytics(self, *, limit: int = 100) -> dict[str, int]:
        if not self._analytics_base_url:
            return {"ingested": 0}
        if self._client is None:
            self.connect()
        client = self._client
        if client is None:
            return {"ingested": 0}

        response = client.get(
            f"{self._analytics_base_url}/v1/metrics/conversations/recent",
            params={"limit": max(1, min(limit, 500))},
        )
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items")
        if not isinstance(items, list):
            return {"ingested": 0}

        ingested = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            conversation_id = str(item.get("conversation_id") or "").strip()
            if not conversation_id:
                continue
            metadata = item.get("metadata")
            if not isinstance(metadata, dict):
                metadata = {}
            customer_id = str(
                metadata.get("customer_id")
                or metadata.get("kid")
                or metadata.get("api_key_id")
                or "anonymous"
            ).strip()
            occurred_at_raw = item.get("occurred_at")
            occurred_at: datetime | None
            if isinstance(occurred_at_raw, str) and occurred_at_raw:
                try:
                    occurred_at = datetime.fromisoformat(occurred_at_raw.replace("Z", "+00:00"))
                    if occurred_at.tzinfo is None:
                        occurred_at = occurred_at.replace(tzinfo=UTC)
                    else:
                        occurred_at = occurred_at.astimezone(UTC)
                except Exception:
                    occurred_at = None
            else:
                occurred_at = None
            self.ingest(
                customer_id=customer_id,
                conversation_id=conversation_id,
                api_calls=1,
                tokens_in=int(item.get("tokens_in") or 0),
                tokens_out=int(item.get("tokens_out") or 0),
                source=str(item.get("source") or "analytics"),
                metadata=metadata,
                occurred_at=occurred_at,
            )
            ingested += 1

        return {"ingested": ingested}
