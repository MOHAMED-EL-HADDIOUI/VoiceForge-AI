from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

from app.core.auth import enforce_http_access


router = APIRouter(tags=["health"])


@router.get("/health")
@router.get("/health/live")
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness(request: Request) -> dict[str, object]:
    session_store = getattr(request.app.state, "session_store", None)
    conversation_inference = getattr(request.app.state, "conversation_inference", None)
    semantic_cache = getattr(request.app.state, "semantic_cache", None)

    if session_store is not None and hasattr(session_store, "redis_ready"):
        redis_ok = await session_store.redis_ready()
        redis_status = "up" if redis_ok else "down"
    else:
        redis_ok = True
        redis_status = "unknown"

    if conversation_inference is not None and hasattr(conversation_inference, "readiness"):
        inference_ok, inference_status = await conversation_inference.readiness()
    else:
        inference_ok = True
        inference_status = "unknown"

    if semantic_cache is not None and hasattr(semantic_cache, "readiness"):
        cache_ok, cache_status = await semantic_cache.readiness()
    else:
        cache_ok = True
        cache_status = "unknown"

    is_ready = redis_ok and inference_ok and cache_ok

    return {
        "status": "ready" if is_ready else "degraded",
        "dependencies": {
            "redis": redis_status,
            "conversation_inference": inference_status,
            "semantic_cache": cache_status,
        },
    }


def _render_metrics(request: Request) -> str:
    semantic_cache = getattr(request.app.state, "semantic_cache", None)
    conversation_inference = getattr(request.app.state, "conversation_inference", None)
    if semantic_cache is None or conversation_inference is None:
        return ""

    cache_metrics = semantic_cache.render_prometheus_metrics()
    inference_metrics = conversation_inference.render_prometheus_metrics()

    return cache_metrics + "\n\n" + inference_metrics


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics(request: Request) -> str:
    await enforce_http_access(
        request,
        required_scope="metrics",
        allow_unconfigured=True,
    )
    return _render_metrics(request)


@router.get("/health/metrics", response_class=PlainTextResponse)
async def health_metrics(request: Request) -> str:
    await enforce_http_access(
        request,
        required_scope="metrics",
        allow_unconfigured=False,
    )
    return _render_metrics(request)
