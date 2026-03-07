from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.auth import enforce_http_access
from app.services.voice_assets import VoiceAssetStore


router = APIRouter(tags=["voice-profiles"])


class VoiceProfileCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    enrollment_ids: list[str] = Field(default_factory=list, max_length=32)
    seed_sample_b64: str | None = Field(default=None, max_length=8_000_000)
    is_public: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class VoiceProfileVisibilityRequest(BaseModel):
    is_public: bool


class VoiceProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    is_public: bool | None = None
    metadata: dict[str, Any] | None = None


def _require_voice_profiles_enabled(request: Request) -> VoiceAssetStore:
    if not bool(getattr(request.app.state, "voice_profiles_enabled", False)):
        raise HTTPException(status_code=404, detail="Voice profile feature is disabled")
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


@router.post("/voice/profiles")
async def create_voice_profile(payload: VoiceProfileCreateRequest, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    store = _require_voice_profiles_enabled(request)
    actor = _resolve_actor(request)
    try:
        return store.create_profile(
            user_id=actor,
            name=payload.name,
            enrollment_ids=payload.enrollment_ids,
            seed_sample_b64=payload.seed_sample_b64,
            is_public=payload.is_public,
            metadata=payload.metadata,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/voice/profiles")
async def list_voice_profiles(
    request: Request,
    include_public: bool = True,
    limit: int = 100,
) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    store = _require_voice_profiles_enabled(request)
    actor = _resolve_actor(request)
    items = store.list_profiles(
        requester_user_id=actor,
        include_public=include_public,
        limit=max(1, min(limit, 1000)),
    )
    return {"count": len(items), "items": items}


@router.get("/voice/profiles/{profile_id}")
async def get_voice_profile(profile_id: str, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    store = _require_voice_profiles_enabled(request)
    actor = _resolve_actor(request)
    profile = store.get_profile(profile_id=profile_id, requester_user_id=actor)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@router.post("/voice/profiles/{profile_id}/visibility")
async def set_voice_profile_visibility(
    profile_id: str,
    payload: VoiceProfileVisibilityRequest,
    request: Request,
) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    store = _require_voice_profiles_enabled(request)
    actor = _resolve_actor(request)
    try:
        return store.set_profile_visibility(profile_id=profile_id, user_id=actor, is_public=payload.is_public)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/voice/marketplace/profiles")
async def list_voice_marketplace(request: Request, limit: int = 100) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    store = _require_voice_profiles_enabled(request)
    actor = _resolve_actor(request)
    items = store.list_profiles(
        requester_user_id=actor,
        include_public=True,
        limit=max(1, min(limit, 1000)),
    )
    public_items = [item for item in items if item["is_public"]]
    return {"count": len(public_items), "items": public_items}



class VoiceProfilePreviewRequest(BaseModel):
    text: str | None = Field(default=None, max_length=500)


@router.post("/voice/profiles/{profile_id}/preview")
async def preview_voice_profile(
    profile_id: str,
    request: Request,
    payload: VoiceProfilePreviewRequest | None = None,
) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    store = _require_voice_profiles_enabled(request)
    actor = _resolve_actor(request)
    profile = store.get_profile(profile_id=profile_id, requester_user_id=actor)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found")

    tts_service = getattr(request.app.state, "tts_service", None)
    if not tts_service:
        raise HTTPException(status_code=503, detail="TTS service unavailable")

    preview_text = "VoiceForge preview: this is a synthesized sample for the selected voice profile."
    if payload and payload.text:
        preview_text = payload.text

    try:
        import base64
        audio_data = await tts_service.generate_single(
            text=preview_text,
            voice_profile_id=profile_id,
            request_id=f"preview-{profile_id}",
        )
        return {
            "ok": True,
            "profile_id": profile_id,
            "preview_text": preview_text,
            "audio_b64": base64.b64encode(audio_data).decode("utf-8"),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Preview generation failed: {str(exc)}")


@router.patch("/voice/profiles/{profile_id}")
async def update_voice_profile(
    profile_id: str,
    payload: VoiceProfileUpdateRequest,
    request: Request,
) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    store = _require_voice_profiles_enabled(request)
    actor = _resolve_actor(request)
    try:
        return store.update_profile(
            profile_id=profile_id,
            user_id=actor,
            name=payload.name,
            is_public=payload.is_public,
            metadata=payload.metadata,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/voice/profiles/{profile_id}")
async def delete_voice_profile(profile_id: str, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    store = _require_voice_profiles_enabled(request)
    actor = _resolve_actor(request)
    success = store.delete_profile(profile_id=profile_id, user_id=actor)
    if not success:
        raise HTTPException(status_code=404, detail="Profile not found or access denied")
    return {"status": "ok", "profile_id": profile_id}
