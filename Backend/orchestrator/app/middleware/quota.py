from __future__ import annotations

import time
from dataclasses import dataclass

from fastapi import APIRouter, Request
from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.services.billing_client import BillingClient


DEFAULT_DAILY_TOKEN_LIMIT = 1000000
DEFAULT_MONTHLY_TOKEN_LIMIT = 30000000


@dataclass
class TokenBudgetConfig:
    daily_limit: int = DEFAULT_DAILY_TOKEN_LIMIT
    monthly_limit: int = DEFAULT_MONTHLY_TOKEN_LIMIT
    redis_url: str = "redis://localhost:6379/0"


class TokenBudgetManager:
    def __init__(self, config: TokenBudgetConfig | None = None):
        self._config = config or TokenBudgetConfig()
        self._redis: Redis | None = None

    async def _get_redis(self) -> Redis | None:
        if self._redis is not None:
            return self._redis
        try:
            self._redis = Redis.from_url(
                self._config.redis_url,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
            )
            await self._redis.ping()
        except Exception:
            self._redis = None
        return self._redis

    def _daily_key(self, user_id: str) -> str:
        return f"token_budget:daily:{user_id}"

    def _monthly_key(self, user_id: str) -> str:
        return f"token_budget:monthly:{user_id}"

    async def increment_usage(
        self,
        user_id: str,
        tokens: int,
    ) -> dict[str, int]:
        redis_client = await self._get_redis()
        if redis_client is None:
            return {"daily_remaining": -1, "monthly_remaining": -1}

        now = time.time()
        day_start = int(now - (now % 86400))
        month_start = int(now - (now % (86400 * 30)))

        daily_key = self._daily_key(user_id)
        monthly_key = self._monthly_key(user_id)

        pipe = redis_client.pipeline()
        pipe.hincrby(daily_key, "tokens", tokens)
        pipe.hincrby(daily_key, "count", 1)
        pipe.expireat(daily_key, day_start + 86400)
        pipe.hincrby(monthly_key, "tokens", tokens)
        pipe.hincrby(monthly_key, "count", 1)
        pipe.expireat(monthly_key, month_start + 86400 * 30)

        results = await pipe.execute()

        daily_tokens = int(results[0])
        monthly_tokens = int(results[4])

        return {
            "daily_used": daily_tokens,
            "daily_limit": self._config.daily_limit,
            "daily_remaining": max(0, self._config.daily_limit - daily_tokens),
            "monthly_used": monthly_tokens,
            "monthly_limit": self._config.monthly_limit,
            "monthly_remaining": max(0, self._config.monthly_limit - monthly_tokens),
        }

    async def check_budget(
        self,
        user_id: str,
        tokens_requested: int,
    ) -> tuple[bool, dict[str, int]]:
        redis_client = await self._get_redis()
        if redis_client is None:
            return True, {}

        daily_key = self._daily_key(user_id)
        monthly_key = self._monthly_key(user_id)

        daily_tokens = int(await redis_client.hget(daily_key, "tokens") or 0)
        monthly_tokens = int(await redis_client.hget(monthly_key, "tokens") or 0)

        daily_would_exceed = (
            daily_tokens + tokens_requested
        ) > self._config.daily_limit
        monthly_would_exceed = (
            monthly_tokens + tokens_requested
        ) > self._config.monthly_limit

        if daily_would_exceed or monthly_would_exceed:
            return False, {
                "daily_used": daily_tokens,
                "daily_limit": self._config.daily_limit,
                "daily_remaining": max(0, self._config.daily_limit - daily_tokens),
                "monthly_used": monthly_tokens,
                "monthly_limit": self._config.monthly_limit,
                "monthly_remaining": max(
                    0, self._config.monthly_limit - monthly_tokens
                ),
            }

        return True, {}

    async def get_usage(self, user_id: str) -> dict[str, int]:
        redis_client = await self._get_redis()
        if redis_client is None:
            return {}

        daily_key = self._daily_key(user_id)
        monthly_key = self._monthly_key(user_id)

        daily_tokens = int(await redis_client.hget(daily_key, "tokens") or 0)
        daily_count = int(await redis_client.hget(daily_key, "count") or 0)
        monthly_tokens = int(await redis_client.hget(monthly_key, "tokens") or 0)
        monthly_count = int(await redis_client.hget(monthly_key, "count") or 0)

        return {
            "daily_used": daily_tokens,
            "daily_limit": self._config.daily_limit,
            "daily_remaining": max(0, self._config.daily_limit - daily_tokens),
            "daily_calls": daily_count,
            "monthly_used": monthly_tokens,
            "monthly_limit": self._config.monthly_limit,
            "monthly_remaining": max(0, self._config.monthly_limit - monthly_tokens),
            "monthly_calls": monthly_count,
        }


_token_budget_manager: TokenBudgetManager | None = None


def get_token_budget_manager(
    config: TokenBudgetConfig | None = None,
) -> TokenBudgetManager:
    global _token_budget_manager
    if _token_budget_manager is None:
        _token_budget_manager = TokenBudgetManager(config)
    return _token_budget_manager


class QuotaMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        *,
        enforce_paths: tuple[str, ...] = ("/v1/conversations/turn",),
    ) -> None:
        super().__init__(app)
        self._enforce_paths = enforce_paths

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)

        if not self._should_enforce_path(request.url.path):
            return await call_next(request)

        billing_client: BillingClient = request.app.state.billing_client
        customer_id = billing_client.resolve_customer_id_from_request(request)
        request.state.billing_customer_id = customer_id

        status_ok = await billing_client.check_subscription_status(
            customer_id=customer_id
        )
        if not status_ok:
            return JSONResponse(
                status_code=402,
                content={"detail": "Billing account is not active"},
            )

        decision = await billing_client.check_quota(
            customer_id=customer_id, calls_requested=1
        )
        request.state.billing_decision = decision
        if not decision.allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Quota exceeded",
                    "customer_id": decision.customer_id,
                    "tier_id": decision.tier_id,
                    "remaining_calls_today": decision.remaining_calls_today,
                    "reason": decision.reason,
                },
            )

        return await call_next(request)

    def _should_enforce_path(self, path: str) -> bool:
        return any(path.startswith(prefix) for prefix in self._enforce_paths)


class TokenBudgetMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        *,
        enforce_paths: tuple[str, ...] = ("/v1/conversations/turn", "/v1/stream/"),
        token_budget_manager: TokenBudgetManager | None = None,
    ) -> None:
        super().__init__(app)
        self._enforce_paths = enforce_paths
        self._budget_manager = token_budget_manager

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)

        if not self._should_enforce_path(request.url.path):
            return await call_next(request)

        if self._budget_manager is None:
            return await call_next(request)

        billing_client: BillingClient = request.app.state.billing_client
        customer_id = billing_client.resolve_customer_id_from_request(request)

        owner = getattr(request.state, "auth_user_email", None)
        if not owner:
            owner = f"billing:{customer_id}"

        tokens_requested = 1000
        allowed, usage_info = await self._budget_manager.check_budget(
            owner, tokens_requested
        )

        if not allowed:
            retry_after = 86400
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry_after)},
                content={
                    "detail": "Token budget exceeded",
                    "reason": "daily_monthly_limit_exceeded",
                    **usage_info,
                },
            )

        request.state.token_budget_owner = owner
        response = await call_next(request)
        return response

    def _should_enforce_path(self, path: str) -> bool:
        return any(path.startswith(prefix) for prefix in self._enforce_paths)


admin_router = APIRouter(prefix="/admin", tags=["admin"])


@admin_router.get("/users/{user_id}/token-usage")
async def get_user_token_usage(user_id: str) -> dict[str, int]:
    budget_manager = get_token_budget_manager()
    usage = await budget_manager.get_usage(user_id)
    return usage
