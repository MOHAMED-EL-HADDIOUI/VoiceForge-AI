from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field


router = APIRouter(prefix="/v1/customer", tags=["billing-customer"])


class PortalSessionRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)
    return_url: str | None = None


class PrivacyPreferenceUpdateRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)
    do_not_sell: bool


def _customer_id_from_request(request: Request, explicit: str | None) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    header_customer = request.headers.get("x-customer-id")
    if header_customer and header_customer.strip():
        return header_customer.strip()
    api_key_id = request.headers.get("x-api-key-id")
    if api_key_id and api_key_id.strip():
        return api_key_id.strip()
    raise HTTPException(status_code=422, detail="customer_id is required")


@router.get("/subscription")
async def customer_subscription(request: Request, customer_id: str | None = None) -> dict[str, Any]:
    store = request.app.state.billing_store
    resolved_customer_id = _customer_id_from_request(request, customer_id)
    return store.get_subscription(customer_id=resolved_customer_id)


@router.get("/usage")
async def customer_usage(
    request: Request,
    customer_id: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    store = request.app.state.billing_store
    resolved_customer_id = _customer_id_from_request(request, customer_id)
    items = store.list_usage(customer_id=resolved_customer_id, limit=limit)
    return {"count": len(items), "items": items}


@router.get("/invoices")
async def customer_invoices(
    request: Request,
    customer_id: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    store = request.app.state.billing_store
    resolved_customer_id = _customer_id_from_request(request, customer_id)
    items = store.list_invoices(customer_id=resolved_customer_id, limit=limit)
    return {"count": len(items), "items": items}


@router.post("/portal/session")
async def customer_portal_session(payload: PortalSessionRequest, request: Request) -> dict[str, Any]:
    _ = request
    # Placeholder portal URL for managed Stripe customer portal.
    return {
        "ok": True,
        "customer_id": payload.customer_id,
        "url": f"https://billing.voiceforge.ai/portal/{payload.customer_id}",
        "return_url": payload.return_url,
    }


@router.get("/privacy")
async def customer_privacy(request: Request, customer_id: str | None = None) -> dict[str, Any]:
    store = request.app.state.billing_store
    resolved_customer_id = _customer_id_from_request(request, customer_id)
    return store.get_customer_privacy(customer_id=resolved_customer_id)


@router.patch("/privacy")
async def update_customer_privacy(payload: PrivacyPreferenceUpdateRequest, request: Request) -> dict[str, Any]:
    _ = request
    store = request.app.state.billing_store
    return store.set_customer_do_not_sell(
        customer_id=payload.customer_id,
        enabled=payload.do_not_sell,
    )


@router.delete("/data")
async def delete_customer_data(request: Request, customer_id: str | None = None) -> dict[str, Any]:
    store = request.app.state.billing_store
    resolved_customer_id = _customer_id_from_request(request, customer_id)
    deleted = store.delete_customer_data(customer_id=resolved_customer_id)
    return {
        "ok": True,
        "customer_id": resolved_customer_id,
        **deleted,
    }
