from __future__ import annotations

import logging
from typing import Any

import httpx


LOGGER = logging.getLogger("voiceforge.analytics_reporter")


class AnalyticsReporter:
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

    async def report_conversation_metric(
        self,
        *,
        conversation_id: str,
        source: str,
        latency_ms: int,
        status: str,
        trace_id: str | None = None,
        tokens_in: int = 0,
        tokens_out: int = 0,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        if not self._enabled:
            return

        client = self._client
        if client is None:
            await self.connect()
            client = self._client
        if client is None:
            return

        payload: dict[str, Any] = {
            "conversation_id": conversation_id,
            "source": source,
            "latency_ms": max(0, latency_ms),
            "tokens_in": max(0, tokens_in),
            "tokens_out": max(0, tokens_out),
            "status": status,
            "trace_id": trace_id,
            "metadata": metadata or {},
        }

        try:
            response = await client.post(
                f"{self._base_url}/v1/metrics/conversations",
                json=payload,
            )
            response.raise_for_status()
        except Exception as exc:
            if self._fail_open:
                LOGGER.warning(
                    "analytics_report_failed conversation_id=%s source=%s reason=%s",
                    conversation_id,
                    source,
                    exc,
                )
                return
            raise

    async def export_owner_metrics(self, *, owner: str, limit: int = 500) -> list[dict[str, Any]]:
        normalized_owner = owner.strip().lower()
        if not normalized_owner or not self._enabled:
            return []

        client = self._client
        if client is None:
            await self.connect()
            client = self._client
        if client is None:
            return []

        try:
            response = await client.get(
                f"{self._base_url}/v1/metrics/conversations/owner/{normalized_owner}",
                params={"limit": max(1, min(limit, 5000))},
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("items")
            if isinstance(items, list):
                return [item for item in items if isinstance(item, dict)]
            return []
        except Exception as exc:
            if self._fail_open:
                LOGGER.warning("analytics_export_owner_failed owner=%s reason=%s", normalized_owner, exc)
                return []
            raise

    async def delete_owner_metrics(self, *, owner: str) -> int:
        normalized_owner = owner.strip().lower()
        if not normalized_owner or not self._enabled:
            return 0

        client = self._client
        if client is None:
            await self.connect()
            client = self._client
        if client is None:
            return 0

        try:
            response = await client.delete(
                f"{self._base_url}/v1/metrics/conversations/owner/{normalized_owner}",
            )
            response.raise_for_status()
            payload = response.json()
            return int(payload.get("deleted", 0))
        except Exception as exc:
            if self._fail_open:
                LOGGER.warning("analytics_delete_owner_failed owner=%s reason=%s", normalized_owner, exc)
                return 0
            raise
