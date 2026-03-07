from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.auth import enforce_http_access
from app.services.voice_assets import VoiceAssetStore


router = APIRouter(tags=["voice-enrollment"])


class VoiceEnrollmentCreateRequest(BaseModel):
    sample_b64: str = Field(min_length=16, max_length=8_000_000)
    content_type: str = Field(default="audio/wav", min_length=3, max_length=128)
    sample_rate_hz: int | None = Field(default=None, ge=8000, le=192000)
    metadata: dict[str, Any] = Field(default_factory=dict)


def _require_voice_enrollment_enabled(request: Request) -> VoiceAssetStore:
    if not bool(getattr(request.app.state, "voice_enrollment_enabled", False)):
        raise HTTPException(status_code=404, detail="Voice enrollment feature is disabled")
    return request.app.state.voice_asset_store


def _resolve_actor(request: Request) -> str:
    actor = getattr(request.state, "auth_user_email", None)
    if isinstance(actor, str) and actor:
        return actor.strip().lower()
    explicit = request.headers.get("x-user-email", "").strip()
    if explicit:
        return explicit.lower()
    fallback = request.headers.get("x-api-key-id", "").strip()
    if fallback:
        return f"api:{fallback.lower()}"
    raise HTTPException(status_code=401, detail="User identity is required")


@router.post("/voice/enrollment")
async def create_voice_enrollment(payload: VoiceEnrollmentCreateRequest, request: Request) -> dict[str, Any]:
    store = _require_voice_enrollment_enabled(request)
    await enforce_http_access(request, required_scope="write")
    actor = _resolve_actor(request)
    try:
        return store.create_enrollment(
            user_id=actor,
            sample_b64=payload.sample_b64,
            content_type=payload.content_type,
            sample_rate_hz=payload.sample_rate_hz,
            metadata=payload.metadata,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/voice/enrollment")
async def list_voice_enrollments(request: Request, limit: int = 100) -> dict[str, Any]:
    store = _require_voice_enrollment_enabled(request)
    await enforce_http_access(request, required_scope="read")
    actor = _resolve_actor(request)
    items = store.list_enrollments(user_id=actor, limit=max(1, min(limit, 1000)))
    return {"count": len(items), "items": items}


@router.delete("/voice/enrollment/{enrollment_id}")
async def delete_voice_enrollment(enrollment_id: str, request: Request) -> dict[str, Any]:
    store = _require_voice_enrollment_enabled(request)
    await enforce_http_access(request, required_scope="write")
    actor = _resolve_actor(request)
    deleted = store.delete_enrollment(enrollment_id=enrollment_id, user_id=actor)
    if not deleted:
        raise HTTPException(status_code=404, detail="Enrollment not found")
    return {"ok": True, "enrollment_id": enrollment_id}
