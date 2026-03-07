from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, Response

from app.core.auth import enforce_http_user_token, extract_user_token_from_headers
from app.schemas.user_auth import (
    UserAuthConfigResponse,
    UserDataDeleteResponse,
    UserDataExportResponse,
    UserAuthLoginRequest,
    UserAuthLoginResponse,
    UserAuthLogoutResponse,
    UserAuthRegisterRequest,
    UserAuthRefreshResponse,
    UserPrivacyPreferencesResponse,
    UserPrivacyPreferencesUpdateRequest,
    UserProfile,
)
from app.services.user_auth import IssuedAuthTokens, UserAuthService


router = APIRouter(tags=["user-auth"])


@router.get("/auth/config", response_model=UserAuthConfigResponse)
async def auth_config(request: Request) -> UserAuthConfigResponse:
    return UserAuthConfigResponse(enabled=bool(request.app.state.user_auth_enabled))


@router.post("/auth/login", response_model=UserAuthLoginResponse)
async def login(
    payload: UserAuthLoginRequest,
    request: Request,
    response: Response,
) -> UserAuthLoginResponse:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    auth_service: UserAuthService = request.app.state.user_auth_service
    user = auth_service.authenticate(email=payload.email, password=payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    tokens = auth_service.issue_tokens(user=user)
    _set_refresh_cookie(request, response, tokens)
    return UserAuthLoginResponse(
        access_token=tokens.access_token,
        expires_at=tokens.access_expires_at,
        refresh_expires_at=tokens.refresh_expires_at,
        user=UserProfile(email=user.email),
    )


@router.post("/auth/register", response_model=UserAuthLoginResponse, status_code=201)
async def register(
    payload: UserAuthRegisterRequest,
    request: Request,
    response: Response,
) -> UserAuthLoginResponse:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    auth_service: UserAuthService = request.app.state.user_auth_service
    try:
        user = auth_service.register_user(email=payload.email, password=payload.password)
    except ValueError as exc:
        detail = str(exc).strip().lower()
        if "exists" in detail:
            raise HTTPException(status_code=409, detail="User already exists") from exc
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    tokens = auth_service.issue_tokens(user=user)
    _set_refresh_cookie(request, response, tokens)
    return UserAuthLoginResponse(
        access_token=tokens.access_token,
        expires_at=tokens.access_expires_at,
        refresh_expires_at=tokens.refresh_expires_at,
        user=UserProfile(email=user.email),
    )


@router.get("/auth/me", response_model=UserProfile)
async def me(request: Request) -> UserProfile:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    token = extract_user_token_from_headers(request.headers)
    if token is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    user = await enforce_http_user_token(request, token=token)
    return UserProfile(email=user.email)


@router.post("/auth/refresh", response_model=UserAuthRefreshResponse)
async def refresh(request: Request, response: Response) -> UserAuthRefreshResponse:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    refresh_cookie_name: str = request.app.state.user_auth_refresh_cookie_name
    refresh_token = request.cookies.get(refresh_cookie_name)
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Unauthorized")

    auth_service: UserAuthService = request.app.state.user_auth_service
    refreshed = auth_service.refresh_tokens(refresh_token=refresh_token)
    if refreshed is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    _set_refresh_cookie(request, response, refreshed)
    verified_user = auth_service.verify_access_token(refreshed.access_token)
    assert verified_user is not None
    return UserAuthRefreshResponse(
        access_token=refreshed.access_token,
        expires_at=refreshed.access_expires_at,
        refresh_expires_at=refreshed.refresh_expires_at,
        user=UserProfile(email=verified_user.email),
    )


@router.post("/auth/logout", response_model=UserAuthLogoutResponse)
async def logout(request: Request, response: Response) -> UserAuthLogoutResponse:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    refresh_cookie_name: str = request.app.state.user_auth_refresh_cookie_name
    refresh_token = request.cookies.get(refresh_cookie_name)
    if refresh_token:
        auth_service: UserAuthService = request.app.state.user_auth_service
        auth_service.revoke_refresh_token(refresh_token=refresh_token)

    response.delete_cookie(refresh_cookie_name, path="/")
    return UserAuthLogoutResponse(ok=True)


@router.get("/auth/export-data", response_model=UserDataExportResponse)
async def export_data(request: Request) -> UserDataExportResponse:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    token = extract_user_token_from_headers(request.headers)
    if token is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    user = await enforce_http_user_token(request, token=token)
    auth_service: UserAuthService = request.app.state.user_auth_service
    profile = auth_service.export_user_profile(email=user.email) or {"email": user.email}
    conversations = await request.app.state.session_store.export_owner_data(owner=user.email, limit=500)
    voice_assets = request.app.state.voice_asset_store.export_owner_data(user_id=user.email, limit=500)
    analytics_records = await request.app.state.analytics_reporter.export_owner_metrics(
        owner=user.email,
        limit=500,
    )
    billing_usage = await request.app.state.billing_client.list_usage(customer_id=user.email, limit=500)
    billing_invoices = await request.app.state.billing_client.list_invoices(customer_id=user.email, limit=200)
    privacy_preferences = auth_service.get_privacy_preferences(email=user.email)
    return UserDataExportResponse(
        user=UserProfile(email=user.email),
        profile=profile,
        conversations=conversations,
        voice_enrollments=voice_assets.get("enrollments", []),
        voice_profiles=voice_assets.get("profiles", []),
        analytics_records=analytics_records,
        billing_usage=billing_usage,
        billing_invoices=billing_invoices,
        privacy_preferences=privacy_preferences,
    )


@router.delete("/auth/delete-data", response_model=UserDataDeleteResponse)
async def delete_data(request: Request, response: Response) -> UserDataDeleteResponse:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    token = extract_user_token_from_headers(request.headers)
    if token is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    user = await enforce_http_user_token(request, token=token)
    auth_service: UserAuthService = request.app.state.user_auth_service
    deleted_conversations = await request.app.state.session_store.delete_owner_data(owner=user.email)
    deleted_voice_assets = request.app.state.voice_asset_store.delete_owner_data(user_id=user.email)
    deleted_analytics_records = await request.app.state.analytics_reporter.delete_owner_metrics(owner=user.email)
    deleted_billing_records = await request.app.state.billing_client.delete_customer_data(customer_id=user.email)
    deleted_user = auth_service.delete_user(email=user.email)

    refresh_cookie_name: str = request.app.state.user_auth_refresh_cookie_name
    refresh_token = request.cookies.get(refresh_cookie_name)
    if refresh_token:
        auth_service.revoke_refresh_token(refresh_token=refresh_token)
    response.delete_cookie(refresh_cookie_name, path="/")

    return UserDataDeleteResponse(
        deleted_user=deleted_user,
        deleted_conversations=deleted_conversations,
        deleted_voice_enrollments=deleted_voice_assets.get("deleted_enrollments", 0),
        deleted_voice_profiles=deleted_voice_assets.get("deleted_profiles", 0),
        deleted_analytics_records=deleted_analytics_records,
        deleted_billing_usage_events=deleted_billing_records.get("deleted_usage_events", 0),
        deleted_billing_invoices=deleted_billing_records.get("deleted_invoices", 0),
        deleted_billing_subscriptions=deleted_billing_records.get("deleted_subscriptions", 0),
        deleted_billing_privacy_preferences=deleted_billing_records.get(
            "deleted_privacy_preferences",
            0,
        ),
    )


@router.get("/auth/privacy", response_model=UserPrivacyPreferencesResponse)
async def get_privacy_preferences(request: Request) -> UserPrivacyPreferencesResponse:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    token = extract_user_token_from_headers(request.headers)
    if token is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    user = await enforce_http_user_token(request, token=token)
    auth_service: UserAuthService = request.app.state.user_auth_service
    preferences = auth_service.get_privacy_preferences(email=user.email)
    conversations = await request.app.state.session_store.export_owner_data(owner=user.email, limit=5000)
    voice_assets = request.app.state.voice_asset_store.export_owner_data(user_id=user.email, limit=5000)
    analytics_records = await request.app.state.analytics_reporter.export_owner_metrics(
        owner=user.email,
        limit=5000,
    )
    billing_usage = await request.app.state.billing_client.list_usage(customer_id=user.email, limit=5000)
    billing_invoices = await request.app.state.billing_client.list_invoices(customer_id=user.email, limit=5000)

    return UserPrivacyPreferencesResponse(
        user=UserProfile(email=user.email),
        do_not_sell=bool(preferences.get("do_not_sell", False)),
        consent_necessary=bool(preferences.get("consent_necessary", True)),
        consent_analytics=bool(preferences.get("consent_analytics", False)),
        consent_marketing=bool(preferences.get("consent_marketing", False)),
        updated_at=datetime.fromisoformat(str(preferences.get("updated_at")).replace("Z", "+00:00")),
        data_inventory={
            "conversations": len(conversations),
            "voice_enrollments": len(voice_assets.get("enrollments", [])),
            "voice_profiles": len(voice_assets.get("profiles", [])),
            "analytics_records": len(analytics_records),
            "billing_usage": len(billing_usage),
            "billing_invoices": len(billing_invoices),
        },
    )


@router.patch("/auth/privacy", response_model=UserPrivacyPreferencesResponse)
async def update_privacy_preferences(
    payload: UserPrivacyPreferencesUpdateRequest,
    request: Request,
) -> UserPrivacyPreferencesResponse:
    if not request.app.state.user_auth_enabled:
        raise HTTPException(status_code=404, detail="User auth is disabled")

    token = extract_user_token_from_headers(request.headers)
    if token is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    user = await enforce_http_user_token(request, token=token)
    auth_service: UserAuthService = request.app.state.user_auth_service
    preferences = auth_service.set_privacy_preferences(
        email=user.email,
        do_not_sell=payload.do_not_sell,
        consent_necessary=payload.consent_necessary,
        consent_analytics=payload.consent_analytics,
        consent_marketing=payload.consent_marketing,
    )
    conversations = await request.app.state.session_store.export_owner_data(owner=user.email, limit=5000)
    voice_assets = request.app.state.voice_asset_store.export_owner_data(user_id=user.email, limit=5000)
    analytics_records = await request.app.state.analytics_reporter.export_owner_metrics(
        owner=user.email,
        limit=5000,
    )
    billing_usage = await request.app.state.billing_client.list_usage(customer_id=user.email, limit=5000)
    billing_invoices = await request.app.state.billing_client.list_invoices(customer_id=user.email, limit=5000)

    return UserPrivacyPreferencesResponse(
        user=UserProfile(email=user.email),
        do_not_sell=bool(preferences.get("do_not_sell", False)),
        consent_necessary=bool(preferences.get("consent_necessary", True)),
        consent_analytics=bool(preferences.get("consent_analytics", False)),
        consent_marketing=bool(preferences.get("consent_marketing", False)),
        updated_at=datetime.fromisoformat(str(preferences.get("updated_at")).replace("Z", "+00:00")),
        data_inventory={
            "conversations": len(conversations),
            "voice_enrollments": len(voice_assets.get("enrollments", [])),
            "voice_profiles": len(voice_assets.get("profiles", [])),
            "analytics_records": len(analytics_records),
            "billing_usage": len(billing_usage),
            "billing_invoices": len(billing_invoices),
        },
    )


def _set_refresh_cookie(
    request: Request,
    response: Response,
    tokens: IssuedAuthTokens,
) -> None:
    cookie_name: str = request.app.state.user_auth_refresh_cookie_name
    cookie_secure: bool = bool(request.app.state.user_auth_cookie_secure)
    max_age_seconds = max(
        1,
        int((tokens.refresh_expires_at - datetime.now(UTC)).total_seconds()),
    )
    response.set_cookie(
        cookie_name,
        tokens.refresh_token,
        httponly=True,
        secure=cookie_secure,
        samesite="lax",
        max_age=max_age_seconds,
        path="/",
    )
