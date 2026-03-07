import logging

from fastapi import APIRouter, HTTPException, Request

from app.core.auth import enforce_http_api_key
from app.schemas.admin import (
    APIKeyCreateRequest,
    APIKeyCreateResponse,
    APIKeyListItem,
    APIKeyListResponse,
    APIKeySelector,
    ExpirationUpdateRequest,
    KeyStateResponse,
)
from app.services.api_key_registry import APIKeyRegistry


router = APIRouter(tags=["admin"])
logger = logging.getLogger("voiceforge.admin.audit")


def _actor_from_request(request: Request) -> str:
    owner = getattr(request.state, "auth_user_email", None)
    if isinstance(owner, str) and owner:
        return f"user:{owner}"
    key_id = request.headers.get("x-api-key-id")
    if key_id:
        return f"kid:{key_id.strip()}"
    return "unknown"


def _log_admin_action(request: Request, *, action: str, identifier: str, result: str) -> None:
    logger.info(
        "admin_audit action=%s actor=%s identifier=%s result=%s path=%s",
        action,
        _actor_from_request(request),
        identifier,
        result,
        request.url.path,
    )


@router.post("/admin/keys/revoke", response_model=KeyStateResponse)
async def revoke_key(payload: APIKeySelector, request: Request) -> KeyStateResponse:
    await enforce_http_api_key(request, required_scope="admin", allow_unconfigured=False)

    registry: APIKeyRegistry = request.app.state.api_key_registry
    identifier = registry.build_identifier(api_key=payload.api_key, key_id=payload.key_id)
    await registry.set_revoked(identifier=identifier, revoked=True)
    _log_admin_action(request, action="keys.revoke", identifier=identifier, result="revoked")
    return KeyStateResponse(identifier=identifier, revoked=True)


@router.post("/admin/keys/create", response_model=APIKeyCreateResponse, status_code=201)
async def create_key(payload: APIKeyCreateRequest, request: Request) -> APIKeyCreateResponse:
    await enforce_http_api_key(request, required_scope="admin", allow_unconfigured=False)

    registry: APIKeyRegistry = request.app.state.api_key_registry
    try:
        api_key, policy = await registry.create_key(
            scopes=payload.scopes,
            key_id=payload.key_id,
            expires_at=payload.expires_at,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    identifier = registry.build_identifier(api_key=api_key, key_id=policy.kid)
    _log_admin_action(request, action="keys.create", identifier=identifier, result="created")
    return APIKeyCreateResponse(
        api_key=api_key,
        key_id=policy.kid,
        scopes=sorted(policy.scopes),
        expires_at=policy.expires_at,
    )


@router.get("/admin/keys", response_model=APIKeyListResponse)
async def list_keys(request: Request) -> APIKeyListResponse:
    await enforce_http_api_key(request, required_scope="admin", allow_unconfigured=False)

    registry: APIKeyRegistry = request.app.state.api_key_registry
    states = await registry.list_key_states()
    _log_admin_action(
        request,
        action="keys.list",
        identifier="all",
        result=f"count:{len(states)}",
    )
    return APIKeyListResponse(
        items=[
            APIKeyListItem(
                identifier=str(item["identifier"]),
                scopes=[str(scope) for scope in item.get("scopes", []) if isinstance(scope, str)],
                key_id=str(item["key_id"]) if item.get("key_id") is not None else None,
                revoked=bool(item.get("revoked", False)),
                expires_at=item.get("expires_at"),
                expired=(bool(item["expired"]) if item.get("expired") is not None else None),
            )
            for item in states
        ]
    )


@router.post("/admin/keys/restore", response_model=KeyStateResponse)
async def restore_key(payload: APIKeySelector, request: Request) -> KeyStateResponse:
    await enforce_http_api_key(request, required_scope="admin", allow_unconfigured=False)

    registry: APIKeyRegistry = request.app.state.api_key_registry
    identifier = registry.build_identifier(api_key=payload.api_key, key_id=payload.key_id)
    await registry.set_revoked(identifier=identifier, revoked=False)
    _log_admin_action(request, action="keys.restore", identifier=identifier, result="restored")
    return KeyStateResponse(identifier=identifier, revoked=False)


@router.post("/admin/keys/expire", response_model=KeyStateResponse)
async def expire_key(payload: ExpirationUpdateRequest, request: Request) -> KeyStateResponse:
    await enforce_http_api_key(request, required_scope="admin", allow_unconfigured=False)

    registry: APIKeyRegistry = request.app.state.api_key_registry
    identifier = registry.build_identifier(api_key=payload.api_key, key_id=payload.key_id)
    await registry.set_expiration(identifier=identifier, expires_at=payload.expires_at)
    _log_admin_action(request, action="keys.expire", identifier=identifier, result="expiration_set")
    return KeyStateResponse(identifier=identifier, expires_at=payload.expires_at)


@router.delete("/admin/keys/expire", response_model=KeyStateResponse)
async def clear_key_expiration(payload: APIKeySelector, request: Request) -> KeyStateResponse:
    await enforce_http_api_key(request, required_scope="admin", allow_unconfigured=False)

    registry: APIKeyRegistry = request.app.state.api_key_registry
    identifier = registry.build_identifier(api_key=payload.api_key, key_id=payload.key_id)
    await registry.set_expiration(identifier=identifier, expires_at=None)
    _log_admin_action(request, action="keys.expire.clear", identifier=identifier, result="expiration_cleared")
    return KeyStateResponse(identifier=identifier, expires_at=None)


@router.post("/admin/keys/state", response_model=KeyStateResponse)
async def key_state(payload: APIKeySelector, request: Request) -> KeyStateResponse:
    await enforce_http_api_key(request, required_scope="admin", allow_unconfigured=False)

    registry: APIKeyRegistry = request.app.state.api_key_registry
    state = await registry.get_effective_state(api_key=payload.api_key, key_id=payload.key_id)
    _log_admin_action(request, action="keys.state", identifier=state["identifier"], result="read")
    return KeyStateResponse(
        identifier=state["identifier"],
        revoked=state["revoked"],
        expires_at=state["expires_at"],
        expired=state["expired"],
    )
