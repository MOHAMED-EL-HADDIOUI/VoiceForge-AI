"""
Advanced Rate Limiting
Per-endpoint rate limiting with multiple strategies
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

LOGGER = logging.getLogger("voiceforge.rate_limiting")


class RateLimitStrategy(str, Enum):
    """Rate limiting strategy"""
    FIXED_WINDOW = "fixed_window"
    SLIDING_WINDOW = "sliding_window"
    TOKEN_BUCKET = "token_bucket"
    LEAKY_BUCKET = "leaky_bucket"


@dataclass
class RateLimitConfig:
    """Rate limit configuration"""
    requests: int  # Number of requests
    window_seconds: float  # Time window
    strategy: RateLimitStrategy = RateLimitStrategy.SLIDING_WINDOW
    burst_multiplier: float = 1.5  # Allow burst up to this multiplier
    
    def __post_init__(self):
        if self.requests <= 0:
            raise ValueError("requests must be positive")
        if self.window_seconds <= 0:
            raise ValueError("window_seconds must be positive")


class RateLimiter:
    """Base rate limiter"""
    
    def __init__(self, config: RateLimitConfig):
        self.config = config
        self._storage: dict[str, Any] = {}
        self._lock = asyncio.Lock()
    
    async def is_allowed(self, key: str) -> tuple[bool, float]:
        """
        Check if request is allowed
        
        Args:
            key: Rate limit key (e.g., user ID, IP address)
        
        Returns:
            Tuple of (allowed, retry_after_seconds)
        """
        raise NotImplementedError
    
    async def reset(self, key: str) -> None:
        """Reset rate limit for key"""
        async with self._lock:
            self._storage.pop(key, None)


class FixedWindowRateLimiter(RateLimiter):
    """Fixed window rate limiter"""
    
    async def is_allowed(self, key: str) -> tuple[bool, float]:
        now = time.time()
        window_start = int(now / self.config.window_seconds) * self.config.window_seconds
        
        async with self._lock:
            if key not in self._storage:
                self._storage[key] = {"window_start": window_start, "count": 0}
            
            data = self._storage[key]
            
            # Reset if new window
            if data["window_start"] != window_start:
                data["window_start"] = window_start
                data["count"] = 0
            
            # Check limit
            if data["count"] >= self.config.requests:
                retry_after = window_start + self.config.window_seconds - now
                return False, max(0.0, retry_after)
            
            # Increment counter
            data["count"] += 1
            return True, 0.0


class SlidingWindowRateLimiter(RateLimiter):
    """Sliding window rate limiter"""
    
    async def is_allowed(self, key: str) -> tuple[bool, float]:
        now = time.time()
        window_start = now - self.config.window_seconds
        
        async with self._lock:
            if key not in self._storage:
                self._storage[key] = []
            
            timestamps: list[float] = self._storage[key]
            
            # Remove old timestamps
            timestamps[:] = [ts for ts in timestamps if ts > window_start]
            
            # Check limit
            if len(timestamps) >= self.config.requests:
                oldest = timestamps[0]
                retry_after = oldest + self.config.window_seconds - now
                return False, max(0.0, retry_after)
            
            # Add new timestamp
            timestamps.append(now)
            return True, 0.0


class TokenBucketRateLimiter(RateLimiter):
    """Token bucket rate limiter"""
    
    async def is_allowed(self, key: str) -> tuple[bool, float]:
        now = time.time()
        capacity = int(self.config.requests * self.config.burst_multiplier)
        refill_rate = self.config.requests / self.config.window_seconds
        
        async with self._lock:
            if key not in self._storage:
                self._storage[key] = {"tokens": capacity, "last_refill": now}
            
            data = self._storage[key]
            
            # Refill tokens
            elapsed = now - data["last_refill"]
            tokens_to_add = elapsed * refill_rate
            data["tokens"] = min(capacity, data["tokens"] + tokens_to_add)
            data["last_refill"] = now
            
            # Check if token available
            if data["tokens"] < 1.0:
                retry_after = (1.0 - data["tokens"]) / refill_rate
                return False, retry_after
            
            # Consume token
            data["tokens"] -= 1.0
            return True, 0.0


class LeakyBucketRateLimiter(RateLimiter):
    """Leaky bucket rate limiter"""
    
    async def is_allowed(self, key: str) -> tuple[bool, float]:
        now = time.time()
        capacity = int(self.config.requests * self.config.burst_multiplier)
        leak_rate = self.config.requests / self.config.window_seconds
        
        async with self._lock:
            if key not in self._storage:
                self._storage[key] = {"level": 0.0, "last_leak": now}
            
            data = self._storage[key]
            
            # Leak water
            elapsed = now - data["last_leak"]
            leaked = elapsed * leak_rate
            data["level"] = max(0.0, data["level"] - leaked)
            data["last_leak"] = now
            
            # Check if bucket full
            if data["level"] >= capacity:
                retry_after = (data["level"] - capacity + 1.0) / leak_rate
                return False, retry_after
            
            # Add water
            data["level"] += 1.0
            return True, 0.0


def create_rate_limiter(config: RateLimitConfig) -> RateLimiter:
    """Create rate limiter based on strategy"""
    if config.strategy == RateLimitStrategy.FIXED_WINDOW:
        return FixedWindowRateLimiter(config)
    elif config.strategy == RateLimitStrategy.SLIDING_WINDOW:
        return SlidingWindowRateLimiter(config)
    elif config.strategy == RateLimitStrategy.TOKEN_BUCKET:
        return TokenBucketRateLimiter(config)
    elif config.strategy == RateLimitStrategy.LEAKY_BUCKET:
        return LeakyBucketRateLimiter(config)
    else:
        raise ValueError(f"Unknown strategy: {config.strategy}")


class EndpointRateLimiter:
    """Rate limiter for specific endpoints"""
    
    def __init__(self):
        self.limiters: dict[str, RateLimiter] = {}
    
    def add_limit(
        self,
        path_pattern: str,
        config: RateLimitConfig,
    ) -> None:
        """Add rate limit for endpoint"""
        limiter = create_rate_limiter(config)
        self.limiters[path_pattern] = limiter
        LOGGER.info(
            f"added_rate_limit path={path_pattern} "
            f"requests={config.requests} window={config.window_seconds}s "
            f"strategy={config.strategy.value}"
        )
    
    def get_limiter(self, path: str) -> RateLimiter | None:
        """Get rate limiter for path"""
        # Exact match first
        if path in self.limiters:
            return self.limiters[path]
        
        # Pattern match
        for pattern, limiter in self.limiters.items():
            if self._matches_pattern(path, pattern):
                return limiter
        
        return None
    
    @staticmethod
    def _matches_pattern(path: str, pattern: str) -> bool:
        """Check if path matches pattern"""
        import re
        
        # Convert pattern to regex
        # /users/* -> /users/.*
        # /users/{id} -> /users/[^/]+
        regex_pattern = pattern.replace("*", ".*").replace("{", "[^/]+").replace("}", "")
        regex_pattern = f"^{regex_pattern}$"
        
        return bool(re.match(regex_pattern, path))


def get_rate_limit_key(request: Request, key_fn: Callable[[Request], str] | None = None) -> str:
    """
    Get rate limit key from request
    
    Args:
        request: FastAPI request
        key_fn: Custom key function
    
    Returns:
        Rate limit key
    """
    if key_fn:
        return key_fn(request)
    
    # Try API key first
    api_key = request.headers.get("x-api-key")
    if api_key:
        return f"key:{hashlib.sha256(api_key.encode()).hexdigest()[:16]}"
    
    # Try user ID
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        return f"user:{user_id}"
    
    # Fall back to IP
    client_ip = request.client.host if request.client else "unknown"
    return f"ip:{client_ip}"


def add_rate_limiting_middleware(
    app: FastAPI,
    endpoint_limiter: EndpointRateLimiter,
    key_fn: Callable[[Request], str] | None = None,
) -> None:
    """
    Add rate limiting middleware
    
    Args:
        app: FastAPI application
        endpoint_limiter: Endpoint rate limiter
        key_fn: Custom key function
    """
    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        # Get rate limiter for endpoint
        limiter = endpoint_limiter.get_limiter(request.url.path)
        
        if limiter:
            # Get rate limit key
            key = get_rate_limit_key(request, key_fn)
            
            # Check rate limit
            allowed, retry_after = await limiter.is_allowed(key)
            
            if not allowed:
                LOGGER.warning(
                    f"rate_limit_exceeded path={request.url.path} key={key} "
                    f"retry_after={retry_after:.2f}s"
                )
                
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "message": "Rate limit exceeded",
                            "type": "rate_limit_error",
                            "code": "too_many_requests",
                        }
                    },
                    headers={
                        "Retry-After": str(int(retry_after) + 1),
                        "X-RateLimit-Limit": str(limiter.config.requests),
                        "X-RateLimit-Window": str(limiter.config.window_seconds),
                    },
                )
        
        # Process request
        response: Response = await call_next(request)
        
        # Add rate limit headers
        if limiter:
            response.headers["X-RateLimit-Limit"] = str(limiter.config.requests)
            response.headers["X-RateLimit-Window"] = str(limiter.config.window_seconds)
        
        return response


# Example usage:
"""
from fastapi import FastAPI
from Backend.shared.rate_limiting import (
    EndpointRateLimiter,
    RateLimitConfig,
    RateLimitStrategy,
    add_rate_limiting_middleware,
)

app = FastAPI()
endpoint_limiter = EndpointRateLimiter()

# Add rate limits
endpoint_limiter.add_limit(
    "/v1/chat/completions",
    RateLimitConfig(
        requests=10,
        window_seconds=60.0,
        strategy=RateLimitStrategy.SLIDING_WINDOW,
    ),
)

endpoint_limiter.add_limit(
    "/v1/audio/*",
    RateLimitConfig(
        requests=5,
        window_seconds=60.0,
        strategy=RateLimitStrategy.TOKEN_BUCKET,
        burst_multiplier=2.0,
    ),
)

# Add middleware
add_rate_limiting_middleware(app, endpoint_limiter)
"""
