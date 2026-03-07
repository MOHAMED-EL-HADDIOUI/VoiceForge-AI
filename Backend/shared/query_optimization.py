"""
Query Optimization and N+1 Prevention

Provides tools to prevent N+1 query problems, optimize database queries,
and monitor query performance.

Features:
- Eager loading helpers
- Query result caching
- N+1 detection and warnings
- Query performance monitoring
- Batch loading utilities
- Query plan analysis

Usage:
    from Backend.shared.query_optimization import (
        QueryOptimizer,
        eager_load,
        batch_loader,
    )

    # Create optimizer
    optimizer = QueryOptimizer()

    # Eager load relationships
    users = await optimizer.eager_load(
        session.query(User),
        relationships=["posts", "comments"],
    )

    # Use batch loader
    loader = batch_loader(load_users_by_ids)
    user1 = await loader.load(1)
    user2 = await loader.load(2)
    # Batches into single query

    # Monitor queries
    with optimizer.monitor("get_user_posts"):
        posts = await get_user_posts(user_id)
"""

import asyncio
import logging
from collections import defaultdict
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from functools import wraps
from typing import Any, Callable, Dict, Generic, List, Optional, Set, TypeVar

from sqlalchemy import event, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

logger = logging.getLogger(__name__)

T = TypeVar("T")
K = TypeVar("K")


@dataclass
class QueryMetrics:
    """Query performance metrics"""
    query_name: str
    query_count: int = 0
    total_duration: float = 0.0
    min_duration: float = float("inf")
    max_duration: float = 0.0
    average_duration: float = 0.0
    last_executed: Optional[datetime] = None


@dataclass
class QueryWarning:
    """Query optimization warning"""
    warning_type: str
    message: str
    query: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    context: Dict[str, Any] = field(default_factory=dict)


class DataLoader(Generic[K, T]):
    """
    DataLoader for batch loading and caching
    
    Batches multiple load requests into a single query
    to prevent N+1 problems.
    """

    def __init__(
        self,
        batch_load_fn: Callable[[List[K]], Any],
        max_batch_size: int = 100,
        cache: bool = True,
    ):
        """
        Initialize DataLoader
        
        Args:
            batch_load_fn: Async function that loads items by keys
                          Should accept List[K] and return Dict[K, T]
            max_batch_size: Maximum batch size
            cache: Enable result caching
        """
        self.batch_load_fn = batch_load_fn
        self.max_batch_size = max_batch_size
        self.cache_enabled = cache
        
        self._cache: Dict[K, T] = {}
        self._queue: List[K] = []
        self._futures: Dict[K, asyncio.Future] = {}
        self._batch_task: Optional[asyncio.Task] = None

    async def load(self, key: K) -> Optional[T]:
        """
        Load item by key
        
        Batches multiple load calls into a single query.
        
        Args:
            key: Item key
            
        Returns:
            Loaded item or None
        """
        # Check cache
        if self.cache_enabled and key in self._cache:
            return self._cache[key]
        
        # Check if already queued
        if key in self._futures:
            return await self._futures[key]
        
        # Create future for this key
        future = asyncio.Future()
        self._futures[key] = future
        self._queue.append(key)
        
        # Schedule batch if not already scheduled
        if not self._batch_task or self._batch_task.done():
            self._batch_task = asyncio.create_task(self._dispatch_batch())
        
        return await future

    async def load_many(self, keys: List[K]) -> List[Optional[T]]:
        """
        Load multiple items by keys
        
        Args:
            keys: List of keys
            
        Returns:
            List of loaded items
        """
        return await asyncio.gather(*[self.load(key) for key in keys])

    def clear(self, key: Optional[K] = None):
        """
        Clear cache
        
        Args:
            key: Specific key to clear, or None to clear all
        """
        if key is None:
            self._cache.clear()
        else:
            self._cache.pop(key, None)

    async def _dispatch_batch(self):
        """Dispatch batched load request"""
        # Wait a tick to collect more requests
        await asyncio.sleep(0)
        
        if not self._queue:
            return
        
        # Get batch
        batch_keys = self._queue[:self.max_batch_size]
        self._queue = self._queue[self.max_batch_size:]
        
        try:
            # Load batch
            results = await self.batch_load_fn(batch_keys)
            
            # Resolve futures
            for key in batch_keys:
                result = results.get(key)
                
                # Cache result
                if self.cache_enabled and result is not None:
                    self._cache[key] = result
                
                # Resolve future
                if key in self._futures:
                    self._futures[key].set_result(result)
                    del self._futures[key]
                    
        except Exception as e:
            logger.error(f"Error in batch load: {e}")
            
            # Reject all futures
            for key in batch_keys:
                if key in self._futures:
                    self._futures[key].set_exception(e)
                    del self._futures[key]


class QueryOptimizer:
    """
    Query optimizer with N+1 detection and performance monitoring
    
    Provides tools to optimize database queries and prevent
    common performance problems.
    """

    def __init__(self, enable_monitoring: bool = True):
        """
        Initialize query optimizer
        
        Args:
            enable_monitoring: Enable query monitoring
        """
        self.enable_monitoring = enable_monitoring
        self.metrics: Dict[str, QueryMetrics] = {}
        self.warnings: List[QueryWarning] = []
        self._query_counts: Dict[str, int] = defaultdict(int)
        self._active_contexts: List[str] = []

    @asynccontextmanager
    async def monitor(self, query_name: str):
        """
        Monitor query execution
        
        Args:
            query_name: Query identifier
            
        Usage:
            async with optimizer.monitor("get_users"):
                users = await session.execute(query)
        """
        if not self.enable_monitoring:
            yield
            return
        
        start_time = datetime.utcnow()
        self._active_contexts.append(query_name)
        
        try:
            yield
        finally:
            self._active_contexts.pop()
            
            # Record metrics
            duration = (datetime.utcnow() - start_time).total_seconds()
            self._record_query(query_name, duration)

    def eager_load(self, query, relationships: List[str], strategy: str = "selectin"):
        """
        Add eager loading to query
        
        Args:
            query: SQLAlchemy query
            relationships: List of relationship names to eager load
            strategy: Loading strategy ("selectin" or "joined")
            
        Returns:
            Query with eager loading
        """
        load_strategy = selectinload if strategy == "selectin" else joinedload
        
        for relationship in relationships:
            query = query.options(load_strategy(relationship))
        
        return query

    def detect_n_plus_one(self, session: AsyncSession):
        """
        Enable N+1 query detection for a session
        
        Args:
            session: SQLAlchemy async session
        """
        query_count = {"count": 0}
        
        @event.listens_for(session.sync_session, "after_cursor_execute")
        def receive_after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            query_count["count"] += 1
            
            # Warn if too many queries in single context
            if query_count["count"] > 10:
                self.warnings.append(
                    QueryWarning(
                        warning_type="n_plus_one",
                        message=f"Detected {query_count['count']} queries in single operation",
                        query=statement,
                        context={"query_count": query_count["count"]},
                    )
                )
                logger.warning(
                    f"Possible N+1 query detected: {query_count['count']} queries executed"
                )

    async def analyze_query_plan(
        self,
        session: AsyncSession,
        query_str: str,
    ) -> Dict[str, Any]:
        """
        Analyze query execution plan
        
        Args:
            session: SQLAlchemy async session
            query_str: SQL query string
            
        Returns:
            Query plan analysis
        """
        try:
            # Get query plan (PostgreSQL)
            result = await session.execute(
                text(f"EXPLAIN (FORMAT JSON, ANALYZE) {query_str}")
            )
            plan = result.scalar()
            
            return {
                "plan": plan,
                "warnings": self._analyze_plan_warnings(plan),
            }
            
        except Exception as e:
            logger.error(f"Error analyzing query plan: {e}")
            return {"error": str(e)}

    def _analyze_plan_warnings(self, plan: Dict) -> List[str]:
        """Analyze query plan for potential issues"""
        warnings = []
        
        # Check for sequential scans on large tables
        if "Seq Scan" in str(plan):
            warnings.append("Sequential scan detected - consider adding index")
        
        # Check for nested loops
        if "Nested Loop" in str(plan):
            warnings.append("Nested loop detected - may be slow for large datasets")
        
        return warnings

    def _record_query(self, query_name: str, duration: float):
        """Record query execution metrics"""
        if query_name not in self.metrics:
            self.metrics[query_name] = QueryMetrics(query_name=query_name)
        
        metrics = self.metrics[query_name]
        metrics.query_count += 1
        metrics.total_duration += duration
        metrics.min_duration = min(metrics.min_duration, duration)
        metrics.max_duration = max(metrics.max_duration, duration)
        metrics.average_duration = metrics.total_duration / metrics.query_count
        metrics.last_executed = datetime.utcnow()

    def get_metrics(self) -> Dict[str, QueryMetrics]:
        """Get all query metrics"""
        return self.metrics.copy()

    def get_slow_queries(self, threshold: float = 1.0) -> List[QueryMetrics]:
        """
        Get queries slower than threshold
        
        Args:
            threshold: Duration threshold in seconds
            
        Returns:
            List of slow query metrics
        """
        return [
            metrics
            for metrics in self.metrics.values()
            if metrics.average_duration > threshold
        ]

    def get_warnings(self) -> List[QueryWarning]:
        """Get all query warnings"""
        return self.warnings.copy()

    def clear_metrics(self):
        """Clear all metrics"""
        self.metrics.clear()
        self.warnings.clear()


def batch_loader(
    load_fn: Callable[[List[K]], Any],
    max_batch_size: int = 100,
    cache: bool = True,
) -> DataLoader[K, T]:
    """
    Create a DataLoader for batch loading
    
    Args:
        load_fn: Async function to load items by keys
        max_batch_size: Maximum batch size
        cache: Enable caching
        
    Returns:
        DataLoader instance
        
    Usage:
        async def load_users(user_ids: List[int]) -> Dict[int, User]:
            users = await session.execute(
                select(User).where(User.id.in_(user_ids))
            )
            return {user.id: user for user in users.scalars()}
        
        loader = batch_loader(load_users)
        user = await loader.load(123)
    """
    return DataLoader(load_fn, max_batch_size, cache)


def optimize_query(relationships: Optional[List[str]] = None):
    """
    Decorator to optimize query with eager loading
    
    Args:
        relationships: Relationships to eager load
        
    Usage:
        @optimize_query(relationships=["posts", "comments"])
        async def get_user(session, user_id):
            return await session.get(User, user_id)
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Add eager loading if query provided
            if relationships and len(args) > 0:
                query = args[0]
                if hasattr(query, "options"):
                    for rel in relationships:
                        query = query.options(selectinload(rel))
                    args = (query,) + args[1:]
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


# Example usage
if __name__ == "__main__":
    """
    Example query optimization usage
    """
    from sqlalchemy import Column, Integer, String, ForeignKey, create_engine
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    from sqlalchemy.orm import declarative_base, relationship, sessionmaker
    
    Base = declarative_base()
    
    class User(Base):
        __tablename__ = "users"
        id = Column(Integer, primary_key=True)
        name = Column(String)
        posts = relationship("Post", back_populates="user")
    
    class Post(Base):
        __tablename__ = "posts"
        id = Column(Integer, primary_key=True)
        title = Column(String)
        user_id = Column(Integer, ForeignKey("users.id"))
        user = relationship("User", back_populates="posts")
    
    async def main():
        # Create optimizer
        optimizer = QueryOptimizer()
        
        # Example: Monitor query
        async with optimizer.monitor("get_users"):
            # Simulate query
            await asyncio.sleep(0.1)
        
        # Example: Batch loader
        async def load_users_by_ids(user_ids: List[int]) -> Dict[int, str]:
            print(f"Loading users: {user_ids}")
            await asyncio.sleep(0.05)
            return {uid: f"User {uid}" for uid in user_ids}
        
        loader = batch_loader(load_users_by_ids)
        
        # These will be batched into single call
        user1 = await loader.load(1)
        user2 = await loader.load(2)
        user3 = await loader.load(3)
        
        print(f"Loaded: {user1}, {user2}, {user3}")
        
        # Get metrics
        metrics = optimizer.get_metrics()
        print(f"Metrics: {metrics}")
    
    asyncio.run(main())
