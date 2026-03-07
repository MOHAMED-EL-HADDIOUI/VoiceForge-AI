"""
Redis Caching Layer
Comprehensive caching with multiple strategies
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import pickle
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, TypeVar

LOGGER = logging.getLogger("voiceforge.caching")

T = TypeVar('T')


class CacheStrategy(str, Enum):
    """Cache strategy"""
    LRU = "lru"  # Least Recently Used
    LFU = "lfu"  # Least Frequently Used
    TTL = "ttl"  # Time To Live
    WRITE_THROUGH = "write_through"
    WRITE_BACK = "write_back"


@dataclass
class CacheConfig:
    """Cache configuration"""
    ttl_seconds: int = 300  # 5 minutes
    max_size: int = 1000
    strategy: CacheStrategy = CacheStrategy.LRU
    prefix: str = "voiceforge:cache"
    serialize_json: bool = True  # Use JSON instead of pickle


class CacheBackend:
    """Base cache backend"""
    
    async def get(self, key: str) -> Any | None:
        raise NotImplementedError
    
    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        raise NotImplementedError
    
    async def delete(self, key: str) -> None:
        raise NotImplementedError
    
    async def exists(self, key: str) -> bool:
        raise NotImplementedError
    
    async def clear(self, pattern: str = "*") -> None:
        raise NotImplementedError
    
    async def close(self) -> None:
        pass


class MemoryCacheBackend(CacheBackend):
    """In-memory cache backend (for development/testing)"""
    
    def __init__(self):
        self._cache: dict[str, tuple[Any, float | None]] = {}
        self._lock = asyncio.Lock()
    
    async def get(self, key: str) -> Any | None:
        import time
        
        async with self._lock:
            if key not in self._cache:
                return None
            
            value, expires_at = self._cache[key]
            
            # Check expiration
            if expires_at is not None and time.time() > expires_at:
                del self._cache[key]
                return None
            
            return value
    
    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        import time
        
        expires_at = None
        if ttl is not None:
            expires_at = time.time() + ttl
        
        async with self._lock:
            self._cache[key] = (value, expires_at)
    
    async def delete(self, key: str) -> None:
        async with self._lock:
            self._cache.pop(key, None)
    
    async def exists(self, key: str) -> bool:
        return await self.get(key) is not None
    
    async def clear(self, pattern: str = "*") -> None:
        async with self._lock:
            if pattern == "*":
                self._cache.clear()
            else:
                # Simple pattern matching
                import fnmatch
                keys_to_delete = [
                    k for k in self._cache.keys()
                    if fnmatch.fnmatch(k, pattern)
                ]
                for key in keys_to_delete:
                    del self._cache[key]


class RedisCacheBackend(CacheBackend):
    """Redis cache backend"""
    
    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self._redis: Any = None
    
    async def connect(self) -> None:
        """Connect to Redis"""
        try:
            from redis.asyncio import Redis
            
            self._redis = Redis.from_url(
                self.redis_url,
                decode_responses=False,  # We handle serialization
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )
            await self._redis.ping()
            LOGGER.info("redis_cache_connected")
        except Exception as exc:
            LOGGER.error(f"redis_cache_connection_failed: {exc}")
            raise
    
    async def get(self, key: str) -> Any | None:
        if self._redis is None:
            return None
        
        try:
            value = await self._redis.get(key)
            if value is None:
                return None
            
            # Deserialize
            return pickle.loads(value)
        except Exception as exc:
            LOGGER.error(f"cache_get_error key={key} error={exc}")
            return None
    
    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        if self._redis is None:
            return
        
        try:
            # Serialize
            serialized = pickle.dumps(value)
            
            if ttl is not None:
                await self._redis.setex(key, ttl, serialized)
            else:
                await self._redis.set(key, serialized)
        except Exception as exc:
            LOGGER.error(f"cache_set_error key={key} error={exc}")
    
    async def delete(self, key: str) -> None:
        if self._redis is None:
            return
        
        try:
            await self._redis.delete(key)
        except Exception as exc:
            LOGGER.error(f"cache_delete_error key={key} error={exc}")
    
    async def exists(self, key: str) -> bool:
        if self._redis is None:
            return False
        
        try:
            return bool(await self._redis.exists(key))
        except Exception as exc:
            LOGGER.error(f"cache_exists_error key={key} error={exc}")
            return False
    
    async def clear(self, pattern: str = "*") -> None:
        if self._redis is None:
            return
        
        try:
            if pattern == "*":
                await self._redis.flushdb()
            else:
                # Scan and delete matching keys
                cursor = 0
                while True:
                    cursor, keys = await self._redis.scan(cursor, match=pattern, count=100)
                    if keys:
                        await self._redis.delete(*keys)
                    if cursor == 0:
                        break
        except Exception as exc:
            LOGGER.error(f"cache_clear_error pattern={pattern} error={exc}")
    
    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.close()
            self._redis = None


class Cache:
    """High-level cache interface"""
    
    def __init__(self, backend: CacheBackend, config: CacheConfig):
        self.backend = backend
        self.config = config
    
    def _make_key(self, key: str) -> str:
        """Make full cache key with prefix"""
        return f"{self.config.prefix}:{key}"
    
    async def get(self, key: str) -> Any | None:
        """Get value from cache"""
        full_key = self._make_key(key)
        value = await self.backend.get(full_key)
        
        if value is not None:
            LOGGER.debug(f"cache_hit key={key}")
        else:
            LOGGER.debug(f"cache_miss key={key}")
        
        return value
    
    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        """Set value in cache"""
        full_key = self._make_key(key)
        ttl = ttl or self.config.ttl_seconds
        await self.backend.set(full_key, value, ttl)
        LOGGER.debug(f"cache_set key={key} ttl={ttl}")
    
    async def delete(self, key: str) -> None:
        """Delete value from cache"""
        full_key = self._make_key(key)
        await self.backend.delete(full_key)
        LOGGER.debug(f"cache_delete key={key}")
    
    async def get_or_set(
        self,
        key: str,
        factory: Callable[[], Any],
        ttl: int | None = None,
    ) -> Any:
        """Get from cache or compute and set"""
        value = await self.get(key)
        
        if value is not None:
            return value
        
        # Compute value
        if asyncio.iscoroutinefunction(factory):
            value = await factory()
        else:
            value = factory()
        
        # Store in cache
        await self.set(key, value, ttl)
        
        return value
    
    async def clear(self, pattern: str = "*") -> None:
        """Clear cache"""
        full_pattern = f"{self.config.prefix}:{pattern}"
        await self.backend.clear(full_pattern)
        LOGGER.info(f"cache_cleared pattern={pattern}")
    
    async def close(self) -> None:
        """Close cache backend"""
        await self.backend.close()


def cache_key(*args, **kwargs) -> str:
    """Generate cache key from arguments"""
    # Create deterministic key from args and kwargs
    key_parts = []
    
    for arg in args:
        if isinstance(arg, (str, int, float, bool)):
            key_parts.append(str(arg))
        else:
            key_parts.append(hashlib.md5(str(arg).encode()).hexdigest()[:8])
    
    for k, v in sorted(kwargs.items()):
        if isinstance(v, (str, int, float, bool)):
            key_parts.append(f"{k}={v}")
        else:
            key_parts.append(f"{k}={hashlib.md5(str(v).encode()).hexdigest()[:8]}")
    
    return ":".join(key_parts)


def cached(
    cache: Cache,
    ttl: int | None = None,
    key_prefix: str = "",
) -> Callable:
    """Decorator to cache function results"""
    def decorator(func: Callable) -> Callable:
        async def wrapper(*args, **kwargs):
            # Generate cache key
            key = f"{key_prefix}:{func.__name__}:{cache_key(*args, **kwargs)}"
            
            # Try to get from cache
            result = await cache.get(key)
            if result is not None:
                return result
            
            # Call function
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            
            # Store in cache
            await cache.set(key, result, ttl)
            
            return result
        
        return wrapper
    
    return decorator


async def create_cache(
    redis_url: str | None = None,
    config: CacheConfig | None = None,
) -> Cache:
    """Create cache instance"""
    config = config or CacheConfig()
    
    if redis_url:
        backend = RedisCacheBackend(redis_url)
        try:
            await backend.connect()
        except Exception as exc:
            LOGGER.warning(f"redis_unavailable_using_memory: {exc}")
            backend = MemoryCacheBackend()
    else:
        backend = MemoryCacheBackend()
    
    return Cache(backend, config)


# Example usage:
"""
from Backend.shared.caching import (
    Cache,
    CacheConfig,
    create_cache,
    cached,
)

# Create cache
cache = await create_cache(
    redis_url="redis://localhost:6379/0",
    config=CacheConfig(
        ttl_seconds=300,
        prefix="myapp:cache",
    ),
)

# Use cache directly
await cache.set("user:123", {"name": "John"})
user = await cache.get("user:123")

# Use get_or_set
user = await cache.get_or_set(
    "user:123",
    lambda: fetch_user_from_db(123),
    ttl=600,
)

# Use decorator
@cached(cache, ttl=300, key_prefix="users")
async def get_user(user_id: int):
    return await fetch_user_from_db(user_id)

# Clear cache
await cache.clear("user:*")
"""
