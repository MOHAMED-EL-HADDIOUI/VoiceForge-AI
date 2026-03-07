from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, HttpUrl

from app.core.auth import enforce_http_access
from app.services.webhook_manager import WebhookManager


router = APIRouter(tags=["webhooks"])


class WebhookEndpointCreate(BaseModel):
    url: HttpUrl
    secret: str = Field(min_length=16, max_length=128)
    events: list[str] = Field(min_length=1)
    retry_count: int = Field(default=3, ge=1, le=10)
    timeout_seconds: float = Field(default=10.0, ge=0.1, le=30.0)


def _resolve_owner(request: Request) -> str:
    actor = getattr(request.state, "auth_user_email", None)
    if isinstance(actor, str) and actor.strip():
        return actor.strip().lower()
    key_id = request.headers.get("x-api-key-id", "").strip().lower()
    if key_id:
        return f"kid:{key_id}"
    return "anonymous"


def _resolve_org_id(request: Request) -> str | None:
    if not bool(getattr(request.app.state, "organizations_enabled", False)):
        return None
    org_id = request.headers.get("x-org-id", "").strip()
    if not org_id:
        raise HTTPException(status_code=400, detail="x-org-id header is required")
    return org_id


def _get_manager(request: Request) -> WebhookManager:
    manager = getattr(request.app.state, "webhook_manager", None)
    if manager is None:
        raise HTTPException(status_code=503, detail="Webhook manager is unavailable")
    return manager


@router.post("/webhooks/endpoints")
async def create_webhook_endpoint(
    payload: WebhookEndpointCreate,
    request: Request,
) -> dict[str, object]:
    await enforce_http_access(request, required_scope="write")
    manager = _get_manager(request)
    owner = _resolve_owner(request)
    org_id = _resolve_org_id(request)
    endpoint_id = f"whk_{uuid4().hex}"

    endpoint = await manager.register_endpoint(
        endpoint_id=endpoint_id,
        url=str(payload.url),
        secret=payload.secret,
        events=payload.events,
        owner=owner,
        org_id=org_id,
        retry_count=payload.retry_count,
        timeout_seconds=payload.timeout_seconds,
    )

    return {
        "endpoint_id": endpoint.endpoint_id,
        "url": endpoint.url,
        "events": list(endpoint.events),
        "enabled": endpoint.enabled,
        "retry_count": endpoint.retry_count,
        "timeout_seconds": endpoint.timeout_seconds,
        "org_id": endpoint.org_id,
    }


@router.get("/webhooks/endpoints")
async def list_webhook_endpoints(request: Request) -> dict[str, object]:
    await enforce_http_access(request, required_scope="read")
    manager = _get_manager(request)
    owner = _resolve_owner(request)
    org_id = _resolve_org_id(request)
    endpoints = await manager.list_endpoints(owner=owner, org_id=org_id)
    return {
        "count": len(endpoints),
        "endpoints": [
            {
                "endpoint_id": endpoint.endpoint_id,
                "url": endpoint.url,
                "events": list(endpoint.events),
                "enabled": endpoint.enabled,
                "retry_count": endpoint.retry_count,
                "timeout_seconds": endpoint.timeout_seconds,
                "org_id": endpoint.org_id,
            }
            for endpoint in endpoints
        ],
    }


@router.delete("/webhooks/endpoints/{endpoint_id}")
async def delete_webhook_endpoint(
    endpoint_id: str,
    request: Request,
) -> dict[str, object]:
    await enforce_http_access(request, required_scope="write")
    manager = _get_manager(request)
    owner = _resolve_owner(request)
    org_id = _resolve_org_id(request)
    deleted = await manager.unregister_endpoint(
        endpoint_id=endpoint_id,
        owner=owner,
        org_id=org_id,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Endpoint not found")
    return {"ok": True, "endpoint_id": endpoint_id}
