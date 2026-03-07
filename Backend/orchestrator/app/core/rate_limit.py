from __future__ import annotations

import asyncio
import hashlib
import time
from collections import deque
from dataclasses import dataclass
from uuid import uuid4

from fastapi import Request
from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response


@dataclass(slots=True)
class _Bucket:
    events: deque[float]
    remaining: int = 0
    reset_time: int = 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        *,
        requests: int,
        window_seconds: int,
        backend: str = "memory",
        redis_url: str = "redis://localhost:6379/0",
        redis_prefix: str = "voiceforge:rate-limit",
        per_api_key: bool = True,
    ) -> None:
        super().__init__(app)
        self._limit = requests
        self._window_seconds = window_seconds
        self._backend = backend.strip().lower() or "memory"
        self._redis_url = redis_url
        self._redis_prefix = redis_prefix
        self._per_api_key = per_api_key

        self._buckets: dict[str, _Bucket] = {}
        self._lock = asyncio.Lock()

        self._redis: Redis | None = None
        self._redis_lock = asyncio.Lock()
        self._redis_next_retry_monotonic = 0.0

    async def dispatch(self, request: Request, call_next):
        if self._skip_path(request.url.path):
            return await call_next(request)

        identity = self._identity_for_request(request)
        remaining, reset_time, is_limited = await self._check_rate_limit(identity)

        if is_limited:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Too Many Requests",
                    "window_seconds": self._window_seconds,
                },
                headers={
                    "X-RateLimit-Limit": str(self._limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(reset_time),
                }
            )

        response = await call_next(request)
        if hasattr(response, "headers"):
            response.headers["X-RateLimit-Limit"] = str(self._limit)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(reset_time)

        return response

    @staticmethod
    def _skip_path(path: str) -> bool:
        normalized = (path or "").lower()
        return normalized.startswith("/health")

    def _identity_for_request(self, request: Request) -> str:
        if self._per_api_key:
            key_id = request.headers.get("x-api-key-id", "").strip()
            if key_id:
                return f"kid:{key_id}"

            api_key = request.headers.get("x-api-key", "").strip()
            if api_key:
                return f"key:{hashlib.sha256(api_key.encode('utf-8')).hexdigest()[:16]}"

        client_host = request.client.host if request.client else "unknown"
        return f"ip:{client_host}"

    async def _is_over_limit(self, identity: str) -> bool:
        if self._backend == "memory":
            return await self._is_over_limit_memory(identity)

        if self._backend in {"redis", "auto"}:
            redis_client = await self._get_redis()
            if redis_client is not None:
                try:
                    return await self._is_over_limit_redis(redis_client, identity)
                except Exception:
                    if self._backend == "redis":
                        # Strict redis mode still fails open to avoid hard downtime.
                        return await self._is_over_limit_memory(identity)
            return await self._is_over_limit_memory(identity)

        return await self._is_over_limit_memory(identity)

    async def _check_rate_limit(self, identity: str) -> tuple[int, int, bool]:
        if self._backend == "memory":
            return await self._check_rate_limit_memory(identity)

        if self._backend in {"redis", "auto"}:
            redis_client = await self._get_redis()
            if redis_client is not None:
                try:
                    return await self._check_rate_limit_redis(redis_client, identity)
                except Exception:
                    return await self._check_rate_limit_memory(identity)
            return await self._check_rate_limit_memory(identity)

        return await self._check_rate_limit_memory(identity)

    async def _check_rate_limit_memory(self, identity: str) -> tuple[int, int, bool]:
        now_monotonic = time.monotonic()
        now_epoch = time.time()
        async with self._lock:
            bucket = self._buckets.get(identity)
            if bucket is None:
                bucket = _Bucket(events=deque())
                self._buckets[identity] = bucket

            cutoff = now_monotonic - self._window_seconds
            while bucket.events and bucket.events[0] < cutoff:
                bucket.events.popleft()

            if len(bucket.events) >= self._limit:
                oldest_event = bucket.events[0]
                retry_after_seconds = max(
                    0.0, self._window_seconds - (now_monotonic - oldest_event)
                )
                reset_time = int(now_epoch + retry_after_seconds)
                return 0, reset_time, True

            bucket.events.append(now_monotonic)
            remaining = max(0, self._limit - len(bucket.events))
            if bucket.events:
                oldest_event = bucket.events[0]
                window_remaining = max(
                    0.0, self._window_seconds - (now_monotonic - oldest_event)
                )
            else:
                window_remaining = float(self._window_seconds)
            reset_time = int(now_epoch + window_remaining)
            return remaining, reset_time, False

    async def _check_rate_limit_redis(
        self, redis_client: Redis, identity: str
    ) -> tuple[int, int, bool]:
        now_ms = int(time.time() * 1000)
        cutoff_ms = now_ms - (self._window_seconds * 1000)
        key = f"{self._redis_prefix}:{identity}"
        member = f"{now_ms}:{uuid4().hex}"

        pipeline = redis_client.pipeline(transaction=True)
        pipeline.zremrangebyscore(key, 0, cutoff_ms)
        pipeline.zadd(key, {member: now_ms})
        pipeline.zcard(key)
        pipeline.zrange(key, 0, 0, withscores=True)
        pipeline.expire(key, self._window_seconds + 1)
        _removed, _added, count, oldest_rows, _expiry = await pipeline.execute()

        count_int = int(count)
        if count_int > self._limit:
            oldest_ms = now_ms
            if oldest_rows:
                oldest_ms = int(oldest_rows[0][1])
            retry_after_seconds = max(
                0.0, (oldest_ms + (self._window_seconds * 1000) - now_ms) / 1000.0
            )
            reset_time = int(time.time() + retry_after_seconds)
            return 0, reset_time, True

        remaining = max(0, self._limit - count_int)
        reset_time = int(time.time() + self._window_seconds)
        return remaining, reset_time, False

    async def _is_over_limit_memory(self, identity: str) -> bool:
        now = time.monotonic()
        async with self._lock:
            bucket = self._buckets.get(identity)
            if bucket is None:
                bucket = _Bucket(events=deque())
                self._buckets[identity] = bucket

            cutoff = now - self._window_seconds
            while bucket.events and bucket.events[0] < cutoff:
                bucket.events.popleft()

            if len(bucket.events) >= self._limit:
                return True

            bucket.events.append(now)
            return False

    async def _get_redis(self) -> Redis | None:
        now = time.monotonic()
        if now < self._redis_next_retry_monotonic:
            return self._redis

        if self._redis is not None:
            return self._redis

        async with self._redis_lock:
            if self._redis is not None:
                return self._redis
            if time.monotonic() < self._redis_next_retry_monotonic:
                return None

            try:
                client = Redis.from_url(
                    self._redis_url,
                    decode_responses=True,
                    socket_connect_timeout=0.2,
                    socket_timeout=0.2,
                )
                await asyncio.wait_for(client.ping(), timeout=0.2)
                self._redis = client
            except Exception:
                self._redis = None
                self._redis_next_retry_monotonic = time.monotonic() + 5.0
            return self._redis

    async def _is_over_limit_redis(self, redis_client: Redis, identity: str) -> bool:
        now_ms = int(time.time() * 1000)
        cutoff_ms = now_ms - (self._window_seconds * 1000)
        key = f"{self._redis_prefix}:{identity}"
        member = f"{now_ms}:{uuid4().hex}"

        pipeline = redis_client.pipeline(transaction=True)
        pipeline.zremrangebyscore(key, 0, cutoff_ms)
        pipeline.zadd(key, {member: now_ms})
        pipeline.zcard(key)
        pipeline.expire(key, self._window_seconds + 1)
        _removed, _added, count, _expiry = await pipeline.execute()

        return int(count) > self._limit
