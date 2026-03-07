from __future__ import annotations

import json
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .invoices import InvoiceService
from .metering import UsageMetering
from .models import BillingStore
from .routes import admin, customer
from .webhooks import StripeWebhookHandler


LOGGER = logging.getLogger("voiceforge.billing")


def _configure_logging(level: str) -> None:
    resolved = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=resolved,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _log_event(event: str, **fields: object) -> None:
    LOGGER.info(json.dumps({"event": event, **fields}, ensure_ascii=True, default=str))


class BillingSettings(BaseSettings):
    service_name: str = "voiceforge-billing"
    log_level: str = "INFO"
    database_url: str = "postgresql://voiceforge:voiceforge@postgres:5432/voiceforge"
    analytics_base_url: str = "http://analytics:8100"
    analytics_timeout_seconds: float = Field(default=2.0, ge=0.2, le=30.0)
    stripe_api_key: str = ""
    stripe_webhook_secret: str = ""
    admin_token: str = ""

    model_config = SettingsConfigDict(
        env_prefix="VOICEFORGE_BILLING_",
        extra="ignore",
        protected_namespaces=(),
    )


class ServiceMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._requests_total = 0
        self._errors_total = 0
        self._quota_denied_total = 0
        self._latency_seconds_sum = 0.0
        self._latency_seconds_count = 0

    def observe(self, *, success: bool, latency_seconds: float, quota_denied: bool = False) -> None:
        with self._lock:
            self._requests_total += 1
            if not success:
                self._errors_total += 1
            if quota_denied:
                self._quota_denied_total += 1
            self._latency_seconds_sum += max(0.0, latency_seconds)
            self._latency_seconds_count += 1

    def render(self, *, backend: str) -> str:
        with self._lock:
            requests_total = self._requests_total
            errors_total = self._errors_total
            quota_denied_total = self._quota_denied_total
            latency_sum = self._latency_seconds_sum
            latency_count = self._latency_seconds_count

        lines = [
            "# HELP voiceforge_billing_requests_total Total requests processed by billing service.",
            "# TYPE voiceforge_billing_requests_total counter",
            f"voiceforge_billing_requests_total {requests_total}",
            "# HELP voiceforge_billing_errors_total Total billing endpoint errors.",
            "# TYPE voiceforge_billing_errors_total counter",
            f"voiceforge_billing_errors_total {errors_total}",
            "# HELP voiceforge_billing_quota_denied_total Total denied quota checks.",
            "# TYPE voiceforge_billing_quota_denied_total counter",
            f"voiceforge_billing_quota_denied_total {quota_denied_total}",
            "# HELP voiceforge_billing_latency_seconds_sum Sum of billing endpoint latency.",
            "# TYPE voiceforge_billing_latency_seconds_sum counter",
            f"voiceforge_billing_latency_seconds_sum {latency_sum:.9f}",
            "# HELP voiceforge_billing_latency_seconds_count Count of latency observations.",
            "# TYPE voiceforge_billing_latency_seconds_count counter",
            f"voiceforge_billing_latency_seconds_count {latency_count}",
            "# HELP voiceforge_billing_backend_info Backend info gauge.",
            "# TYPE voiceforge_billing_backend_info gauge",
            f"voiceforge_billing_backend_info{{backend=\"{backend}\"}} 1",
        ]
        return "\n".join(lines) + "\n"


class QuotaCheckRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)
    calls_requested: int = Field(default=1, ge=1, le=1000)


class UsageIngestRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)
    conversation_id: str = Field(min_length=1, max_length=128)
    api_calls: int = Field(default=1, ge=0, le=1000)
    tokens_in: int = Field(default=0, ge=0, le=5_000_000)
    tokens_out: int = Field(default=0, ge=0, le=5_000_000)
    source: str = Field(default="orchestrator", min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime | None = None


@dataclass(slots=True)
class AppState:
    settings: BillingSettings
    store: BillingStore
    metering: UsageMetering
    invoices: InvoiceService
    webhooks: StripeWebhookHandler
    metrics: ServiceMetrics
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def create_app(settings: BillingSettings | None = None) -> FastAPI:
    resolved_settings = settings or BillingSettings()
    _configure_logging(resolved_settings.log_level)

    store = BillingStore(database_url=resolved_settings.database_url)
    metering = UsageMetering(
        store=store,
        analytics_base_url=resolved_settings.analytics_base_url,
        analytics_timeout_seconds=resolved_settings.analytics_timeout_seconds,
    )
    invoices = InvoiceService(store=store)
    webhooks = StripeWebhookHandler(
        store=store,
        invoices=invoices,
        webhook_secret=resolved_settings.stripe_webhook_secret,
    )
    metrics = ServiceMetrics()
    state = AppState(
        settings=resolved_settings,
        store=store,
        metering=metering,
        invoices=invoices,
        webhooks=webhooks,
        metrics=metrics,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store.connect()
        metering.connect()
        if resolved_settings.stripe_api_key:
            try:
                import stripe

                stripe.api_key = resolved_settings.stripe_api_key
            except Exception:
                _log_event("billing_stripe_init_failed")
        _log_event(
            "billing_service_started",
            backend=store.backend,
            service=resolved_settings.service_name,
        )
        try:
            yield
        finally:
            metering.close()
            store.close()
            _log_event("billing_service_stopped", service=resolved_settings.service_name)

    app = FastAPI(
        title="VoiceForge Billing",
        version="0.1.0",
        description="Subscription, usage metering, invoicing, and Stripe webhook service",
        lifespan=lifespan,
    )
    app.state.container = state
    app.state.billing_store = store
    app.state.billing_metering = metering
    app.state.billing_invoices = invoices
    app.state.admin_token = resolved_settings.admin_token

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready(request: Request) -> dict[str, Any]:
        container: AppState = request.app.state.container
        return {
            "status": "ready",
            "backend": container.store.backend,
            "service": container.settings.service_name,
        }

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics_endpoint(request: Request) -> str:
        container: AppState = request.app.state.container
        return container.metrics.render(backend=container.store.backend)

    @app.post("/v1/quota/check")
    async def quota_check(payload: QuotaCheckRequest, request: Request) -> dict[str, Any]:
        container: AppState = request.app.state.container
        started = time.perf_counter()
        try:
            result = container.store.check_and_consume_quota(
                customer_id=payload.customer_id,
                calls_requested=payload.calls_requested,
            )
            container.metrics.observe(
                success=True,
                latency_seconds=time.perf_counter() - started,
                quota_denied=not result.allowed,
            )
            return result.as_dict()
        except Exception as exc:
            container.metrics.observe(success=False, latency_seconds=time.perf_counter() - started)
            raise HTTPException(status_code=502, detail=f"quota check failed: {exc}") from exc

    @app.post("/v1/metering/ingest")
    async def ingest_usage(payload: UsageIngestRequest, request: Request) -> dict[str, Any]:
        container: AppState = request.app.state.container
        started = time.perf_counter()
        try:
            result = container.metering.ingest(
                customer_id=payload.customer_id,
                conversation_id=payload.conversation_id,
                api_calls=payload.api_calls,
                tokens_in=payload.tokens_in,
                tokens_out=payload.tokens_out,
                source=payload.source,
                metadata=payload.metadata,
                occurred_at=payload.occurred_at,
            )
            container.metrics.observe(success=True, latency_seconds=time.perf_counter() - started)
            return {"ok": True, **result}
        except Exception as exc:
            container.metrics.observe(success=False, latency_seconds=time.perf_counter() - started)
            raise HTTPException(status_code=502, detail=f"usage ingest failed: {exc}") from exc

    @app.post("/v1/metering/sync")
    async def sync_recent_analytics(request: Request, limit: int = 100) -> dict[str, Any]:
        container: AppState = request.app.state.container
        started = time.perf_counter()
        try:
            result = container.metering.sync_recent_from_analytics(limit=limit)
            container.metrics.observe(success=True, latency_seconds=time.perf_counter() - started)
            return {"ok": True, **result}
        except Exception as exc:
            container.metrics.observe(success=False, latency_seconds=time.perf_counter() - started)
            raise HTTPException(status_code=502, detail=f"analytics sync failed: {exc}") from exc

    @app.post("/v1/webhooks/stripe")
    async def stripe_webhook(
        request: Request,
        stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
    ) -> dict[str, Any]:
        container: AppState = request.app.state.container
        started = time.perf_counter()
        body = await request.body()
        try:
            event = container.webhooks.parse_event(body=body, signature=stripe_signature)
            result = container.webhooks.handle_event(event)
            container.metrics.observe(success=True, latency_seconds=time.perf_counter() - started)
            return result
        except ValueError as exc:
            container.metrics.observe(success=False, latency_seconds=time.perf_counter() - started)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            container.metrics.observe(success=False, latency_seconds=time.perf_counter() - started)
            raise HTTPException(status_code=502, detail=f"webhook processing failed: {exc}") from exc

    app.include_router(customer.router)
    app.include_router(admin.router)
    return app


app = create_app()
