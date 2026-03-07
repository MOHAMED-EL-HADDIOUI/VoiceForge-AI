from __future__ import annotations

from time import perf_counter
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.auth import enforce_http_access
from app.services.translation_client import TranslationClient


router = APIRouter(tags=["translation"])


class DetectLanguageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    conversation_id: str | None = Field(default=None, max_length=128)


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    source_lang: str = Field(min_length=2, max_length=16)
    target_lang: str = Field(min_length=2, max_length=16)
    preserve_formatting: bool = True
    conversation_id: str | None = Field(default=None, max_length=128)


def _require_translation_enabled(request: Request) -> TranslationClient:
    client = getattr(request.app.state, "translation_client", None)
    if not isinstance(client, TranslationClient) or not client.enabled:
        raise HTTPException(status_code=404, detail="Translation feature is disabled")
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


@router.get("/translation/languages")
async def list_languages(request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    _org_id, _org_actor = _resolve_org_context(request)
    translation_client = _require_translation_enabled(request)
    languages = await translation_client.list_languages()
    return {"languages": languages, "count": len(languages)}


@router.post("/translation/detect")
async def detect_language(payload: DetectLanguageRequest, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    translation_client = _require_translation_enabled(request)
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
    started = perf_counter()
    result = await translation_client.detect_language(text=payload.text)
    latency_ms = int((perf_counter() - started) * 1000)
    conversation_id = payload.conversation_id or f"translation-detect-{uuid4().hex}"
    metadata = {
        "route": "translation.detect",
        "owner": actor,
        "org_id": org_id or "",
        "customer_id": billing_customer_id,
    }
    await analytics_reporter.report_conversation_metric(
        conversation_id=conversation_id,
        source="translation_detect",
        latency_ms=latency_ms,
        status="ok",
        tokens_in=max(1, len(payload.text.split())),
        tokens_out=1,
        metadata=metadata,
    )
    await billing_client.ingest_usage(
        customer_id=billing_customer_id,
        conversation_id=conversation_id,
        api_calls=1,
        tokens_in=max(1, len(payload.text.split())),
        tokens_out=1,
        source="translation_detect",
        metadata=metadata,
    )
    return {
        "language": result.get("language", "unknown"),
        "confidence": float(result.get("confidence", 0.0)),
        "latency_ms": latency_ms,
        "conversation_id": conversation_id,
    }


@router.post("/translation/translate")
async def translate_text(payload: TranslateRequest, request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    translation_client = _require_translation_enabled(request)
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
    started = perf_counter()
    result = await translation_client.translate(
        text=payload.text,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
        preserve_formatting=payload.preserve_formatting,
    )
    latency_ms = int((perf_counter() - started) * 1000)
    translated_text = str(result.get("translated_text", payload.text))
    conversation_id = payload.conversation_id or f"translation-{uuid4().hex}"
    metadata = {
        "route": "translation.translate",
        "owner": actor,
        "org_id": org_id or "",
        "customer_id": billing_customer_id,
        "source_lang": payload.source_lang,
        "target_lang": payload.target_lang,
        "cached": str(bool(result.get("cached", False))).lower(),
    }
    await analytics_reporter.report_conversation_metric(
        conversation_id=conversation_id,
        source="translation",
        latency_ms=latency_ms,
        status="ok",
        tokens_in=max(1, len(payload.text.split())),
        tokens_out=max(1, len(translated_text.split())),
        metadata=metadata,
    )
    await billing_client.ingest_usage(
        customer_id=billing_customer_id,
        conversation_id=conversation_id,
        api_calls=1,
        tokens_in=max(1, len(payload.text.split())),
        tokens_out=max(1, len(translated_text.split())),
        source="translation",
        metadata=metadata,
    )
    return {
        "translated_text": translated_text,
        "source_lang": str(result.get("source_lang", payload.source_lang)),
        "target_lang": str(result.get("target_lang", payload.target_lang)),
        "cached": bool(result.get("cached", False)),
        "fallback": bool(result.get("fallback", False)),
        "latency_ms": latency_ms,
        "conversation_id": conversation_id,
    }
