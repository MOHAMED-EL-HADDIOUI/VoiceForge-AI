from __future__ import annotations

from datetime import UTC, datetime, timedelta
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.core.auth import enforce_http_access
from app.services.analytics_reporter import AnalyticsReporter

router = APIRouter(tags=["analytics"])
LOGGER = logging.getLogger("voiceforge.api.analytics")


def _require_analytics_reporter(request: Request) -> AnalyticsReporter:
    reporter = getattr(request.app.state, "analytics_reporter", None)
    if not isinstance(reporter, AnalyticsReporter) or not reporter.enabled:
        raise HTTPException(
            status_code=501,
            detail="Analytics service is not enabled or configured.",
        )
    return reporter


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
        return key_id
    return billing_customer_id


def _parse_occurred_at(raw_value: object) -> datetime | None:
    if not isinstance(raw_value, str) or not raw_value.strip():
        return None
    normalized = raw_value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


@router.get("/analytics/summary")
async def get_analytics_summary(request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="read")
    reporter = _require_analytics_reporter(request)
    billing_client = request.app.state.billing_client
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(customer_id=billing_customer_id):
        raise HTTPException(status_code=402, detail="Billing account is not active")

    org_id, org_actor = _resolve_org_context(request)
    actor = _resolve_actor(
        request,
        billing_customer_id=billing_customer_id,
        org_actor=org_actor,
    )

    try:
        metrics = await reporter.export_owner_metrics(owner=actor, limit=5000)
        if org_id:
            scoped: list[dict[str, Any]] = []
            for metric in metrics:
                metadata = metric.get("metadata")
                if not isinstance(metadata, dict):
                    continue
                if str(metadata.get("org_id", "")).strip() == org_id:
                    scoped.append(metric)
            metrics = scoped

        total_messages = len(metrics)
        total_conversations = len(
            {
                str(metric.get("conversation_id")).strip()
                for metric in metrics
                if isinstance(metric.get("conversation_id"), str)
                and str(metric.get("conversation_id")).strip()
            }
        )

        latencies = [
            int(metric["latency_ms"])
            for metric in metrics
            if isinstance(metric.get("latency_ms"), int)
        ]
        avg_response_time = int(sum(latencies) / len(latencies)) if latencies else 0

        now = datetime.now(UTC)
        week_start = now - timedelta(days=7)
        today = now.date()

        messages_today = 0
        conversations_this_week: set[str] = set()
        model_counts: dict[str, int] = {}
        for metric in metrics:
            occurred_at = _parse_occurred_at(metric.get("occurred_at"))
            if occurred_at and occurred_at.date() == today:
                if str(metric.get("status", "")).strip().lower() == "ok":
                    messages_today += 1
            if occurred_at and occurred_at >= week_start:
                conversation_id = metric.get("conversation_id")
                if isinstance(conversation_id, str) and conversation_id.strip():
                    conversations_this_week.add(conversation_id.strip())

            metadata = metric.get("metadata")
            metadata_dict = metadata if isinstance(metadata, dict) else {}
            model = (
                str(
                    metadata_dict.get("model_id")
                    or metadata_dict.get("model")
                    or metadata_dict.get("conversation_model")
                    or metric.get("source")
                    or "unknown"
                )
                .strip()
                .lower()
            )
            model_counts[model] = model_counts.get(model, 0) + 1

        top_models = [
            {"model": model, "count": count}
            for model, count in sorted(
                model_counts.items(),
                key=lambda item: item[1],
                reverse=True,
            )[:5]
        ]

        return {
            "totalConversations": total_conversations,
            "totalMessages": total_messages,
            "avgResponseTime": avg_response_time,
            "messagesToday": messages_today,
            "conversationsThisWeek": len(conversations_this_week),
            "topModels": top_models,
        }
    except HTTPException:
        raise
    except Exception as exc:
        LOGGER.error("failed_to_get_analytics_summary actor=%s reason=%s", actor, exc)
        raise HTTPException(status_code=502, detail="Failed to retrieve analytics.")

@router.delete("/analytics/reset")
async def reset_analytics(request: Request) -> dict[str, Any]:
    await enforce_http_access(request, required_scope="write")
    reporter = _require_analytics_reporter(request)
    billing_client = request.app.state.billing_client
    billing_customer_id = billing_client.resolve_customer_id_from_request(request)
    if not await billing_client.check_subscription_status(customer_id=billing_customer_id):
        raise HTTPException(status_code=402, detail="Billing account is not active")

    _org_id, org_actor = _resolve_org_context(request)
    actor = _resolve_actor(
        request,
        billing_customer_id=billing_customer_id,
        org_actor=org_actor,
    )
    deleted_count = await reporter.delete_owner_metrics(owner=actor)
    return {"status": "ok", "deleted_count": deleted_count}
