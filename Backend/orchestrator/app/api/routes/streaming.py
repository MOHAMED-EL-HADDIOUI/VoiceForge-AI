import asyncio
import base64
import hashlib
import json
import logging
from time import perf_counter
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis

from app.core.auth import enforce_websocket_access
from app.core.sanitization import sanitize_text
from app.schemas.streaming import StreamInput


router = APIRouter(tags=["streaming"])
logger = logging.getLogger("voiceforge.streaming")

INVALID_PAYLOAD_DETAIL = "Invalid payload"
INVALID_FRAME_DETAIL = "Invalid payload: expected text frame"
INTERNAL_STREAM_ERROR_DETAIL = "Internal stream error"
REQUEST_ID_REUSE_DETAIL = "request_id already used with a different message"

TYPING_CACHE_TTL = 3

WS_MAX_CONNECTIONS_PER_USER = 10
WS_MAX_MESSAGES_PER_MINUTE = 100
WS_RATE_LIMIT_WINDOW = 60


class WebSocketRateLimiter:
    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        max_connections: int = WS_MAX_CONNECTIONS_PER_USER,
        max_messages_per_minute: int = WS_MAX_MESSAGES_PER_MINUTE,
    ):
        self._redis_url = redis_url
        self._max_connections = max_connections
        self._max_messages = max_messages_per_minute
        self._redis: Redis | None = None

    def _reset_redis(self) -> None:
        self._redis = None

    async def _get_redis(self) -> Redis | None:
        if self._redis is not None:
            return self._redis
        try:
            self._redis = Redis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
            )
            await self._redis.ping()
        except Exception:
            self._reset_redis()
        return self._redis

    async def check_connection_limit(self, user_id: str) -> tuple[bool, str]:
        redis_client = await self._get_redis()
        if redis_client is None:
            return True, ""

        try:
            conn_key = f"ws:connections:{user_id}"
            count = await redis_client.incr(conn_key)
            if count == 1:
                await redis_client.expire(conn_key, 60)

            if count > self._max_connections:
                await redis_client.decr(conn_key)
                return False, f"Max connections ({self._max_connections}) reached"
        except Exception:
            self._reset_redis()
            return True, ""

        return True, ""

    async def release_connection(self, user_id: str) -> None:
        redis_client = await self._get_redis()
        if redis_client is None:
            return
        try:
            conn_key = f"ws:connections:{user_id}"
            await redis_client.decr(conn_key)
        except Exception:
            self._reset_redis()

    async def check_message_rate(
        self, connection_id: str, user_id: str
    ) -> tuple[bool, str]:
        redis_client = await self._get_redis()
        if redis_client is None:
            return True, ""

        try:
            msg_key = f"ws:messages:{user_id}:{connection_id}"
            count = await redis_client.get(msg_key)
            if count is None:
                await redis_client.setex(msg_key, WS_RATE_LIMIT_WINDOW, "1")
                return True, ""

            current_count = int(count)
            if current_count >= self._max_messages:
                return False, f"Max messages per minute ({self._max_messages}) exceeded"

            await redis_client.incr(msg_key)
        except Exception:
            self._reset_redis()
            return True, ""
        return True, ""


_websocket_rate_limiter: WebSocketRateLimiter | None = None


def get_ws_rate_limiter() -> WebSocketRateLimiter:
    global _websocket_rate_limiter
    if _websocket_rate_limiter is None:
        redis_url = "redis://localhost:6379/0"
        _websocket_rate_limiter = WebSocketRateLimiter(redis_url=redis_url)
    return _websocket_rate_limiter


def _resolve_org_context(websocket: WebSocket) -> tuple[str | None, str | None]:
    if not bool(getattr(websocket.app.state, "organizations_enabled", False)):
        return None, None

    org_id = websocket.headers.get("x-org-id", "").strip()
    if not org_id:
        raise RuntimeError("x-org-id header is required")

    actor = getattr(websocket.state, "auth_user_email", None)
    if isinstance(actor, str) and actor:
        normalized_actor = actor.strip().lower()
    else:
        explicit = websocket.headers.get("x-user-email", "").strip()
        if explicit:
            normalized_actor = explicit.lower()
        else:
            fallback = websocket.headers.get("x-api-key-id", "").strip()
            normalized_actor = f"api:{fallback.lower()}" if fallback else ""
    if not normalized_actor:
        raise RuntimeError("user identity is required for organization-scoped access")

    org_service = websocket.app.state.organization_service
    if not org_service.has_minimum_role(
        org_id=org_id, user_email=normalized_actor, minimum_role="viewer"
    ):
        raise RuntimeError("forbidden")
    return org_id, normalized_actor


@router.websocket("/stream/{conversation_id}")
async def stream_conversation(websocket: WebSocket, conversation_id: str) -> None:
    await websocket.accept()
    if not await enforce_websocket_access(websocket, required_scope="stream"):
        return

    model_router = websocket.app.state.model_router
    conversation_inference = websocket.app.state.conversation_inference
    session_store = websocket.app.state.session_store
    analytics_reporter = websocket.app.state.analytics_reporter
    billing_client = websocket.app.state.billing_client
    tts_service = getattr(websocket.app.state, "tts_service", None)
    try:
        org_id, org_actor = _resolve_org_context(websocket)
    except RuntimeError as exc:
        reason = str(exc).strip().lower()
        if "forbidden" in reason:
            await websocket.close(code=4403, reason="Forbidden")
            return
        await websocket.close(code=4401, reason=str(exc))
        return
    owner = org_actor or getattr(websocket.state, "auth_user_email", None)
    user_id = owner or f"anon:{websocket.client.host}"

    rate_limiter = get_ws_rate_limiter()
    allowed, reason = await rate_limiter.check_connection_limit(user_id)
    if not allowed:
        await websocket.close(code=1008, reason=reason)
        return

    connection_id = str(uuid4())

    async def cleanup_connection():
        await rate_limiter.release_connection(user_id)

    billing_customer_id = billing_client.resolve_customer_id_from_request(websocket)
    traceparent = websocket.headers.get("traceparent", "").strip() or None
    compliance_metadata = {
        "route": "streaming.stream_conversation",
        "owner": owner or "",
        "org_id": org_id or "",
        "customer_id": billing_customer_id,
    }
    if not await billing_client.check_subscription_status(
        customer_id=billing_customer_id
    ):
        await cleanup_connection()
        await websocket.close(code=4402, reason="Billing account is not active")
        return

    try:
        await session_store.get_or_create(
            conversation_id,
            default_models=model_router.default_models,
            owner=owner,
            org_id=org_id,
        )
        if org_id and not await session_store.ensure_org(conversation_id, org_id):
            await websocket.close(code=4403, reason="Forbidden")
            return
        if owner and not await session_store.ensure_owner(conversation_id, owner):
            await websocket.close(code=4403, reason="Forbidden")
            return
    except Exception:
        logger.exception(
            "stream_session_init_failed conversation_id=%s", conversation_id
        )
        await cleanup_connection()
        await _send_stream_error(websocket, INTERNAL_STREAM_ERROR_DETAIL)
        await _safe_close(websocket, code=1011, reason=INTERNAL_STREAM_ERROR_DETAIL)
        return

    try:
        while True:
            frame = await websocket.receive()
            frame_type = frame.get("type")

            if frame_type == "websocket.disconnect":
                logger.info("stream_disconnected conversation_id=%s", conversation_id)
                await cleanup_connection()
                return

            raw_payload = frame.get("text")
            if raw_payload is None:
                await _send_stream_error(websocket, INVALID_FRAME_DETAIL)
                continue

            msg_allowed, msg_reason = await rate_limiter.check_message_rate(
                connection_id, user_id
            )
            if not msg_allowed:
                await websocket.close(code=1008, reason=msg_reason)
                await cleanup_connection()
                return

            payload = _parse_stream_input(raw_payload)
            if payload is None:
                try:
                    typing_payload = json.loads(raw_payload)
                    if typing_payload.get("type") == "typing":
                        user_id = typing_payload.get("user_id", "anonymous")
                        await session_store.set_typing(conversation_id, user_id)
                        await _broadcast_typing(
                            websocket,
                            conversation_id=conversation_id,
                            user_id=user_id,
                        )
                        continue
                except Exception:
                    pass
                await _send_stream_error(websocket, INVALID_PAYLOAD_DETAIL)
                continue
            safe_message = sanitize_text(payload.message, max_length=4000)
            if not safe_message:
                await _send_stream_error(websocket, INVALID_PAYLOAD_DETAIL)
                continue

            request_id = _normalize_request_id(payload.request_id)
            selection = None
            try:
                quota_decision = await billing_client.check_quota(
                    customer_id=billing_customer_id,
                    calls_requested=1,
                )
                if not quota_decision.allowed:
                    await _send_stream_error(
                        websocket,
                        "Quota exceeded",
                        request_id=request_id,
                    )
                    continue

                if request_id is not None:
                    cached_request = await session_store.get_stream_request(
                        conversation_id, request_id
                    )
                    if cached_request is not None:
                        cached_message = cached_request.get("message")
                        if (
                            isinstance(cached_message, str)
                            and cached_message != safe_message
                        ):
                            await _send_stream_error(
                                websocket,
                                REQUEST_ID_REUSE_DETAIL,
                                request_id=request_id,
                            )
                            continue

                        cached_models = _coerce_selected_models(
                            cached_request.get("selected_models")
                        )
                        if cached_models is not None:
                            cached_status = cached_request.get("status")
                            await session_store.set_models(
                                conversation_id, cached_models
                            )
                            cached_response = cached_request.get("response_text")
                            response_text = (
                                cached_response
                                if isinstance(cached_response, str)
                                else await conversation_inference.generate_reply(
                                    user_message=safe_message,
                                    model_name=cached_models["conversation"],
                                    conversation_id=conversation_id,
                                    traceparent=traceparent,
                                    request_id=request_id,
                                )
                            )

                            await _emit_stream_response(
                                websocket,
                                conversation_id=conversation_id,
                                selected_models=cached_models,
                                response_text=response_text,
                                request_id=request_id,
                                replayed=True,
                                tts_service=tts_service,
                                voice_profile_id=payload.voice_profile_id
                                if payload
                                else None,
                            )
                            await analytics_reporter.report_conversation_metric(
                                conversation_id=conversation_id,
                                source="stream_replay",
                                latency_ms=0,
                                status="ok",
                                tokens_in=max(1, len(safe_message.split())),
                                tokens_out=max(1, len(response_text.split())),
                                metadata={
                                    **compliance_metadata,
                                    "request_id": request_id or "",
                                    "replayed": True,
                                },
                            )
                            await billing_client.ingest_usage(
                                customer_id=billing_customer_id,
                                conversation_id=conversation_id,
                                api_calls=1,
                                tokens_in=max(1, len(safe_message.split())),
                                tokens_out=max(1, len(response_text.split())),
                                source="stream_replay",
                                metadata={
                                    **compliance_metadata,
                                    "request_id": request_id or "",
                                    "replayed": True,
                                },
                            )
                            if cached_status != "completed":
                                await _ensure_assistant_turn(
                                    session_store,
                                    conversation_id=conversation_id,
                                    response_text=response_text,
                                    model_id=cached_models["conversation"],
                                    model_version=conversation_inference.model_version(
                                        cached_models["conversation"]
                                    ),
                                    generation_config=conversation_inference.generation_config,
                                    request_id=request_id,
                                    source="stream_replay",
                                )
                                await session_store.set_stream_request(
                                    conversation_id,
                                    request_id,
                                    {
                                        "status": "completed",
                                        "message": safe_message,
                                        "selected_models": cached_models,
                                        "response_text": response_text,
                                    },
                                )
                            continue

                selection = model_router.select_models(
                    preferred_models=payload.preferred_models,
                    switching_strategy=payload.switching_strategy,
                    user_id=owner,
                )
                selected_models = selection.as_dict()
                await session_store.set_models(conversation_id, selected_models)
                effective_request_id = request_id or f"req-{uuid4().hex}"
                await session_store.append_turn(
                    conversation_id,
                    role="user",
                    text=safe_message,
                    metadata={
                        "source": "stream",
                        "request_id": effective_request_id,
                    },
                )

                inference_started = perf_counter()
                response_text = await conversation_inference.generate_reply(
                    user_message=safe_message,
                    model_name=selection.conversation,
                    conversation_id=conversation_id,
                    traceparent=traceparent,
                    request_id=effective_request_id,
                )
                latency_ms = int((perf_counter() - inference_started) * 1000)
                model_router.record_inference_result(
                    workload="conversation",
                    model_id=selection.conversation,
                    latency_ms=latency_ms,
                    success=True,
                )
                if request_id is not None:
                    await session_store.set_stream_request(
                        conversation_id,
                        request_id,
                        {
                            "status": "in_progress",
                            "message": safe_message,
                            "selected_models": selected_models,
                            "response_text": response_text,
                        },
                    )

                await _emit_stream_response(
                    websocket,
                    conversation_id=conversation_id,
                    selected_models=selected_models,
                    response_text=response_text,
                    request_id=request_id,
                    replayed=False,
                    tts_service=tts_service,
                    voice_profile_id=payload.voice_profile_id if payload else None,
                )
                await _ensure_assistant_turn(
                    session_store,
                    conversation_id=conversation_id,
                    response_text=response_text,
                    model_id=selection.conversation,
                    model_version=conversation_inference.model_version(
                        selection.conversation
                    ),
                    generation_config=conversation_inference.generation_config,
                    request_id=effective_request_id,
                    source="stream",
                )
                if request_id is not None:
                    await session_store.set_stream_request(
                        conversation_id,
                        request_id,
                        {
                            "status": "completed",
                            "message": safe_message,
                            "selected_models": selected_models,
                            "response_text": response_text,
                        },
                    )
                await analytics_reporter.report_conversation_metric(
                    conversation_id=conversation_id,
                    source="stream",
                    latency_ms=latency_ms,
                    status="ok",
                    tokens_in=max(1, len(safe_message.split())),
                    tokens_out=max(1, len(response_text.split())),
                    metadata={
                        **compliance_metadata,
                        "request_id": request_id or "",
                        "replayed": False,
                    },
                )
                await billing_client.ingest_usage(
                    customer_id=billing_customer_id,
                    conversation_id=conversation_id,
                    api_calls=1,
                    tokens_in=max(1, len(safe_message.split())),
                    tokens_out=max(1, len(response_text.split())),
                    source="stream",
                    metadata={
                        **compliance_metadata,
                        "request_id": request_id or "",
                        "replayed": False,
                    },
                )
            except WebSocketDisconnect:
                logger.info("stream_disconnected conversation_id=%s", conversation_id)
                await cleanup_connection()
                return
            except Exception:
                logger.exception(
                    "stream_processing_failed conversation_id=%s", conversation_id
                )
                await cleanup_connection()
                if selection is not None:
                    model_router.record_inference_result(
                        workload="conversation",
                        model_id=selection.conversation,
                        latency_ms=0,
                        success=False,
                    )
                await analytics_reporter.report_conversation_metric(
                    conversation_id=conversation_id,
                    source="stream",
                    latency_ms=0,
                    status="error",
                    tokens_in=max(1, len(safe_message.split()))
                    if payload is not None
                    else 0,
                    tokens_out=0,
                    metadata={
                        **compliance_metadata,
                        "request_id": request_id or "",
                        "replayed": False,
                    },
                )
                await billing_client.ingest_usage(
                    customer_id=billing_customer_id,
                    conversation_id=conversation_id,
                    api_calls=1,
                    tokens_in=max(1, len(safe_message.split()))
                    if payload is not None
                    else 0,
                    tokens_out=0,
                    source="stream_error",
                    metadata={
                        **compliance_metadata,
                        "request_id": request_id or "",
                        "replayed": False,
                    },
                )
                await _send_stream_error(
                    websocket,
                    INTERNAL_STREAM_ERROR_DETAIL,
                    request_id=request_id,
                )
                await _safe_close(
                    websocket, code=1011, reason=INTERNAL_STREAM_ERROR_DETAIL
                )
                await cleanup_connection()
                return
    except WebSocketDisconnect:
        logger.info("stream_disconnected conversation_id=%s", conversation_id)
        await cleanup_connection()
        return


def _parse_stream_input(raw_payload: str) -> StreamInput | None:
    try:
        return StreamInput.model_validate(json.loads(raw_payload))
    except Exception:
        return None


def _normalize_request_id(raw_request_id: str | None) -> str | None:
    if raw_request_id is None:
        return None
    normalized = raw_request_id.strip()
    return normalized or None


def _coerce_selected_models(raw: Any) -> dict[str, str] | None:
    if not isinstance(raw, dict):
        return None
    conversation = raw.get("conversation")
    asr = raw.get("asr")
    tts = raw.get("tts")
    if (
        not isinstance(conversation, str)
        or not isinstance(asr, str)
        or not isinstance(tts, str)
    ):
        return None
    return {
        "conversation": conversation,
        "asr": asr,
        "tts": tts,
    }


async def _emit_stream_response(
    websocket: WebSocket,
    *,
    conversation_id: str,
    selected_models: dict[str, str],
    response_text: str,
    request_id: str | None,
    replayed: bool,
    tts_service: Any = None,
    voice_profile_id: str | None = None,
) -> None:
    start_event: dict[str, object] = {
        "event": "start",
        "conversation_id": conversation_id,
        "selected_models": selected_models,
    }
    if request_id is not None:
        start_event["request_id"] = request_id
        start_event["replayed"] = replayed
    await websocket.send_json(start_event)

    for index, token in enumerate(response_text.split(), start=1):
        chunk_event: dict[str, object] = {
            "event": "chunk",
            "token": f"{token} ",
        }
        if request_id is not None:
            chunk_event["request_id"] = request_id
            chunk_event["index"] = index
        await websocket.send_json(chunk_event)
        await asyncio.sleep(0.02)

    if tts_service and voice_profile_id:
        try:
            async for audio_chunk in tts_service.generate_audio_stream(
                text=response_text,
                voice_profile_id=voice_profile_id,
                request_id=request_id,
            ):
                audio_event: dict[str, object] = {
                    "event": "audio",
                    "chunk": base64.b64encode(audio_chunk).decode("utf-8"),
                }
                if request_id is not None:
                    audio_event["request_id"] = request_id
                await websocket.send_json(audio_event)
        except Exception:
            logger.exception(
                "tts_generation_failed conversation_id=%s", conversation_id
            )

    end_event: dict[str, object] = {
        "event": "end",
        "conversation_id": conversation_id,
    }
    if request_id is not None:
        end_event["request_id"] = request_id
        end_event["replayed"] = replayed
    await websocket.send_json(end_event)


async def _ensure_assistant_turn(
    session_store: Any,
    *,
    conversation_id: str,
    response_text: str,
    model_id: str,
    model_version: str,
    generation_config: dict[str, Any],
    request_id: str | None,
    source: str,
) -> None:
    session = await session_store.get(conversation_id)
    if session is not None:
        turns = session.get("turns")
        if isinstance(turns, list) and turns:
            last_turn = turns[-1]
            if (
                isinstance(last_turn, dict)
                and last_turn.get("role") == "assistant"
                and last_turn.get("text") == response_text
            ):
                return

    await session_store.append_turn(
        conversation_id,
        role="assistant",
        text=response_text,
        model_id=model_id,
        model_version=model_version,
        generation_config=generation_config,
        metadata={
            "source": source,
            "request_id": request_id or "",
        },
    )


async def _send_stream_error(
    websocket: WebSocket,
    detail: str,
    *,
    request_id: str | None = None,
) -> None:
    try:
        payload: dict[str, str] = {"event": "error", "detail": detail}
        if request_id is not None:
            payload["request_id"] = request_id
        await websocket.send_json(payload)
    except Exception:
        return


async def _safe_close(websocket: WebSocket, *, code: int, reason: str) -> None:
    try:
        await websocket.close(code=code, reason=reason)
    except Exception:
        return


async def _broadcast_typing(
    websocket: WebSocket,
    *,
    conversation_id: str,
    user_id: str,
) -> None:
    typing_event: dict[str, object] = {
        "event": "typing",
        "conversation_id": conversation_id,
        "user_id": user_id,
    }
    try:
        await websocket.send_json(typing_event)
    except Exception:
        return
