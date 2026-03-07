from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .storage import AnalyticsStore, ConversationMetricRecord


LOGGER = logging.getLogger("voiceforge.analytics")


def _configure_logging(level: str) -> None:
    resolved_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=resolved_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _log_event(event: str, **fields: object) -> None:
    payload = {"event": event, **fields}
    LOGGER.info(json.dumps(payload, default=str, ensure_ascii=True))


class AnalyticsSettings(BaseSettings):
    service_name: str = "voiceforge-analytics"
    log_level: str = "INFO"
    database_url: str = "postgresql://voiceforge:voiceforge@postgres:5432/voiceforge"
    fail_open: bool = True
    max_memory_records: int = Field(default=5000, ge=10, le=1_000_000)

    model_config = SettingsConfigDict(
        env_prefix="VOICEFORGE_ANALYTICS_",
        extra="ignore",
    )


class ConversationMetricIn(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    source: str = Field(default="unknown", min_length=1, max_length=64)
    latency_ms: int = Field(ge=0, le=600_000)
    tokens_in: int = Field(default=0, ge=0, le=5_000_000)
    tokens_out: int = Field(default=0, ge=0, le=5_000_000)
    status: str = Field(default="ok", min_length=1, max_length=32)
    trace_id: str | None = Field(default=None, max_length=128)
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime | None = None


class ServiceMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._ingest_total = 0
        self._errors_total = 0
        self._latency_seconds_sum = 0.0
        self._latency_seconds_count = 0

    def observe(self, *, success: bool, latency_seconds: float) -> None:
        with self._lock:
            self._ingest_total += 1
            if not success:
                self._errors_total += 1
            self._latency_seconds_sum += max(0.0, latency_seconds)
            self._latency_seconds_count += 1

    def render_prometheus(self, *, backend: str, ready: bool) -> str:
        with self._lock:
            ingest_total = self._ingest_total
            errors_total = self._errors_total
            latency_sum = self._latency_seconds_sum
            latency_count = self._latency_seconds_count

        backend_flag = 1 if backend == "postgres" else 0
        ready_flag = 1 if ready else 0

        lines = [
            "# HELP voiceforge_analytics_ingest_total Total ingested conversation metrics.",
            "# TYPE voiceforge_analytics_ingest_total counter",
            f"voiceforge_analytics_ingest_total {ingest_total}",
            "# HELP voiceforge_analytics_errors_total Total failed ingestion attempts.",
            "# TYPE voiceforge_analytics_errors_total counter",
            f"voiceforge_analytics_errors_total {errors_total}",
            "# HELP voiceforge_analytics_latency_seconds_sum Sum of ingestion latency.",
            "# TYPE voiceforge_analytics_latency_seconds_sum counter",
            f"voiceforge_analytics_latency_seconds_sum {latency_sum:.9f}",
            "# HELP voiceforge_analytics_latency_seconds_count Ingestion latency observations.",
            "# TYPE voiceforge_analytics_latency_seconds_count counter",
            f"voiceforge_analytics_latency_seconds_count {latency_count}",
            "# HELP voiceforge_analytics_backend_postgres 1 if postgres backend is active.",
            "# TYPE voiceforge_analytics_backend_postgres gauge",
            f"voiceforge_analytics_backend_postgres {backend_flag}",
            "# HELP voiceforge_analytics_ready 1 when analytics service is ready.",
            "# TYPE voiceforge_analytics_ready gauge",
            f"voiceforge_analytics_ready {ready_flag}",
        ]
        return "\n".join(lines) + "\n"


@dataclass(slots=True)
class AppState:
    settings: AnalyticsSettings
    store: AnalyticsStore
    metrics: ServiceMetrics
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def _normalize_datetime(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def create_app(settings: AnalyticsSettings | None = None) -> FastAPI:
    resolved_settings = settings or AnalyticsSettings()
    _configure_logging(resolved_settings.log_level)

    state = AppState(
        settings=resolved_settings,
        store=AnalyticsStore(
            database_url=resolved_settings.database_url,
            fail_open=resolved_settings.fail_open,
            max_memory_records=resolved_settings.max_memory_records,
        ),
        metrics=ServiceMetrics(),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            await asyncio.to_thread(state.store.connect)
            ready, readiness_detail = state.store.readiness()
            _log_event(
                "analytics_service_started",
                backend=state.store.backend,
                ready=ready,
                readiness=readiness_detail,
            )
        except Exception as exc:
            _log_event("analytics_startup_failed", error=str(exc))
            raise
        try:
            yield
        finally:
            await asyncio.to_thread(state.store.close)
            _log_event("analytics_service_stopped")

    app = FastAPI(
        title="VoiceForge Analytics",
        version="0.1.0",
        description="Conversation metrics collector with PostgreSQL persistence",
        lifespan=lifespan,
    )
    app.state.container = state

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready(request: Request) -> dict[str, object]:
        container: AppState = request.app.state.container
        ready, detail = container.store.readiness()
        return {
            "status": "ready" if ready else "degraded",
            "backend": container.store.backend,
            "detail": detail,
        }

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics(request: Request) -> str:
        container: AppState = request.app.state.container
        ready, _detail = container.store.readiness()
        return container.metrics.render_prometheus(
            backend=container.store.backend,
            ready=ready,
        )

    @app.post("/v1/metrics/conversations")
    async def ingest_metric(payload: ConversationMetricIn, request: Request) -> dict[str, object]:
        container: AppState = request.app.state.container
        started = time.perf_counter()
        occurred_at = _normalize_datetime(payload.occurred_at)
        record = ConversationMetricRecord(
            conversation_id=payload.conversation_id.strip(),
            source=payload.source.strip().lower(),
            latency_ms=payload.latency_ms,
            tokens_in=payload.tokens_in,
            tokens_out=payload.tokens_out,
            status=payload.status.strip().lower(),
            trace_id=payload.trace_id.strip() if payload.trace_id else None,
            metadata=payload.metadata,
            occurred_at=occurred_at,
        )

        try:
            await asyncio.to_thread(container.store.insert, record)
            container.metrics.observe(success=True, latency_seconds=time.perf_counter() - started)
            _log_event(
                "analytics_metric_ingested",
                conversation_id=record.conversation_id,
                source=record.source,
                status=record.status,
                backend=container.store.backend,
            )
        except Exception as exc:
            container.metrics.observe(success=False, latency_seconds=time.perf_counter() - started)
            _log_event("analytics_metric_ingest_failed", error=str(exc))
            raise HTTPException(status_code=502, detail="failed to persist analytics metric") from exc

        return {
            "ok": True,
            "backend": container.store.backend,
            "occurred_at": record.occurred_at.isoformat(),
        }

    @app.get("/v1/metrics/conversations/recent")
    async def recent_metrics(request: Request, limit: int = 50) -> dict[str, object]:
        container: AppState = request.app.state.container
        rows = await asyncio.to_thread(container.store.list_recent, limit=limit)
        return {
            "backend": container.store.backend,
            "count": len(rows),
            "items": rows,
        }

    @app.get("/v1/metrics/conversations/owner/{owner}")
    async def owner_metrics(request: Request, owner: str, limit: int = 500) -> dict[str, object]:
        container: AppState = request.app.state.container
        rows = await asyncio.to_thread(
            container.store.list_by_owner,
            owner=owner,
            limit=limit,
        )
        return {
            "backend": container.store.backend,
            "owner": owner.strip().lower(),
            "count": len(rows),
            "items": rows,
        }

    @app.delete("/v1/metrics/conversations/owner/{owner}")
    async def delete_owner_metrics(request: Request, owner: str) -> dict[str, object]:
        container: AppState = request.app.state.container
        deleted = await asyncio.to_thread(container.store.delete_by_owner, owner=owner)
        return {
            "ok": True,
            "owner": owner.strip().lower(),
            "deleted": deleted,
        }

    return app


app = create_app()
