import hashlib
from datetime import UTC, datetime, timedelta
from time import perf_counter
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.core.auth import enforce_http_access
from app.core.sanitization import (
    ValidationError,
    sanitize_metadata,
    sanitize_text,
    validate_message_content,
)
from app.schemas.conversation import (
    ConversationDeleteResponse,
    ConversationListResponse,
    ConversationSummary,
    ConversationTurnRequest,
    ConversationTurnResponse,
    SelectedModels,
)
from app.services.conversation_inference import ConversationInferenceError
from app.services.webhook_manager import WebhookEvent


router = APIRouter(tags=["conversations"])

REQUEST_ID_REUSE_DETAIL = "request_id already used with a different message"
REQUEST_ID_IN_PROGRESS_DETAIL = "request_id is already in progress"
REQUEST_ID_CONVERSATION_REUSE_DETAIL = (
    "request_id already mapped to a different conversation_id"
)


class ConversationTitleUpdate(BaseModel):
    title: str


def _resolve_org_context(request: Request) -> tuple[str | None, str | None]:
    if not bool(getattr(request.app.state, "organizations_enabled", False)):
        return None, None

    org_id = request.headers.get("x-org-id", "").strip()
    if not org_id:
        raise HTTPException(status_code=400, detail="x-org-id header is required")

    actor = getattr(request.state, "auth_user_email", None)
    if isinstance(actor, str) and actor:
        normalized_actor = actor.strip().lower()
    else:
        fallback = request.headers.get("x-user-email", "").strip()
        if fallback:
            normalized_actor = fallback.lower()
        else:
            api_actor = request.headers.get("x-api-key-id", "").strip()
            normalized_actor = f"api:{api_actor.lower()}" if api_actor else ""
    if not normalized_actor:
        raise HTTPException(
            status_code=401,
            detail="User identity is required for organization-scoped access",
        )

    org_service = request.app.state.organization_service
    if not org_service.has_minimum_role(
        org_id=org_id, user_email=normalized_actor, minimum_role="viewer"
    ):
        raise HTTPException(status_code=403, detail="Forbidden")

    request.state.org_id = org_id
    return org_id, normalized_actor


def _emit_conversation_webhook(
    request: Request,
    *,
    event_type: str,
    owner: str,
    org_id: str | None,
    payload: dict[str, object],
) -> None:
    manager = getattr(request.app.state, "webhook_manager", None)
    if manager is None:
        return
    manager.emit_event(
        event=WebhookEvent(
            event_type=event_type,
            payload=payload,
            timestamp=datetime.now(UTC),
            event_id=f"evt_{uuid4().hex}",
        ),
        owner=owner,
        org_id=org_id,
    )


def _normalize_request_id(raw_request_id: str | None) -> str | None:
    if raw_request_id is None:
        return None
    normalized = raw_request_id.strip()
    return normalized or None


def _idempotency_scope_key(
    *, owner: str | None, customer_id: str, org_id: str | None
) -> str:
    scope_source = f"{org_id or ''}:{owner or customer_id}"
    scope_hash = hashlib.sha256(scope_source.encode("utf-8")).hexdigest()[:24]
    return f"idempotency:{scope_hash}"


def _coerce_selected_models(raw: object) -> dict[str, str] | None:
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


def _resolve_switching_strategy(
    raw: object,
    *,
    fallback: str = "gradual",
) -> str:
    if isinstance(raw, str) and raw in {"immediate", "gradual", "next_turn", "ab_test"}:
        return raw
    return fallback


@router.post("/conversations/turn", response_model=ConversationTurnResponse)
async def conversation_turn(
    payload: ConversationTurnRequest, request: Request
) -> ConversationTurnResponse:
    await enforce_http_access(request, required_scope="write")

    validated_message, violation = validate_message_content(payload.message)
    if violation:
        error_messages = {
            "max_length": "Message exceeds maximum length of 10,000 characters",
            "binary_content": "Message contains binary content. Only text is allowed.",
            "sql_injection": "Message contains potential SQL injection patterns",
            "prompt_injection": "Message contains potential prompt injection patterns",
            "script_injection": "Message contains potential script injection patterns",
        }
        raise HTTPException(
            status_code=422,
            detail=error_messages.get(violation, "Invalid message content"),
        )

    safe_message = sanitize_text(validated_message, max_length=10000)
    if not safe_message:
        raise HTTPException(status_code=422, detail="Message cannot be empty")
    safe_metadata = sanitize_metadata(payload.metadata)
    started = perf_counter()
    traceparent = request.headers.get("traceparent", "").strip() or None

    model_router = request.app.state.model_router
    conversation_inference = request.app.state.conversation_inference
    session_store = request.app.state.session_store
    semantic_cache = request.app.state.semantic_cache
    analytics_reporter = request.app.state.analytics_reporter
    billing_client = request.app.state.billing_client

    org_id, org_actor = _resolve_org_context(request)
    owner = org_actor or getattr(request.state, "auth_user_email", None)
    billing_customer_id = getattr(
        request.state,
        "billing_customer_id",
        billing_client.resolve_customer_id_from_request(request),
    )
    request_id = _normalize_request_id(
        payload.request_id or request.headers.get("x-request-id")
    )
    inference_request_id = request_id or f"req-{uuid4().hex}"
    idempotency_scope = _idempotency_scope_key(
        owner=owner,
        customer_id=billing_customer_id,
        org_id=org_id,
    )
    conversation_id = payload.conversation_id
    if request_id:
        scoped_record = await session_store.get_request_record(
            idempotency_scope, request_id
        )
        mapped_conversation_id = (
            scoped_record.get("conversation_id")
            if isinstance(scoped_record, dict)
            else None
        )
        if (
            conversation_id
            and isinstance(mapped_conversation_id, str)
            and mapped_conversation_id
            and mapped_conversation_id != conversation_id
        ):
            raise HTTPException(
                status_code=409,
                detail=REQUEST_ID_CONVERSATION_REUSE_DETAIL,
            )
        if (
            not conversation_id
            and isinstance(mapped_conversation_id, str)
            and mapped_conversation_id
        ):
            conversation_id = mapped_conversation_id
    if not conversation_id:
        conversation_id = str(uuid4())
    if request_id:
        await session_store.set_request_record(
            idempotency_scope,
            request_id,
            {
                "conversation_id": conversation_id,
                "owner": owner or "",
                "org_id": org_id or "",
                "customer_id": billing_customer_id,
            },
        )

    webhook_owner = owner or f"billing:{billing_customer_id}"
    compliance_metadata = {
        "route": "conversations.turn",
        "owner": owner or "",
        "org_id": org_id or "",
        "customer_id": billing_customer_id,
        **safe_metadata,
    }
    if not await billing_client.check_subscription_status(
        customer_id=billing_customer_id
    ):
        raise HTTPException(status_code=402, detail="Billing account is not active")

    selection = model_router.select_models(
        payload.preferred_models,
        payload.switching_strategy,
        user_id=owner,
    )
    session = await session_store.get_or_create(
        conversation_id,
        default_models=selection.as_dict(),
        owner=owner,
        org_id=org_id,
    )
    if org_id and not await session_store.ensure_org(conversation_id, org_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    if owner and not await session_store.ensure_owner(conversation_id, owner):
        raise HTTPException(status_code=403, detail="Forbidden")

    if request_id:
        cached_request = await session_store.get_request_record(
            conversation_id, request_id
        )
        if cached_request is not None:
            cached_message = cached_request.get("message")
            if isinstance(cached_message, str) and cached_message != safe_message:
                raise HTTPException(status_code=409, detail=REQUEST_ID_REUSE_DETAIL)

            cached_status = str(cached_request.get("status", "")).lower()
            if cached_status == "in_progress":
                raise HTTPException(
                    status_code=409, detail=REQUEST_ID_IN_PROGRESS_DETAIL
                )

            if cached_status == "completed":
                cached_response = cached_request.get("response_text")
                if isinstance(cached_response, str) and cached_response:
                    cached_models = _coerce_selected_models(
                        cached_request.get("selected_models")
                    )
                    cached_strategy = _resolve_switching_strategy(
                        cached_request.get("switching_strategy"),
                        fallback=payload.switching_strategy,
                    )
                    if cached_models is None:
                        cached_models = selection.as_dict()
                        cached_strategy = selection.switching_strategy

                    replay_latency = int(cached_request.get("latency_ms") or 0)
                    replay_trace = str(
                        cached_request.get("trace_id") or f"trace-{uuid4()}"
                    )
                    await analytics_reporter.report_conversation_metric(
                        conversation_id=conversation_id,
                        source="rest_replay",
                        latency_ms=replay_latency,
                        status="ok",
                        trace_id=replay_trace,
                        tokens_in=max(1, len(safe_message.split())),
                        tokens_out=max(1, len(cached_response.split())),
                        metadata={
                            **compliance_metadata,
                            "request_id": request_id,
                            "replayed": True,
                        },
                    )
                    _emit_conversation_webhook(
                        request,
                        event_type="conversation.turn.replayed",
                        owner=webhook_owner,
                        org_id=org_id,
                        payload={
                            "conversation_id": conversation_id,
                            "request_id": request_id,
                            "source": "rest_replay",
                            "selected_models": cached_models,
                            "latency_ms": replay_latency,
                            "trace_id": replay_trace,
                            "replayed": True,
                        },
                    )
                    return ConversationTurnResponse(
                        conversation_id=conversation_id,
                        selected_models=SelectedModels(
                            conversation=cached_models["conversation"],
                            asr=cached_models["asr"],
                            tts=cached_models["tts"],
                            switching_strategy=cached_strategy,  # type: ignore[arg-type]
                        ),
                        response_text=cached_response,
                        latency_ms=replay_latency,
                        trace_id=replay_trace,
                    )

    await session_store.set_models(conversation_id, selection.as_dict())
    if request_id:
        await session_store.set_request_record(
            conversation_id,
            request_id,
            {
                "status": "in_progress",
                "message": safe_message,
                "selected_models": selection.as_dict(),
                "switching_strategy": selection.switching_strategy,
            },
        )

    session_turns_raw = session.get("turns", []) if isinstance(session, dict) else []
    session_turns = session_turns_raw if isinstance(session_turns_raw, list) else []
    cache_scope = semantic_cache.build_scope(
        org_id=org_id,
        owner=(owner or billing_customer_id),
    )
    context_fingerprint = semantic_cache.build_context_fingerprint(
        turns=session_turns,
        model_name=selection.conversation,
    )
    cache_hit = await semantic_cache.lookup(
        query_text=safe_message,
        scope=cache_scope,
        model_name=selection.conversation,
        context_fingerprint=context_fingerprint,
    )

    await session_store.append_turn(
        conversation_id,
        role="user",
        text=safe_message,
        metadata={
            "source": "rest",
            "request_id": inference_request_id,
        },
    )
    if cache_hit is not None:
        response_text = cache_hit.response_text
        await session_store.append_turn(
            conversation_id,
            role="assistant",
            text=response_text,
            model_id=selection.conversation,
            model_version=conversation_inference.model_version(selection.conversation),
            generation_config=conversation_inference.generation_config,
            metadata={
                "source": "rest_cache",
                "cache_hit": True,
                "request_id": inference_request_id,
            },
        )
        latency_ms = int((perf_counter() - started) * 1000)
        trace_id = f"trace-{uuid4()}"
        await analytics_reporter.report_conversation_metric(
            conversation_id=conversation_id,
            source="rest_cache",
            latency_ms=latency_ms,
            status="ok",
            trace_id=trace_id,
            tokens_in=max(1, len(safe_message.split())),
            tokens_out=max(1, len(response_text.split())),
            metadata={
                **compliance_metadata,
                "cache_hit": "true",
                "cache_similarity": f"{cache_hit.similarity:.4f}",
            },
        )
        await billing_client.ingest_usage(
            customer_id=billing_customer_id,
            conversation_id=conversation_id,
            api_calls=1,
            tokens_in=max(1, len(safe_message.split())),
            tokens_out=max(1, len(response_text.split())),
            source="rest_cache",
            metadata={**compliance_metadata, "cache_hit": "true"},
        )
        _emit_conversation_webhook(
            request,
            event_type="conversation.turn.completed",
            owner=webhook_owner,
            org_id=org_id,
            payload={
                "conversation_id": conversation_id,
                "request_id": inference_request_id,
                "source": "rest_cache",
                "cache_hit": True,
                "selected_models": selection.as_dict(),
                "latency_ms": latency_ms,
                "trace_id": trace_id,
            },
        )
        if request_id:
            await session_store.set_request_record(
                conversation_id,
                request_id,
                {
                    "status": "completed",
                    "message": safe_message,
                    "response_text": response_text,
                    "selected_models": selection.as_dict(),
                    "switching_strategy": selection.switching_strategy,
                    "latency_ms": latency_ms,
                    "trace_id": trace_id,
                    "source": "rest_cache",
                },
            )
        return ConversationTurnResponse(
            conversation_id=conversation_id,
            selected_models=SelectedModels(
                conversation=selection.conversation,
                asr=selection.asr,
                tts=selection.tts,
                switching_strategy=selection.switching_strategy,
            ),
            response_text=response_text,
            latency_ms=latency_ms,
            trace_id=trace_id,
        )

    try:
        response_text = await conversation_inference.generate_reply(
            user_message=safe_message,
            model_name=selection.conversation,
            conversation_id=conversation_id,
            traceparent=traceparent,
            request_id=inference_request_id,
        )
    except ConversationInferenceError as exc:
        latency_ms = int((perf_counter() - started) * 1000)
        model_router.record_inference_result(
            workload="conversation",
            model_id=selection.conversation,
            latency_ms=latency_ms,
            success=False,
        )
        await analytics_reporter.report_conversation_metric(
            conversation_id=conversation_id,
            source="rest",
            latency_ms=latency_ms,
            status="error",
            tokens_in=max(1, len(safe_message.split())),
            tokens_out=0,
            metadata=compliance_metadata,
        )
        await billing_client.ingest_usage(
            customer_id=billing_customer_id,
            conversation_id=conversation_id,
            api_calls=1,
            tokens_in=max(1, len(safe_message.split())),
            tokens_out=0,
            source="rest_error",
            metadata=compliance_metadata,
        )
        _emit_conversation_webhook(
            request,
            event_type="conversation.turn.failed",
            owner=webhook_owner,
            org_id=org_id,
            payload={
                "conversation_id": conversation_id,
                "request_id": inference_request_id,
                "source": "rest",
                "selected_models": selection.as_dict(),
                "latency_ms": latency_ms,
                "error": "conversation_inference_failed",
            },
        )
        if request_id:
            await session_store.set_request_record(
                conversation_id,
                request_id,
                {
                    "status": "failed",
                    "message": safe_message,
                    "selected_models": selection.as_dict(),
                    "switching_strategy": selection.switching_strategy,
                },
            )
        raise HTTPException(
            status_code=502, detail="Conversation inference failed"
        ) from exc
    await session_store.append_turn(
        conversation_id,
        role="assistant",
        text=response_text,
        model_id=selection.conversation,
        model_version=conversation_inference.model_version(selection.conversation),
        generation_config=conversation_inference.generation_config,
        metadata={
            "source": "rest",
            "request_id": inference_request_id,
        },
    )
    await semantic_cache.store(
        query_text=safe_message,
        response_text=response_text,
        scope=cache_scope,
        model_name=selection.conversation,
        context_fingerprint=context_fingerprint,
        metadata=compliance_metadata,
    )

    latency_ms = int((perf_counter() - started) * 1000)
    model_router.record_inference_result(
        workload="conversation",
        model_id=selection.conversation,
        latency_ms=latency_ms,
        success=True,
    )
    trace_id = f"trace-{uuid4()}"
    await analytics_reporter.report_conversation_metric(
        conversation_id=conversation_id,
        source="rest",
        latency_ms=latency_ms,
        status="ok",
        trace_id=trace_id,
        tokens_in=max(1, len(safe_message.split())),
        tokens_out=max(1, len(response_text.split())),
        metadata=compliance_metadata,
    )
    await billing_client.ingest_usage(
        customer_id=billing_customer_id,
        conversation_id=conversation_id,
        api_calls=1,
        tokens_in=max(1, len(safe_message.split())),
        tokens_out=max(1, len(response_text.split())),
        source="rest",
        metadata=compliance_metadata,
    )
    _emit_conversation_webhook(
        request,
        event_type="conversation.turn.completed",
        owner=webhook_owner,
        org_id=org_id,
        payload={
            "conversation_id": conversation_id,
            "request_id": inference_request_id,
            "source": "rest",
            "cache_hit": False,
            "selected_models": selection.as_dict(),
            "latency_ms": latency_ms,
            "trace_id": trace_id,
        },
    )
    if request_id:
        await session_store.set_request_record(
            conversation_id,
            request_id,
            {
                "status": "completed",
                "message": safe_message,
                "response_text": response_text,
                "selected_models": selection.as_dict(),
                "switching_strategy": selection.switching_strategy,
                "latency_ms": latency_ms,
                "trace_id": trace_id,
                "source": "rest",
            },
        )
    return ConversationTurnResponse(
        conversation_id=conversation_id,
        selected_models=SelectedModels(
            conversation=selection.conversation,
            asr=selection.asr,
            tts=selection.tts,
            switching_strategy=selection.switching_strategy,
        ),
        response_text=response_text,
        latency_ms=latency_ms,
        trace_id=trace_id,
    )


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    request: Request, limit: int = 20
) -> ConversationListResponse:
    await enforce_http_access(request, required_scope="read")
    org_id, org_actor = _resolve_org_context(request)
    billing_client = request.app.state.billing_client
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(
        customer_id=billing_customer_id
    ):
        raise HTTPException(status_code=402, detail="Billing account is not active")
    session_store = request.app.state.session_store
    owner = org_actor or getattr(request.state, "auth_user_email", None)
    rows = await session_store.list_conversations(
        owner=owner,
        org_id=org_id,
        limit=min(max(limit, 1), 100),
    )
    return ConversationListResponse(
        conversations=[
            ConversationSummary(
                conversation_id=row["conversation_id"],
                title=row["title"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]
    )


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, request: Request) -> dict[str, object]:
    await enforce_http_access(request, required_scope="read")
    org_id, org_actor = _resolve_org_context(request)
    billing_client = request.app.state.billing_client
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(
        customer_id=billing_customer_id
    ):
        raise HTTPException(status_code=402, detail="Billing account is not active")
    session_store = request.app.state.session_store
    owner = org_actor or getattr(request.state, "auth_user_email", None)
    if org_id and not await session_store.ensure_org(conversation_id, org_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    if owner and not await session_store.ensure_owner(conversation_id, owner):
        raise HTTPException(status_code=404, detail="Conversation not found")
    session = await session_store.get(conversation_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return session


@router.delete(
    "/conversations/{conversation_id}", response_model=ConversationDeleteResponse
)
async def delete_conversation(
    conversation_id: str, request: Request
) -> ConversationDeleteResponse:
    await enforce_http_access(request, required_scope="write")
    org_id, org_actor = _resolve_org_context(request)
    owner = org_actor or getattr(request.state, "auth_user_email", None)
    session_store = request.app.state.session_store

    if org_id and not await session_store.ensure_org(conversation_id, org_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    if owner and not await session_store.ensure_owner(conversation_id, owner):
        raise HTTPException(status_code=404, detail="Conversation not found")

    deleted = await session_store.delete_conversation(
        conversation_id,
        owner=owner,
        org_id=org_id,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return ConversationDeleteResponse(ok=True, conversation_id=conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=ConversationSummary)
async def update_conversation_title(
    conversation_id: str,
    payload: ConversationTitleUpdate,
    request: Request,
) -> ConversationSummary:
    await enforce_http_access(request, required_scope="write")
    org_id, org_actor = _resolve_org_context(request)
    owner = org_actor or getattr(request.state, "auth_user_email", None)
    session_store = request.app.state.session_store

    if org_id and not await session_store.ensure_org(conversation_id, org_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    if owner and not await session_store.ensure_owner(conversation_id, owner):
        raise HTTPException(status_code=404, detail="Conversation not found")

    safe_title = sanitize_text(payload.title, max_length=80)
    if not safe_title:
        raise HTTPException(status_code=422, detail="Title cannot be empty")

    session = await session_store.update_title(
        conversation_id,
        safe_title,
        owner=owner,
        org_id=org_id,
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return ConversationSummary(
        conversation_id=conversation_id,
        title=session["title"],
        updated_at=session["updated_at"],
    )


class ConversationSearchResponse(BaseModel):
    conversations: list[ConversationSummary]
    query: str
    total: int


@router.get("/conversations/search", response_model=ConversationSearchResponse)
async def search_conversations(
    request: Request,
    q: str,
    limit: int = 20,
) -> ConversationSearchResponse:
    await enforce_http_access(request, required_scope="read")
    org_id, org_actor = _resolve_org_context(request)
    owner = org_actor or getattr(request.state, "auth_user_email", None)
    session_store = request.app.state.session_store

    safe_query = sanitize_text(q, max_length=200)
    if not safe_query:
        raise HTTPException(status_code=422, detail="Search query cannot be empty")

    results = await session_store.search_conversations(
        safe_query,
        owner=owner,
        org_id=org_id,
        limit=min(max(limit, 1), 100),
    )

    return ConversationSearchResponse(
        conversations=[
            ConversationSummary(
                conversation_id=row["conversation_id"],
                title=row["title"],
                updated_at=row["updated_at"],
            )
            for row in results
        ],
        query=safe_query,
        total=len(results),
    )


class ShareConversationRequest(BaseModel):
    expires_in_hours: int = 24


class ShareConversationResponse(BaseModel):
    share_id: str
    url: str
    expires_at: str


@router.post(
    "/conversations/{conversation_id}/share", response_model=ShareConversationResponse
)
async def share_conversation(
    conversation_id: str,
    payload: ShareConversationRequest,
    request: Request,
) -> ShareConversationResponse:
    await enforce_http_access(request, required_scope="read")
    org_id, org_actor = _resolve_org_context(request)
    owner = org_actor or getattr(request.state, "auth_user_email", None)
    session_store = request.app.state.session_store

    if org_id and not await session_store.ensure_org(conversation_id, org_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    if owner and not await session_store.ensure_owner(conversation_id, owner):
        raise HTTPException(status_code=404, detail="Conversation not found")

    session = await session_store.get(conversation_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    share_id = f"share-{uuid4().hex[:12]}"
    expires_at = datetime.now(UTC) + timedelta(hours=payload.expires_in_hours)

    await session_store.set_share(conversation_id, share_id, expires_at)

    return ShareConversationResponse(
        share_id=share_id,
        url=f"/shared/{share_id}",
        expires_at=expires_at.isoformat(),
    )


@router.get("/shared/{share_id}")
async def get_shared_conversation(
    share_id: str,
    request: Request,
) -> dict[str, object]:
    session_store = request.app.state.session_store

    conversation_id = await session_store.get_share_conversation(share_id)
    if not conversation_id:
        raise HTTPException(status_code=404, detail="Shared conversation not found")

    session = await session_store.get(conversation_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return session
