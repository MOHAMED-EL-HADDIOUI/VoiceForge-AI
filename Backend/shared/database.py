"""
Shared database configuration and models
Production-grade database layer with connection pooling
"""
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy.pool import QueuePool

Base = declarative_base()

_engine_cache: dict[str, AsyncEngine] = {}
_session_factory_cache: dict[str, async_sessionmaker[AsyncSession]] = {}


def _to_async_database_url(database_url: str) -> str:
    normalized = database_url.strip()
    if normalized.startswith("postgresql://"):
        return normalized.replace("postgresql://", "postgresql+asyncpg://", 1)
    return normalized


def _get_async_engine(database_url: str) -> AsyncEngine:
    async_url = _to_async_database_url(database_url)
    cached = _engine_cache.get(async_url)
    if cached is not None:
        return cached

    engine = create_async_engine(async_url, echo=False, pool_pre_ping=True)
    _engine_cache[async_url] = engine
    return engine


def _get_async_session_factory(database_url: str) -> async_sessionmaker[AsyncSession]:
    async_url = _to_async_database_url(database_url)
    cached = _session_factory_cache.get(async_url)
    if cached is not None:
        return cached

    engine = _get_async_engine(async_url)
    session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    _session_factory_cache[async_url] = session_factory
    return session_factory


class DatabaseConfig:
    """Database configuration with connection pooling"""
    
    def __init__(
        self,
        database_url: str,
        pool_size: int = 20,
        max_overflow: int = 10,
        pool_timeout: int = 30,
        pool_recycle: int = 3600,
        echo: bool = False,
    ):
        self.database_url = database_url
        self.pool_size = pool_size
        self.max_overflow = max_overflow
        self.pool_timeout = pool_timeout
        self.pool_recycle = pool_recycle
        self.echo = echo
        
        # Create async engine
        self.async_engine = create_async_engine(
            database_url.replace('postgresql://', 'postgresql+asyncpg://'),
            poolclass=QueuePool,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=pool_timeout,
            pool_recycle=pool_recycle,
            echo=echo,
        )
        
        # Create session factory
        self.async_session_factory = async_sessionmaker(
            self.async_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
    
    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get database session with automatic cleanup"""
        async with self.async_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()
    
    async def create_tables(self):
        """Create all tables"""
        async with self.async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    
    async def drop_tables(self):
        """Drop all tables (use with caution!)"""
        async with self.async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    
    async def close(self):
        """Close database connections"""
        await self.async_engine.dispose()


async def init_database(database_url: str, base_model: Any) -> None:
    """Initialize database tables for a SQLAlchemy declarative base."""
    engine = _get_async_engine(database_url)
    async with engine.begin() as conn:
        await conn.run_sync(base_model.metadata.create_all)


async def get_async_session(database_url: str) -> AsyncGenerator[AsyncSession, None]:
    """Yield AsyncSession instances for compatibility with service modules."""
    session_factory = _get_async_session_factory(database_url)
    async with session_factory() as session:
        try:
            yield session
        finally:
            await session.close()


# Dependency injection for FastAPI
async def get_db_session(db_config: DatabaseConfig) -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for database sessions"""
    async with db_config.get_session() as session:
        yield session
