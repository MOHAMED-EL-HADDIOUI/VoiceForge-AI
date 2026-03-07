from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.core.auth import enforce_http_access
from app.services.advanced_analytics import DEFAULT_MODEL_PRICES_PER_1K_TOKENS
from app.services.organization_service import OrganizationService
from app.services.sso import SSOService


router = APIRouter(tags=["organizations"])
_ROLE_ORDER = {"viewer": 0, "member": 1, "admin": 2, "owner": 3}
_USAGE_PERIOD_DAYS = {"day": 1, "week": 7, "month": 30}
LOGGER = logging.getLogger("voiceforge.organizations.usage")


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class OrganizationInvitationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    role: str = Field(default="member", min_length=4, max_length=16)


class InvitationAcceptRequest(BaseModel):
    token: str = Field(min_length=8, max_length=255)


class SSOCodeExchangeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=4096)
    redirect_uri: str = Field(min_length=1, max_length=4096)


def _require_orgs_enabled(request: Request) -> OrganizationService:
    if not bool(getattr(request.app.state, "organizations_enabled", False)):
        raise HTTPException(status_code=404, detail="Organizations feature is disabled")
    return request.app.state.organization_service


def _resolve_actor(request: Request) -> str:
    owner = getattr(request.state, "auth_user_email", None)
    if isinstance(owner, str) and owner:
        return owner.strip().lower()

    explicit = request.headers.get("x-user-email", "").strip()
    if explicit:
        return explicit.lower()

    fallback = request.headers.get("x-api-key-id", "").strip()
    if fallback:
        return f"api:{fallback.lower()}"

    raise HTTPException(status_code=401, detail="User identity is required")


def _require_minimum_org_role(
    *,
    org_service: OrganizationService,
    org_id: str,
    actor: str,
    minimum_role: str,
) -> None:
    if not org_service.has_minimum_role(org_id=org_id, user_email=actor, minimum_role=minimum_role):
        raise HTTPException(status_code=403, detail="Forbidden")


def _parse_iso_timestamp(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if not normalized:
        return None
    try:
        parsed = datetime.fromisoformat(normalized.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _estimate_token_count(text: Any) -> int:
    if not isinstance(text, str):
        return 0
    normalized = text.strip()
    if not normalized:
        return 0
    # Lightweight approximation that remains deterministic without model tokenizers.
    return max(1, len(normalized.split()))


def _resolve_model_prices(request: Request) -> dict[str, float]:
    prices: dict[str, float] = dict(DEFAULT_MODEL_PRICES_PER_1K_TOKENS)
    router = getattr(request.app.state, "model_router", None)
    configured = getattr(router, "_model_prices", None)
    if isinstance(configured, dict):
        for model_id, value in configured.items():
            try:
                normalized = float(value)
            except (TypeError, ValueError):
                continue
            if normalized >= 0:
                prices[str(model_id)] = normalized
    return prices


def _estimate_turn_cost(
    *,
    turn: dict[str, Any],
    session: dict[str, Any],
    token_count: int,
    model_prices: dict[str, float],
) -> float:
    if token_count <= 0:
        return 0.0

    turn_role = str(turn.get("role", "")).strip().lower()
    if turn_role != "assistant":
        return 0.0

    model_id = str(turn.get("model_id", "")).strip()
    if not model_id:
        metadata = turn.get("metadata")
        if isinstance(metadata, dict):
            candidate = str(metadata.get("model_id", "")).strip()
            if candidate:
                model_id = candidate
    if not model_id:
        active_models = session.get("active_models")
        if isinstance(active_models, dict):
            candidate = str(active_models.get("conversation", "")).strip()
            if candidate:
                model_id = candidate
    if not model_id:
        model_id = "unknown"

    price_per_1k = model_prices.get(model_id, model_prices.get("unknown", 0.0))
    if price_per_1k <= 0:
        return 0.0
    return (float(token_count) / 1000.0) * float(price_per_1k)


def _resolve_usage_window(
    *,
    generated_at: datetime,
    period: str,
    start: date | None,
    end: date | None,
) -> tuple[str, int, datetime, datetime, datetime]:
    if (start is None) != (end is None):
        raise HTTPException(status_code=422, detail="start and end must be provided together")

    if start is not None and end is not None:
        if end < start:
            raise HTTPException(status_code=422, detail="end must be on or after start")
        if end > generated_at.date():
            raise HTTPException(status_code=422, detail="end cannot be in the future")

        window_days = (end - start).days + 1
        window_start = datetime.combine(start, time.min, tzinfo=UTC)
        window_end_exclusive = datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC)
        window_end = datetime.combine(end, time.max, tzinfo=UTC)
        return ("custom", window_days, window_start, window_end_exclusive, window_end)

    window_days = _USAGE_PERIOD_DAYS.get(period, 1)
    window_start = generated_at - timedelta(days=window_days)
    window_end_exclusive = generated_at + timedelta(microseconds=1)
    return (period, window_days, window_start, window_end_exclusive, generated_at)


@router.post("/organizations")
async def create_organization(payload: OrganizationCreateRequest, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    org_service = _require_orgs_enabled(request)
    actor = _resolve_actor(request)
    try:
        return org_service.create_organization(name=payload.name, created_by=actor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/organizations")
async def list_organizations(request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    org_service = _require_orgs_enabled(request)
    actor = _resolve_actor(request)
    items = org_service.list_user_organizations(user_email=actor)
    return {"count": len(items), "items": items}


@router.get("/organizations/{org_id}/members")
async def list_organization_members(org_id: str, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    org_service = _require_orgs_enabled(request)
    actor = _resolve_actor(request)
    _require_minimum_org_role(org_service=org_service, org_id=org_id, actor=actor, minimum_role="viewer")
    items = org_service.list_members(org_id=org_id)
    return {"count": len(items), "items": items}


@router.get("/organizations/{org_id}/usage")
async def organization_usage_summary(
    org_id: str,
    request: Request,
    period: str = Query(default="day", pattern="^(day|week|month)$"),
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    org_service = _require_orgs_enabled(request)
    actor = _resolve_actor(request)
    _require_minimum_org_role(org_service=org_service, org_id=org_id, actor=actor, minimum_role="admin")

    session_store = request.app.state.session_store
    model_prices = _resolve_model_prices(request)
    generated_at = datetime.now(UTC)
    period_name, window_days, period_start, period_end_exclusive, period_end = _resolve_usage_window(
        generated_at=generated_at,
        period=period,
        start=start,
        end=end,
    )
    start_of_day = generated_at.replace(hour=0, minute=0, second=0, microsecond=0)
    start_of_next_day = start_of_day + timedelta(days=1)
    members = org_service.list_members(org_id=org_id)
    usage: dict[str, dict[str, Any]] = {}
    totals = {
        "calls_period": 0,
        "tokens_in_period": 0,
        "tokens_out_period": 0,
        "tokens_period": 0,
        "cost_usd_period": 0.0,
        "conversations_period": 0,
        "calls_today": 0,
        "tokens_today": 0,
        "conversations_total": 0,
    }

    for member in members:
        user_email = str(member.get("user_email", "")).strip().lower()
        role = str(member.get("role", "")).strip().lower() or "viewer"
        if not user_email:
            continue

        calls_period = 0
        tokens_in_period = 0
        tokens_out_period = 0
        cost_usd_period = 0.0
        conversations_period = 0
        calls_today = 0
        tokens_today = 0
        conversations_total = 0
        last_activity_at: datetime | None = None

        try:
            sessions = await session_store.export_owner_data(owner=user_email, limit=5000)
        except Exception as exc:
            LOGGER.warning("organization_usage_export_failed org_id=%s user=%s error=%s", org_id, user_email, exc)
            sessions = []

        for session in sessions:
            if str(session.get("org_id", "")).strip() != org_id:
                continue
            conversations_total += 1
            session_has_period_activity = False

            updated_at = _parse_iso_timestamp(session.get("updated_at"))
            if updated_at is not None and (last_activity_at is None or updated_at > last_activity_at):
                last_activity_at = updated_at

            turns = session.get("turns")
            if not isinstance(turns, list):
                continue

            for turn in turns:
                if not isinstance(turn, dict):
                    continue
                turn_timestamp = _parse_iso_timestamp(turn.get("timestamp"))
                if turn_timestamp is None:
                    continue
                token_count = _estimate_token_count(turn.get("text"))
                turn_role = str(turn.get("role", "")).strip().lower()

                if start_of_day <= turn_timestamp < start_of_next_day:
                    if turn_role == "user":
                        calls_today += 1
                    tokens_today += token_count

                if period_start <= turn_timestamp < period_end_exclusive:
                    session_has_period_activity = True
                    if turn_role == "user":
                        calls_period += 1
                        tokens_in_period += token_count
                    elif turn_role == "assistant":
                        tokens_out_period += token_count
                        cost_usd_period += _estimate_turn_cost(
                            turn=turn,
                            session=session,
                            token_count=token_count,
                            model_prices=model_prices,
                        )

            if session_has_period_activity:
                conversations_period += 1

        tokens_period = tokens_in_period + tokens_out_period

        usage[user_email] = {
            "role": role,
            "calls_period": calls_period,
            "tokens_in_period": tokens_in_period,
            "tokens_out_period": tokens_out_period,
            "tokens_period": tokens_period,
            "cost_usd_period": round(cost_usd_period, 6),
            "conversations_period": conversations_period,
            "calls_today": calls_today,
            "tokens_today": tokens_today,
            "conversations_total": conversations_total,
            "last_activity_at": last_activity_at.isoformat() if last_activity_at is not None else None,
        }
        totals["calls_period"] += calls_period
        totals["tokens_in_period"] += tokens_in_period
        totals["tokens_out_period"] += tokens_out_period
        totals["tokens_period"] += tokens_period
        totals["cost_usd_period"] += cost_usd_period
        totals["conversations_period"] += conversations_period
        totals["calls_today"] += calls_today
        totals["tokens_today"] += tokens_today
        totals["conversations_total"] += conversations_total

    return {
        "org_id": org_id,
        "generated_at": generated_at.isoformat(),
        "period": {
            "name": period_name,
            "window_days": window_days,
            "start": period_start.isoformat(),
            "end": period_end.isoformat(),
        },
        "totals": {
            **totals,
            "cost_usd_period": round(float(totals["cost_usd_period"]), 6),
        },
        "members": usage,
    }


@router.get("/organizations/{org_id}/audit")
async def list_organization_audit(org_id: str, request: Request, limit: int = 200) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    org_service = _require_orgs_enabled(request)
    actor = _resolve_actor(request)
    _require_minimum_org_role(org_service=org_service, org_id=org_id, actor=actor, minimum_role="admin")
    items = org_service.list_audit_events(org_id=org_id, limit=max(1, min(limit, 1000)))
    return {"count": len(items), "items": items}


@router.post("/organizations/{org_id}/invitations")
async def issue_invitation(
    org_id: str,
    payload: OrganizationInvitationRequest,
    request: Request,
) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    org_service = _require_orgs_enabled(request)
    actor = _resolve_actor(request)
    _require_minimum_org_role(org_service=org_service, org_id=org_id, actor=actor, minimum_role="admin")
    try:
        invitation = org_service.issue_invitation(
            org_id=org_id,
            email=payload.email,
            role=payload.role,
            invited_by=actor,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "token": invitation.token,
        "org_id": invitation.org_id,
        "email": invitation.email,
        "role": invitation.role,
        "expires_at": invitation.expires_at,
        "status": invitation.status,
    }


@router.post("/organizations/invitations/accept")
async def accept_invitation(payload: InvitationAcceptRequest, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    org_service = _require_orgs_enabled(request)
    actor = _resolve_actor(request)
    try:
        return org_service.accept_invitation(token=payload.token, actor_email=actor)
    except ValueError as exc:
        detail = str(exc)
        status_code = 404 if "not found" in detail else 400
        raise HTTPException(status_code=status_code, detail=detail) from exc


@router.get("/organizations/sso/authorize")
async def sso_authorize(
    request: Request,
    redirect_uri: str = Query(..., min_length=1, max_length=4096),
    state: str = Query(default="voiceforge", min_length=1, max_length=512),
) -> dict[str, str]:
    await enforce_http_access(request, required_scope="read")
    _require_orgs_enabled(request)
    sso_service: SSOService = request.app.state.sso_service
    if not sso_service.enabled:
        raise HTTPException(status_code=404, detail="SSO feature is disabled")
    return {"authorize_url": sso_service.get_authorize_url(redirect_uri=redirect_uri, state=state)}


@router.post("/organizations/sso/callback")
async def sso_callback(payload: SSOCodeExchangeRequest, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    _require_orgs_enabled(request)
    sso_service: SSOService = request.app.state.sso_service
    if not sso_service.enabled:
        raise HTTPException(status_code=404, detail="SSO feature is disabled")
    try:
        token_response = sso_service.exchange_code(code=payload.code, redirect_uri=payload.redirect_uri)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="SSO exchange failed") from exc
    return {
        "ok": True,
        "token_type": token_response.get("token_type"),
        "scope": token_response.get("scope"),
        "expires_in": token_response.get("expires_in"),
    }
