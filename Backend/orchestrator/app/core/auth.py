import hashlib
import logging
from collections.abc import Mapping

from fastapi import HTTPException, Request, WebSocket

from app.core.config import APIKeyPolicy
from app.services.api_key_registry import APIKeyRegistry
from app.services.user_auth import AuthenticatedUser, UserAuthService


logger = logging.getLogger("voiceforge.auth")


def _extract_api_key_from_headers(headers: Mapping[str, str]) -> str | None:
    api_key = headers.get("x-api-key")
    if api_key:
        return api_key.strip()

    authorization = headers.get("authorization")
    if authorization and authorization.lower().startswith("bearer "):
        bearer_token = authorization[7:].strip()
        if bearer_token:
            return bearer_token
    return None


def _extract_api_key_id_from_headers(headers: Mapping[str, str]) -> str | None:
    key_id = headers.get("x-api-key-id")
    if key_id:
        return key_id.strip()

    authorization = headers.get("authorization")
    if authorization and authorization.lower().startswith("kid "):
        auth_kid = authorization[4:].strip()
        if auth_kid:
            return auth_kid
    return None


def extract_user_token_from_headers(headers: Mapping[str, str]) -> str | None:
    authorization = headers.get("authorization")
    if authorization and authorization.lower().startswith("bearer "):
        bearer_token = authorization[7:].strip()
        if bearer_token:
            return bearer_token

    user_token = headers.get("x-user-token")
    if user_token:
        normalized = user_token.strip()
        if normalized:
            return normalized

    # Allow SDK/browser clients to reuse x-api-key/query-api_key transport for user bearer tokens.
    api_key_token = headers.get("x-api-key")
    if api_key_token:
        normalized = api_key_token.strip()
        if normalized:
            return normalized
    return None


def extract_user_token_from_websocket(websocket: WebSocket) -> str | None:
    header_token = extract_user_token_from_headers(websocket.headers)
    if header_token:
        return header_token

    query_token = (
        websocket.query_params.get("access_token")
        or websocket.query_params.get("token")
        or websocket.query_params.get("api_key")
    )
    if query_token:
        normalized = query_token.strip()
        if normalized:
            return normalized
    return None


def _extract_api_key_from_websocket(websocket: WebSocket) -> str | None:
    header_key = _extract_api_key_from_headers(websocket.headers)
    if header_key:
        return header_key

    query_key = websocket.query_params.get("api_key")
    if query_key:
        return query_key.strip()
    return None


def _extract_api_key_id_from_websocket(websocket: WebSocket) -> str | None:
    header_key_id = _extract_api_key_id_from_headers(websocket.headers)
    if header_key_id:
        return header_key_id

    query_key_id = websocket.query_params.get("api_key_id") or websocket.query_params.get("kid")
    if query_key_id:
        return query_key_id.strip()
    return None


def _has_scope(scopes: frozenset[str], required_scope: str) -> bool:
    return "*" in scopes or required_scope in scopes


def _key_fingerprint(api_key: str | None) -> str:
    if not api_key:
        return "none"
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:10]


def _validate_key(
    permissions: dict[str, APIKeyPolicy],
    *,
    provided_key: str | None,
    provided_key_id: str | None,
) -> tuple[APIKeyPolicy | None, str | None]:
    if not provided_key:
        return None, "missing_key"

    policy = permissions.get(provided_key)
    if policy is None:
        return None, "unknown_key"

    if provided_key_id:
        if not policy.kid:
            return None, "kid_not_configured"
        if policy.kid != provided_key_id:
            return None, "kid_mismatch"

    return policy, None


def _log_http_auth(
    request: Request,
    *,
    outcome: str,
    reason: str,
    required_scope: str,
    provided_key: str | None,
    provided_key_id: str | None,
    matched_kid: str | None,
) -> None:
    client_host = request.client.host if request.client else "unknown"
    logger.info(
        "auth_http outcome=%s reason=%s scope=%s method=%s path=%s client=%s key_fpr=%s kid=%s matched_kid=%s",
        outcome,
        reason,
        required_scope,
        request.method,
        request.url.path,
        client_host,
        _key_fingerprint(provided_key),
        provided_key_id or "none",
        matched_kid or "none",
    )


def _log_websocket_auth(
    websocket: WebSocket,
    *,
    outcome: str,
    reason: str,
    required_scope: str,
    provided_key: str | None,
    provided_key_id: str | None,
    matched_kid: str | None,
) -> None:
    client_host = websocket.client.host if websocket.client else "unknown"
    logger.info(
        "auth_ws outcome=%s reason=%s scope=%s path=%s client=%s key_fpr=%s kid=%s matched_kid=%s",
        outcome,
        reason,
        required_scope,
        websocket.url.path,
        client_host,
        _key_fingerprint(provided_key),
        provided_key_id or "none",
        matched_kid or "none",
    )


async def enforce_http_api_key(
    request: Request,
    *,
    required_scope: str,
    allow_unconfigured: bool = True,
) -> None:
    permissions: dict[str, APIKeyPolicy] = getattr(
        request.app.state,
        "api_key_permissions",
        {},
    )
    if not permissions:
        if allow_unconfigured:
            return
        _log_http_auth(
            request,
            outcome="deny",
            reason="auth_not_configured",
            required_scope=required_scope,
            provided_key=_extract_api_key_from_headers(request.headers),
            provided_key_id=_extract_api_key_id_from_headers(request.headers),
            matched_kid=None,
        )
        raise HTTPException(status_code=401, detail="Unauthorized")

    provided_key = _extract_api_key_from_headers(request.headers)
    provided_key_id = _extract_api_key_id_from_headers(request.headers)
    policy, reason = _validate_key(
        permissions,
        provided_key=provided_key,
        provided_key_id=provided_key_id,
    )
    if policy is None:
        _log_http_auth(
            request,
            outcome="deny",
            reason=reason or "unauthorized",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=None,
        )
        raise HTTPException(status_code=401, detail="Unauthorized")

    if not _has_scope(policy.scopes, required_scope):
        _log_http_auth(
            request,
            outcome="deny",
            reason="missing_scope",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=policy.kid,
        )
        raise HTTPException(status_code=403, detail="Forbidden")

    registry: APIKeyRegistry | None = getattr(request.app.state, "api_key_registry", None)
    if registry is None:
        _log_http_auth(
            request,
            outcome="deny",
            reason="registry_missing",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=policy.kid,
        )
        raise HTTPException(status_code=401, detail="Unauthorized")

    assert provided_key is not None
    if await registry.is_revoked(api_key=provided_key, policy=policy):
        _log_http_auth(
            request,
            outcome="deny",
            reason="revoked",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=policy.kid,
        )
        raise HTTPException(status_code=401, detail="Unauthorized")

    if await registry.is_expired(api_key=provided_key, policy=policy):
        _log_http_auth(
            request,
            outcome="deny",
            reason="expired",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=policy.kid,
        )
        raise HTTPException(status_code=401, detail="Unauthorized")

    _log_http_auth(
        request,
        outcome="allow",
        reason="authorized",
        required_scope=required_scope,
        provided_key=provided_key,
        provided_key_id=provided_key_id,
        matched_kid=policy.kid,
    )


async def enforce_http_user_token(request: Request, *, token: str) -> AuthenticatedUser:
    auth_service: UserAuthService = request.app.state.user_auth_service
    user = auth_service.verify_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="Unauthorized")
    request.state.auth_user_email = user.email
    return user


async def enforce_http_access(
    request: Request,
    *,
    required_scope: str,
    allow_unconfigured: bool = True,
) -> None:
    if bool(getattr(request.app.state, "user_auth_enabled", False)):
        token = extract_user_token_from_headers(request.headers)
        if token is None:
            raise HTTPException(status_code=401, detail="Unauthorized")
        auth_service = getattr(request.app.state, "user_auth_service", None)
        if auth_service is None:
            raise HTTPException(status_code=401, detail="Unauthorized")
        await enforce_http_user_token(request, token=token)
        return
    await enforce_http_api_key(
        request,
        required_scope=required_scope,
        allow_unconfigured=allow_unconfigured,
    )


async def enforce_websocket_api_key(websocket: WebSocket, *, required_scope: str) -> bool:
    permissions: dict[str, APIKeyPolicy] = websocket.app.state.api_key_permissions
    if not permissions:
        return True

    provided_key = _extract_api_key_from_websocket(websocket)
    provided_key_id = _extract_api_key_id_from_websocket(websocket)
    policy, reason = _validate_key(
        permissions,
        provided_key=provided_key,
        provided_key_id=provided_key_id,
    )
    if policy is None:
        _log_websocket_auth(
            websocket,
            outcome="deny",
            reason=reason or "unauthorized",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=None,
        )
        await websocket.close(code=4401, reason="Unauthorized")
        return False

    if not _has_scope(policy.scopes, required_scope):
        _log_websocket_auth(
            websocket,
            outcome="deny",
            reason="missing_scope",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=policy.kid,
        )
        await websocket.close(code=4403, reason="Forbidden")
        return False

    registry: APIKeyRegistry = websocket.app.state.api_key_registry
    assert provided_key is not None
    if await registry.is_revoked(api_key=provided_key, policy=policy):
        _log_websocket_auth(
            websocket,
            outcome="deny",
            reason="revoked",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=policy.kid,
        )
        await websocket.close(code=4401, reason="Unauthorized")
        return False

    if await registry.is_expired(api_key=provided_key, policy=policy):
        _log_websocket_auth(
            websocket,
            outcome="deny",
            reason="expired",
            required_scope=required_scope,
            provided_key=provided_key,
            provided_key_id=provided_key_id,
            matched_kid=policy.kid,
        )
        await websocket.close(code=4401, reason="Unauthorized")
        return False

    _log_websocket_auth(
        websocket,
        outcome="allow",
        reason="authorized",
        required_scope=required_scope,
        provided_key=provided_key,
        provided_key_id=provided_key_id,
        matched_kid=policy.kid,
    )
    return True


async def enforce_websocket_access(websocket: WebSocket, *, required_scope: str) -> bool:
    if websocket.app.state.user_auth_enabled:
        token = extract_user_token_from_websocket(websocket)
        if token is None:
            await websocket.close(code=4401, reason="Unauthorized")
            return False

        auth_service: UserAuthService = websocket.app.state.user_auth_service
        user = auth_service.verify_token(token)
        if user is None:
            await websocket.close(code=4401, reason="Unauthorized")
            return False

        websocket.state.auth_user_email = user.email
        return True

    return await enforce_websocket_api_key(websocket, required_scope=required_scope)
