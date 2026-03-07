from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Query, Request

from app.core.auth import enforce_http_access
from app.services.advanced_analytics import AdvancedAnalyticsService


router = APIRouter(tags=["advanced-analytics"])


def get_analytics_service(request: Request) -> AdvancedAnalyticsService:
    if not hasattr(request.app.state, "advanced_analytics"):
        request.app.state.advanced_analytics = AdvancedAnalyticsService()
    return request.app.state.advanced_analytics


def _resolve_org_id(request: Request) -> str | None:
    if not bool(getattr(request.app.state, "organizations_enabled", False)):
        return None
    org_id = request.headers.get("x-org-id", "").strip()
    return org_id or None


@router.get("/analytics/conversations/{conversation_id}/insights")
async def get_conversation_insights(
    conversation_id: str,
    request: Request,
) -> dict[str, object]:
    await enforce_http_access(request, required_scope="read")
    service = get_analytics_service(request)
    insights = await service.get_conversation_insights(conversation_id)
    return {
        "conversation_id": insights.conversation_id,
        "total_turns": insights.total_turns,
        "avg_response_time_ms": insights.avg_response_time_ms,
        "sentiment_score": insights.sentiment_score,
        "topics": insights.topics,
        "user_satisfaction": insights.user_satisfaction,
        "language": insights.language,
        "duration_seconds": insights.duration_seconds,
    }


@router.get("/analytics/usage")
async def get_usage_analytics(
    request: Request,
    days: int = Query(default=7, ge=1, le=90),
    user_id: str | None = None,
    org_id: str | None = None,
) -> dict[str, object]:
    await enforce_http_access(request, required_scope="read")
    service = get_analytics_service(request)
    end_date = datetime.now(UTC)
    start_date = end_date - timedelta(days=days)
    resolved_org_id = org_id or _resolve_org_id(request)
    analytics = await service.get_usage_analytics(start_date, end_date, user_id, resolved_org_id)
    return {
        "period": {
            "start": analytics.period_start.isoformat(),
            "end": analytics.period_end.isoformat(),
        },
        "total_conversations": analytics.total_conversations,
        "total_turns": analytics.total_turns,
        "total_tokens": analytics.total_tokens,
        "unique_users": analytics.unique_users,
        "avg_conversation_length": analytics.avg_conversation_length,
        "peak_hour": analytics.peak_hour,
        "top_models": analytics.top_models,
    }


@router.get("/analytics/predictions")
async def get_usage_predictions(
    request: Request,
    days_ahead: int = Query(default=7, ge=1, le=30),
) -> dict[str, object]:
    await enforce_http_access(request, required_scope="read")
    service = get_analytics_service(request)
    prediction = await service.predict_usage(days_ahead)
    return prediction


@router.get("/analytics/anomalies")
async def detect_anomalies(
    request: Request,
    metric: str = Query(default="api_calls"),
    window_hours: int = Query(default=24, ge=1, le=168),
) -> dict[str, object]:
    await enforce_http_access(request, required_scope="read")
    service = get_analytics_service(request)
    anomalies = await service.detect_anomalies(metric, window_hours)
    return {"anomalies": anomalies, "count": len(anomalies)}


@router.get("/analytics/costs")
async def get_cost_breakdown(
    request: Request,
    days: int = Query(default=30, ge=1, le=365),
    user_id: str | None = None,
) -> dict[str, object]:
    await enforce_http_access(request, required_scope="read")
    service = get_analytics_service(request)
    end_date = datetime.now(UTC)
    start_date = end_date - timedelta(days=days)
    return await service.get_cost_breakdown(start_date, end_date, user_id)
