from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field


router = APIRouter(prefix="/v1/admin", tags=["billing-admin"])


class SetTierRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)
    tier_id: str = Field(min_length=1, max_length=64)
    status: str = Field(default="active", min_length=1, max_length=32)


class AdjustUsageRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)
    delta_calls: int = Field(ge=-1_000_000, le=1_000_000)


class EnterprisePricingRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)
    monthly_price_usd: float = Field(ge=0, le=1_000_000)
    token_price_per_1k_usd: float = Field(ge=0, le=1000)


class GenerateInvoiceRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)
    period_start: datetime | None = None
    period_end: datetime | None = None


def _enforce_admin_token(request: Request) -> None:
    expected = request.app.state.admin_token
    if not expected:
        return
    provided = request.headers.get("x-admin-token", "").strip()
    if provided != expected:
        raise HTTPException(status_code=403, detail="Forbidden")


@router.post("/subscriptions/set-tier")
async def set_tier(payload: SetTierRequest, request: Request) -> dict[str, Any]:
    _enforce_admin_token(request)
    store = request.app.state.billing_store
    return store.set_subscription_tier(
        customer_id=payload.customer_id,
        tier_id=payload.tier_id,
        status=payload.status,
    )


@router.post("/subscriptions/adjust-usage")
async def adjust_usage(payload: AdjustUsageRequest, request: Request) -> dict[str, Any]:
    _enforce_admin_token(request)
    store = request.app.state.billing_store
    return store.adjust_usage(customer_id=payload.customer_id, delta_calls=payload.delta_calls)


@router.post("/subscriptions/set-enterprise-pricing")
async def set_enterprise_pricing(payload: EnterprisePricingRequest, request: Request) -> dict[str, Any]:
    _enforce_admin_token(request)
    store = request.app.state.billing_store
    return store.set_enterprise_pricing(
        customer_id=payload.customer_id,
        monthly_price_usd=payload.monthly_price_usd,
        token_price_per_1k_usd=payload.token_price_per_1k_usd,
    )


@router.post("/invoices/generate")
async def generate_invoice(payload: GenerateInvoiceRequest, request: Request) -> dict[str, Any]:
    _enforce_admin_token(request)
    invoices = request.app.state.billing_invoices
    if payload.period_start and payload.period_end:
        store = request.app.state.billing_store
        return store.generate_invoice(
            customer_id=payload.customer_id,
            period_start=payload.period_start.astimezone(UTC),
            period_end=payload.period_end.astimezone(UTC),
        )
    return invoices.generate_monthly_invoice(customer_id=payload.customer_id)
