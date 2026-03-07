"""
Connection Pool Optimization
Advanced connection pooling for databases and external services
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

LOGGER = logging.getLogger("voiceforge.connection_pool")


@dataclass
class PoolConfig:
    """Connection pool configuration"""
    min_size: int = 5
    max_size: int = 20
    max_overflow: int = 10
    pool_timeout: float = 30.0
    pool_recycle: int = 3600  # Recycle connections after 1 hour
    pool_pre_ping: bool = True  # Test connections before use
    echo_pool: bool = False  # Log pool events


def create_database_engine(
    database_url: str,
    pool_config: PoolConfig | None = None,
) -> Any:
    """
    Create optimized SQLAlchemy async engine
    
    Args:
        database_url: Database connection URL
        pool_config: Pool configuration
    
    Returns:
        SQLAlchemy async engine
    """
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool, QueuePool
    
    config = pool_config or PoolConfig()
    
    # Determine pool class
    if "sqlite" in database_url:
        # SQLite doesn't support connection pooling
        pool_class = NullPool
        pool_kwargs = {}
    else:
        pool_class = QueuePool
        pool_kwargs = {
            "pool_size": config.min_size,
            "max_overflow": config.max_overflow,
            "pool_timeout": config.pool_timeout,
            "pool_recycle": config.pool_recycle,
            "pool_pre_ping": config.pool_pre_ping,
            "echo_pool": config.echo_pool,
        }
    
    engine = create_async_engine(
        database_url,
        poolclass=pool_class,
        **pool_kwargs,
        echo=False,
        future=True,
    )
    
    LOGGER.info(
        f"database_engine_created pool_size={config.min_size} "
        f"max_overflow={config.max_overflow}"
    )
    
    return engine


async def warm_up_pool(engine: Any, connections: int = 5) -> None:
    """
    Warm up connection pool by creating initial connections
    
    Args:
        engine: SQLAlchemy engine
        connections: Number of connections to create
    """
    LOGGER.info(f"warming_up_pool connections={connections}")
    
    tasks = []
    for _ in range(connections):
        async def create_connection():
            async with engine.connect() as conn:
                await conn.execute("SELECT 1")
        
        tasks.append(create_connection())
    
    try:
        await asyncio.gather(*tasks)
        LOGGER.info("pool_warmed_up")
    except Exception as exc:
        LOGGER.error(f"pool_warmup_failed: {exc}")


async def get_pool_stats(engine: Any) -> dict[str, Any]:
    """
    Get connection pool statistics
    
    Args:
        engine: SQLAlchemy engine
    
    Returns:
        Pool statistics
    """
    pool = engine.pool
    
    return {
        "size": pool.size(),
        "checked_in": pool.checkedin(),
        "checked_out": pool.checkedout(),
        "overflow": pool.overflow(),
        "total": pool.size() + pool.overflow(),
    }


class HTTPClientPool:
    """HTTP client connection pool"""
    
    def __init__(
        self,
        max_connections: int = 100,
        max_keepalive_connections: int = 20,
        keepalive_expiry: float = 5.0,
        timeout: float = 30.0,
    ):
        """
        Initialize HTTP client pool
        
        Args:
            max_connections: Maximum total connections
            max_keepalive_connections: Maximum keepalive connections
            keepalive_expiry: Keepalive expiry in seconds
            timeout: Request timeout in seconds
        """
        self.max_connections = max_connections
        self.max_keepalive_connections = max_keepalive_connections
        self.keepalive_expiry = keepalive_expiry
        self.timeout = timeout
        self._client: Any = None
    
    async def get_client(self) -> Any:
        """Get or create HTTP client"""
        if self._client is None:
            import httpx
            
            limits = httpx.Limits(
                max_connections=self.max_connections,
                max_keepalive_connections=self.max_keepalive_connections,
                keepalive_expiry=self.keepalive_expiry,
            )
            
            timeout = httpx.Timeout(self.timeout)
            
            self._client = httpx.AsyncClient(
                limits=limits,
                timeout=timeout,
                http2=True,  # Enable HTTP/2
            )
            
            LOGGER.info(
                f"http_client_created max_connections={self.max_connections} "
                f"keepalive={self.max_keepalive_connections}"
            )
        
        return self._client
    
    async def close(self) -> None:
        """Close HTTP client"""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            LOGGER.info("http_client_closed")


class RedisConnectionPool:
    """Redis connection pool"""
    
    def __init__(
        self,
        redis_url: str,
        max_connections: int = 50,
        socket_timeout: float = 5.0,
        socket_connect_timeout: float = 2.0,
    ):
        """
        Initialize Redis connection pool
        
        Args:
            redis_url: Redis connection URL
            max_connections: Maximum connections
            socket_timeout: Socket timeout
            socket_connect_timeout: Socket connect timeout
        """
        self.redis_url = redis_url
        self.max_connections = max_connections
        self.socket_timeout = socket_timeout
        self.socket_connect_timeout = socket_connect_timeout
        self._pool: Any = None
        self._redis: Any = None
    
    async def connect(self) -> None:
        """Connect to Redis"""
        try:
            from redis.asyncio import ConnectionPool, Redis
            
            self._pool = ConnectionPool.from_url(
                self.redis_url,
                max_connections=self.max_connections,
                socket_timeout=self.socket_timeout,
                socket_connect_timeout=self.socket_connect_timeout,
                decode_responses=True,
            )
            
            self._redis = Redis(connection_pool=self._pool)
            
            # Test connection
            await self._redis.ping()
            
            LOGGER.info(
                f"redis_pool_created max_connections={self.max_connections}"
            )
        except Exception as exc:
            LOGGER.error(f"redis_pool_creation_failed: {exc}")
            raise
    
    def get_client(self) -> Any:
        """Get Redis client"""
        if self._redis is None:
            raise RuntimeError("Redis pool not connected")
        return self._redis
    
    async def get_pool_stats(self) -> dict[str, Any]:
        """Get pool statistics"""
        if self._pool is None:
            return {}
        
        return {
            "max_connections": self.max_connections,
            "created_connections": len(self._pool._created_connections),
            "available_connections": len(self._pool._available_connections),
        }
    
    async def close(self) -> None:
        """Close Redis pool"""
        if self._redis is not None:
            await self._redis.close()
            self._redis = None
        
        if self._pool is not None:
            await self._pool.disconnect()
            self._pool = None
        
        LOGGER.info("redis_pool_closed")


async def monitor_pool_health(
    engine: Any,
    interval_seconds: float = 60.0,
) -> None:
    """
    Monitor connection pool health
    
    Args:
        engine: SQLAlchemy engine
        interval_seconds: Monitoring interval
    """
    while True:
        try:
            stats = await get_pool_stats(engine)
            
            # Log stats
            LOGGER.info(
                f"pool_stats size={stats['size']} "
                f"checked_out={stats['checked_out']} "
                f"overflow={stats['overflow']}"
            )
            
            # Check for issues
            if stats['checked_out'] >= stats['size'] + stats['overflow']:
                LOGGER.warning("pool_exhausted all_connections_in_use")
            
            if stats['overflow'] > 0:
                LOGGER.warning(f"pool_overflow overflow={stats['overflow']}")
            
            await asyncio.sleep(interval_seconds)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            LOGGER.error(f"pool_monitoring_error: {exc}")
            await asyncio.sleep(interval_seconds)


# Example usage:
"""
from Backend.shared.connection_pool import (
    PoolConfig,
    create_database_engine,
    warm_up_pool,
    HTTPClientPool,
    RedisConnectionPool,
)

# Database pool
pool_config = PoolConfig(
    min_size=10,
    max_size=50,
    max_overflow=20,
    pool_recycle=3600,
)

engine = create_database_engine(
    "postgresql+asyncpg://user:pass@localhost/db",
    pool_config,
)

# Warm up pool
await warm_up_pool(engine, connections=10)

# HTTP client pool
http_pool = HTTPClientPool(
    max_connections=100,
    max_keepalive_connections=20,
)
client = await http_pool.get_client()

# Redis pool
redis_pool = RedisConnectionPool(
    "redis://localhost:6379/0",
    max_connections=50,
)
await redis_pool.connect()
redis = redis_pool.get_client()

# Monitor pool health
asyncio.create_task(monitor_pool_health(engine))
"""
