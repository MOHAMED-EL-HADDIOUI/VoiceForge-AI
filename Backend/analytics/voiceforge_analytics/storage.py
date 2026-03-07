from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from threading import Lock
from typing import Any

try:
    import psycopg
except Exception:  # pragma: no cover - runtime dependency import
    psycopg = None


LOGGER = logging.getLogger("voiceforge.analytics.storage")


@dataclass(frozen=True, slots=True)
class ConversationMetricRecord:
    conversation_id: str
    source: str
    latency_ms: int
    tokens_in: int
    tokens_out: int
    status: str
    trace_id: str | None
    metadata: dict[str, Any]
    occurred_at: datetime

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["occurred_at"] = self.occurred_at.astimezone(UTC).isoformat()
        return payload


class AnalyticsStore:
    def __init__(
        self,
        *,
        database_url: str,
        fail_open: bool,
        max_memory_records: int,
    ) -> None:
        self._database_url = database_url.strip()
        self._fail_open = fail_open
        self._max_memory_records = max_memory_records

        self._lock = Lock()
        self._connection: Any | None = None
        self._memory: list[ConversationMetricRecord] = []
        self._last_connect_error: str | None = None

    @property
    def backend(self) -> str:
        return "postgres" if self._connection is not None else "memory"

    def connect(self) -> None:
        if not self._database_url:
            self._last_connect_error = "database_url_empty"
            return

        if psycopg is None:
            message = "psycopg is not available"
            self._last_connect_error = message
            if self._fail_open:
                LOGGER.warning("analytics_storage_fallback reason=%s", message)
                return
            raise RuntimeError(message)

        try:
            connection = psycopg.connect(self._database_url)
            connection.autocommit = True
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS conversation_metrics (
                        id BIGSERIAL PRIMARY KEY,
                        conversation_id TEXT NOT NULL,
                        source TEXT NOT NULL,
                        latency_ms INTEGER NOT NULL,
                        tokens_in INTEGER NOT NULL,
                        tokens_out INTEGER NOT NULL,
                        status TEXT NOT NULL,
                        trace_id TEXT,
                        metadata JSONB NOT NULL,
                        occurred_at TIMESTAMPTZ NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cursor.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_conversation_metrics_occurred_at
                    ON conversation_metrics (occurred_at DESC)
                    """
                )
            with self._lock:
                self._connection = connection
                self._last_connect_error = None
        except Exception as exc:
            self._last_connect_error = str(exc)
            if self._fail_open:
                LOGGER.warning("analytics_storage_fallback reason=%s", exc)
                return
            raise

    def close(self) -> None:
        with self._lock:
            connection = self._connection
            self._connection = None
        if connection is not None:
            connection.close()

    def readiness(self) -> tuple[bool, str]:
        with self._lock:
            if self._connection is not None:
                return True, "postgres_ready"
            if self._fail_open:
                reason = self._last_connect_error or "memory_mode"
                return True, f"memory_mode:{reason}"
            return False, self._last_connect_error or "not_connected"

    def insert(self, record: ConversationMetricRecord) -> None:
        with self._lock:
            connection = self._connection

        if connection is not None:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO conversation_metrics (
                        conversation_id,
                        source,
                        latency_ms,
                        tokens_in,
                        tokens_out,
                        status,
                        trace_id,
                        metadata,
                        occurred_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                    """,
                    (
                        record.conversation_id,
                        record.source,
                        record.latency_ms,
                        record.tokens_in,
                        record.tokens_out,
                        record.status,
                        record.trace_id,
                        json.dumps(record.metadata),
                        record.occurred_at.astimezone(UTC),
                    ),
                )
            return

        with self._lock:
            self._memory.append(record)
            if len(self._memory) > self._max_memory_records:
                overflow = len(self._memory) - self._max_memory_records
                if overflow > 0:
                    del self._memory[:overflow]

    def list_recent(self, *, limit: int) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(limit, 200))

        with self._lock:
            connection = self._connection

        if connection is not None:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        conversation_id,
                        source,
                        latency_ms,
                        tokens_in,
                        tokens_out,
                        status,
                        trace_id,
                        metadata,
                        occurred_at
                    FROM conversation_metrics
                    ORDER BY occurred_at DESC
                    LIMIT %s
                    """,
                    (bounded_limit,),
                )
                rows = cursor.fetchall()
            payload: list[dict[str, Any]] = []
            for row in rows:
                payload.append(
                    {
                        "conversation_id": row[0],
                        "source": row[1],
                        "latency_ms": row[2],
                        "tokens_in": row[3],
                        "tokens_out": row[4],
                        "status": row[5],
                        "trace_id": row[6],
                        "metadata": row[7] if isinstance(row[7], dict) else {},
                        "occurred_at": row[8].astimezone(UTC).isoformat(),
                    }
                )
            return payload

        with self._lock:
            values = list(self._memory)
        values.sort(key=lambda item: item.occurred_at, reverse=True)
        return [item.as_dict() for item in values[:bounded_limit]]

    def list_by_owner(self, *, owner: str, limit: int) -> list[dict[str, Any]]:
        normalized_owner = owner.strip().lower()
        if not normalized_owner:
            return []
        bounded_limit = max(1, min(limit, 5000))

        with self._lock:
            connection = self._connection

        if connection is not None:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        conversation_id,
                        source,
                        latency_ms,
                        tokens_in,
                        tokens_out,
                        status,
                        trace_id,
                        metadata,
                        occurred_at
                    FROM conversation_metrics
                    WHERE
                        lower(COALESCE(metadata->>'owner', '')) = %s OR
                        lower(COALESCE(metadata->>'user_email', '')) = %s OR
                        lower(COALESCE(metadata->>'customer_id', '')) = %s
                    ORDER BY occurred_at DESC
                    LIMIT %s
                    """,
                    (normalized_owner, normalized_owner, normalized_owner, bounded_limit),
                )
                rows = cursor.fetchall()
            payload: list[dict[str, Any]] = []
            for row in rows:
                payload.append(
                    {
                        "conversation_id": row[0],
                        "source": row[1],
                        "latency_ms": row[2],
                        "tokens_in": row[3],
                        "tokens_out": row[4],
                        "status": row[5],
                        "trace_id": row[6],
                        "metadata": row[7] if isinstance(row[7], dict) else {},
                        "occurred_at": row[8].astimezone(UTC).isoformat(),
                    }
                )
            return payload

        with self._lock:
            values = list(self._memory)
        values.sort(key=lambda item: item.occurred_at, reverse=True)
        output: list[dict[str, Any]] = []
        for item in values:
            owner_candidates = {
                str(item.metadata.get("owner", "")).strip().lower(),
                str(item.metadata.get("user_email", "")).strip().lower(),
                str(item.metadata.get("customer_id", "")).strip().lower(),
            }
            if normalized_owner not in owner_candidates:
                continue
            output.append(item.as_dict())
            if len(output) >= bounded_limit:
                break
        return output

    def delete_by_owner(self, *, owner: str) -> int:
        normalized_owner = owner.strip().lower()
        if not normalized_owner:
            return 0

        with self._lock:
            connection = self._connection

        if connection is not None:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM conversation_metrics
                    WHERE
                        lower(COALESCE(metadata->>'owner', '')) = %s OR
                        lower(COALESCE(metadata->>'user_email', '')) = %s OR
                        lower(COALESCE(metadata->>'customer_id', '')) = %s
                    """,
                    (normalized_owner, normalized_owner, normalized_owner),
                )
                deleted = cursor.rowcount or 0
            return int(deleted)

        with self._lock:
            before = len(self._memory)
            self._memory = [
                item
                for item in self._memory
                if normalized_owner
                not in {
                    str(item.metadata.get("owner", "")).strip().lower(),
                    str(item.metadata.get("user_email", "")).strip().lower(),
                    str(item.metadata.get("customer_id", "")).strip().lower(),
                }
            ]
            return before - len(self._memory)
