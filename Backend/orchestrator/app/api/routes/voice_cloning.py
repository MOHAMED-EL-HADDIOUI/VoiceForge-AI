from __future__ import annotations

import base64
from time import perf_counter
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.auth import enforce_http_access
from app.services.voice_cloning_client import VoiceCloningClient


router = APIRouter(tags=["voice-cloning"])


class VoiceCloneCreateRequest(BaseModel):
    voice_id: str | None = Field(default=None, min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)
    audio_base64: str = Field(min_length=16, max_length=8_000_000)
    language: str = Field(default="en", min_length=2, max_length=16)
    metadata: dict[str, Any] = Field(default_factory=dict)
    conversation_id: str | None = Field(default=None, max_length=128)


class VoiceSynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: float = Field(default=1.0, ge=0.5, le=2.0)
    conversation_id: str | None = Field(default=None, max_length=128)


def _require_voice_cloning_enabled(request: Request) -> VoiceCloningClient:
    client = getattr(request.app.state, "voice_cloning_client", None)
    if not isinstance(client, VoiceCloningClient) or not client.enabled:
        raise HTTPException(status_code=404, detail="Voice cloning feature is disabled")
    return client


def _resolve_org_context(request: Request) -> tuple[str | None, str | None]:
    if not bool(getattr(request.app.state, "organizations_enabled", False)):
        return None, None

    org_id = request.headers.get("x-org-id", "").strip()
    if not org_id:
        raise HTTPException(status_code=400, detail="x-org-id header is required")

    actor = getattr(request.state, "auth_user_email", None)
    if isinstance(actor, str) and actor.strip():
        normalized_actor = actor.strip().lower()
    else:
        fallback = request.headers.get("x-user-email", "").strip().lower()
        if fallback:
            normalized_actor = fallback
        else:
            key_id = request.headers.get("x-api-key-id", "").strip().lower()
            normalized_actor = f"api:{key_id}" if key_id else ""
    if not normalized_actor:
        raise HTTPException(status_code=401, detail="Unauthorized")

    org_service = request.app.state.organization_service
    if not org_service.has_minimum_role(
        org_id=org_id,
        user_email=normalized_actor,
        minimum_role="viewer",
    ):
        raise HTTPException(status_code=403, detail="Forbidden")
    return org_id, normalized_actor


def _resolve_actor(
    request: Request,
    *,
    billing_customer_id: str,
    org_actor: str | None,
) -> str:
    if org_actor:
        return org_actor
    auth_actor = getattr(request.state, "auth_user_email", None)
    if isinstance(auth_actor, str) and auth_actor.strip():
        return auth_actor.strip().lower()
    explicit_actor = request.headers.get("x-user-email", "").strip().lower()
    if explicit_actor:
        return explicit_actor
    key_id = request.headers.get("x-api-key-id", "").strip().lower()
    if key_id:
        return f"api:{key_id}"
    return billing_customer_id


def _voice_org_matches(voice: dict[str, Any], *, required_org_id: str | None) -> bool:
    if required_org_id is None:
        return True
    metadata = voice.get("metadata")
    if not isinstance(metadata, dict):
        return False
    return str(metadata.get("org_id", "")).strip() == required_org_id


@router.post("/voice-cloning/voices/clone")
async def clone_voice(payload: VoiceCloneCreateRequest, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    voice_client = _require_voice_cloning_enabled(request)
    billing_client = request.app.state.billing_client
    analytics_reporter = request.app.state.analytics_reporter

    org_id, org_actor = _resolve_org_context(request)
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(customer_id=billing_customer_id):
        raise HTTPException(status_code=402, detail="Billing account is not active")

    actor = _resolve_actor(
        request,
        billing_customer_id=billing_customer_id,
        org_actor=org_actor,
    )
    voice_id = payload.voice_id or f"voice_{uuid4().hex[:16]}"
    metadata = dict(payload.metadata)
    metadata["org_id"] = org_id or ""
    metadata["owner"] = actor
    started = perf_counter()
    created = await voice_client.clone_voice(
        voice_id=voice_id,
        owner=actor,
        display_name=payload.display_name,
        audio_base64=payload.audio_base64,
        language=payload.language,
        metadata=metadata,
    )
    latency_ms = int((perf_counter() - started) * 1000)
    conversation_id = payload.conversation_id or f"voice-clone-{voice_id}"
    usage_metadata = {
        "route": "voice_cloning.clone",
        "owner": actor,
        "org_id": org_id or "",
        "customer_id": billing_customer_id,
        "voice_id": voice_id,
    }
    await analytics_reporter.report_conversation_metric(
        conversation_id=conversation_id,
        source="voice_clone",
        latency_ms=latency_ms,
        status="ok",
        tokens_in=max(1, len(payload.audio_base64) // 1000),
        tokens_out=1,
        metadata=usage_metadata,
    )
    await billing_client.ingest_usage(
        customer_id=billing_customer_id,
        conversation_id=conversation_id,
        api_calls=1,
        tokens_in=max(1, len(payload.audio_base64) // 1000),
        tokens_out=1,
        source="voice_clone",
        metadata=usage_metadata,
    )
    return {
        "voice_id": str(created.get("voice_id", voice_id)),
        "display_name": str(created.get("display_name", payload.display_name)),
        "language": str(created.get("language", payload.language)),
        "model_id": str(created.get("model_id", "")),
        "embedding_dim": int(created.get("embedding_dim", 0)),
        "created_at": str(created.get("created_at", "")),
        "fallback": bool(created.get("fallback", False)),
        "latency_ms": latency_ms,
    }


@router.get("/voice-cloning/voices")
async def list_cloned_voices(request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    voice_client = _require_voice_cloning_enabled(request)
    billing_client = request.app.state.billing_client
    org_id, org_actor = _resolve_org_context(request)
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(customer_id=billing_customer_id):
        raise HTTPException(status_code=402, detail="Billing account is not active")
    actor = _resolve_actor(
        request,
        billing_customer_id=billing_customer_id,
        org_actor=org_actor,
    )
    items = await voice_client.list_voices(owner=actor)
    filtered = [
        item
        for item in items
        if _voice_org_matches(item, required_org_id=org_id)
    ]
    return {"count": len(filtered), "items": filtered}


@router.get("/voice-cloning/voices/{voice_id}")
async def get_cloned_voice(voice_id: str, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    voice_client = _require_voice_cloning_enabled(request)
    billing_client = request.app.state.billing_client
    org_id, org_actor = _resolve_org_context(request)
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(customer_id=billing_customer_id):
        raise HTTPException(status_code=402, detail="Billing account is not active")
    actor = _resolve_actor(
        request,
        billing_customer_id=billing_customer_id,
        org_actor=org_actor,
    )
    voice = await voice_client.get_voice(voice_id=voice_id)
    if voice is None:
        raise HTTPException(status_code=404, detail="Voice not found")
    if str(voice.get("owner", "")).strip().lower() != actor:
        raise HTTPException(status_code=404, detail="Voice not found")
    if not _voice_org_matches(voice, required_org_id=org_id):
        raise HTTPException(status_code=404, detail="Voice not found")
    return voice


@router.delete("/voice-cloning/voices/{voice_id}")
async def delete_cloned_voice(voice_id: str, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    voice_client = _require_voice_cloning_enabled(request)
    billing_client = request.app.state.billing_client
    org_id, org_actor = _resolve_org_context(request)
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(customer_id=billing_customer_id):
        raise HTTPException(status_code=402, detail="Billing account is not active")
    actor = _resolve_actor(
        request,
        billing_customer_id=billing_customer_id,
        org_actor=org_actor,
    )
    voice = await voice_client.get_voice(voice_id=voice_id)
    if voice is None:
        raise HTTPException(status_code=404, detail="Voice not found")
    if str(voice.get("owner", "")).strip().lower() != actor:
        raise HTTPException(status_code=404, detail="Voice not found")
    if not _voice_org_matches(voice, required_org_id=org_id):
        raise HTTPException(status_code=404, detail="Voice not found")
    deleted = await voice_client.delete_voice(voice_id=voice_id, owner=actor)
    if not deleted:
        raise HTTPException(status_code=404, detail="Voice not found")
    return {"ok": True, "voice_id": voice_id}


@router.post("/voice-cloning/voices/{voice_id}/synthesize")
async def synthesize_with_cloned_voice(
    voice_id: str,
    payload: VoiceSynthesizeRequest,
    request: Request,
) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    voice_client = _require_voice_cloning_enabled(request)
    billing_client = request.app.state.billing_client
    analytics_reporter = request.app.state.analytics_reporter

    org_id, org_actor = _resolve_org_context(request)
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(customer_id=billing_customer_id):
        raise HTTPException(status_code=402, detail="Billing account is not active")
    actor = _resolve_actor(
        request,
        billing_customer_id=billing_customer_id,
        org_actor=org_actor,
    )

    voice = await voice_client.get_voice(voice_id=voice_id)
    if voice is None:
        raise HTTPException(status_code=404, detail="Voice not found")
    if str(voice.get("owner", "")).strip().lower() != actor:
        raise HTTPException(status_code=404, detail="Voice not found")
    if not _voice_org_matches(voice, required_org_id=org_id):
        raise HTTPException(status_code=404, detail="Voice not found")

    started = perf_counter()
    audio_bytes = await voice_client.synthesize_voice(
        voice_id=voice_id,
        text=payload.text,
        speed=payload.speed,
        pitch=payload.pitch,
    )
    latency_ms = int((perf_counter() - started) * 1000)
    conversation_id = payload.conversation_id or f"voice-synthesize-{voice_id}"
    metadata = {
        "route": "voice_cloning.synthesize",
        "owner": actor,
        "org_id": org_id or "",
        "customer_id": billing_customer_id,
        "voice_id": voice_id,
    }
    await analytics_reporter.report_conversation_metric(
        conversation_id=conversation_id,
        source="voice_synthesize",
        latency_ms=latency_ms,
        status="ok",
        tokens_in=max(1, len(payload.text.split())),
        tokens_out=max(1, len(audio_bytes) // 1024),
        metadata=metadata,
    )
    await billing_client.ingest_usage(
        customer_id=billing_customer_id,
        conversation_id=conversation_id,
        api_calls=1,
        tokens_in=max(1, len(payload.text.split())),
        tokens_out=max(1, len(audio_bytes) // 1024),
        source="voice_synthesize",
        metadata=metadata,
    )
    return {
        "voice_id": voice_id,
        "audio_b64": base64.b64encode(audio_bytes).decode("utf-8"),
        "audio_format": "wav",
        "latency_ms": latency_ms,
        "conversation_id": conversation_id,
    }
