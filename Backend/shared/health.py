"""
Enhanced Health Check System
Comprehensive health checks for services and dependencies
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Callable, Coroutine

LOGGER = logging.getLogger("voiceforge.health")


class HealthStatus(str, Enum):
    """Health check status"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class HealthCheckResult:
    """Result of a health check"""
    name: str
    status: HealthStatus
    message: str | None = None
    duration_ms: float = 0.0
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "duration_ms": round(self.duration_ms, 2),
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }


@dataclass
class SystemHealth:
    """Overall system health"""
    status: HealthStatus
    checks: list[HealthCheckResult]
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    uptime_seconds: float = 0.0
    version: str | None = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary"""
        return {
            "status": self.status.value,
            "timestamp": self.timestamp.isoformat(),
            "uptime_seconds": round(self.uptime_seconds, 2),
            "version": self.version,
            "checks": [check.to_dict() for check in self.checks],
        }


class HealthCheck:
    """Individual health check"""
    
    def __init__(
        self,
        name: str,
        check_fn: Callable[[], Coroutine[Any, Any, tuple[HealthStatus, str | None, dict[str, Any]]]],
        timeout_seconds: float = 5.0,
        critical: bool = True,
    ):
        """
        Initialize health check
        
        Args:
            name: Check name
            check_fn: Async function that returns (status, message, metadata)
            timeout_seconds: Timeout for check
            critical: Whether check is critical for overall health
        """
        self.name = name
        self.check_fn = check_fn
        self.timeout_seconds = timeout_seconds
        self.critical = critical
    
    async def run(self) -> HealthCheckResult:
        """Run health check"""
        started = time.perf_counter()
        
        try:
            # Run check with timeout
            status, message, metadata = await asyncio.wait_for(
                self.check_fn(),
                timeout=self.timeout_seconds,
            )
            
            duration_ms = (time.perf_counter() - started) * 1000
            
            return HealthCheckResult(
                name=self.name,
                status=status,
                message=message,
                duration_ms=duration_ms,
                metadata=metadata,
            )
        except asyncio.TimeoutError:
            duration_ms = (time.perf_counter() - started) * 1000
            LOGGER.warning(f"health_check_timeout check={self.name}")
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Check timed out after {self.timeout_seconds}s",
                duration_ms=duration_ms,
            )
        except Exception as exc:
            duration_ms = (time.perf_counter() - started) * 1000
            LOGGER.exception(f"health_check_error check={self.name}")
            return HealthCheckResult(
                name=self.name,
                status=HealthStatus.UNHEALTHY,
                message=f"Check failed: {exc}",
                duration_ms=duration_ms,
            )


class HealthCheckRegistry:
    """Registry for health checks"""
    
    def __init__(self, version: str | None = None):
        self.checks: list[HealthCheck] = []
        self.version = version
        self.started_at = datetime.now(UTC)
    
    def register(
        self,
        name: str,
        check_fn: Callable[[], Coroutine[Any, Any, tuple[HealthStatus, str | None, dict[str, Any]]]],
        timeout_seconds: float = 5.0,
        critical: bool = True,
    ) -> None:
        """Register a health check"""
        check = HealthCheck(name, check_fn, timeout_seconds, critical)
        self.checks.append(check)
        LOGGER.info(f"registered_health_check name={name} critical={critical}")
    
    async def run_all(self) -> SystemHealth:
        """Run all health checks"""
        # Run all checks concurrently
        results = await asyncio.gather(
            *[check.run() for check in self.checks],
            return_exceptions=False,
        )
        
        # Determine overall status
        overall_status = HealthStatus.HEALTHY
        
        for check, result in zip(self.checks, results):
            if check.critical:
                if result.status == HealthStatus.UNHEALTHY:
                    overall_status = HealthStatus.UNHEALTHY
                    break
                elif result.status == HealthStatus.DEGRADED and overall_status == HealthStatus.HEALTHY:
                    overall_status = HealthStatus.DEGRADED
        
        # Calculate uptime
        uptime = (datetime.now(UTC) - self.started_at).total_seconds()
        
        return SystemHealth(
            status=overall_status,
            checks=results,
            uptime_seconds=uptime,
            version=self.version,
        )
    
    async def run_check(self, name: str) -> HealthCheckResult | None:
        """Run a specific health check"""
        for check in self.checks:
            if check.name == name:
                return await check.run()
        return None


# Common health check functions

async def check_database(db_engine: Any) -> tuple[HealthStatus, str | None, dict[str, Any]]:
    """Check database connectivity"""
    try:
        # Try to execute a simple query
        async with db_engine.connect() as conn:
            await conn.execute("SELECT 1")
        
        return HealthStatus.HEALTHY, "Database is accessible", {}
    except Exception as exc:
        return HealthStatus.UNHEALTHY, f"Database error: {exc}", {}


async def check_redis(redis_client: Any) -> tuple[HealthStatus, str | None, dict[str, Any]]:
    """Check Redis connectivity"""
    try:
        await redis_client.ping()
        return HealthStatus.HEALTHY, "Redis is accessible", {}
    except Exception as exc:
        return HealthStatus.UNHEALTHY, f"Redis error: {exc}", {}


async def check_external_service(
    url: str,
    timeout: float = 3.0,
) -> tuple[HealthStatus, str | None, dict[str, Any]]:
    """Check external service availability"""
    import httpx
    
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url)
            
            if response.status_code < 500:
                return HealthStatus.HEALTHY, f"Service responded with {response.status_code}", {
                    "status_code": response.status_code,
                }
            else:
                return HealthStatus.DEGRADED, f"Service returned {response.status_code}", {
                    "status_code": response.status_code,
                }
    except Exception as exc:
        return HealthStatus.UNHEALTHY, f"Service unreachable: {exc}", {}


async def check_disk_space(
    path: str = "/",
    min_free_gb: float = 1.0,
) -> tuple[HealthStatus, str | None, dict[str, Any]]:
    """Check disk space"""
    import shutil
    
    try:
        stat = shutil.disk_usage(path)
        free_gb = stat.free / (1024 ** 3)
        total_gb = stat.total / (1024 ** 3)
        used_percent = (stat.used / stat.total) * 100
        
        metadata = {
            "free_gb": round(free_gb, 2),
            "total_gb": round(total_gb, 2),
            "used_percent": round(used_percent, 2),
        }
        
        if free_gb < min_free_gb:
            return HealthStatus.UNHEALTHY, f"Low disk space: {free_gb:.2f} GB free", metadata
        elif free_gb < min_free_gb * 2:
            return HealthStatus.DEGRADED, f"Disk space running low: {free_gb:.2f} GB free", metadata
        else:
            return HealthStatus.HEALTHY, f"Disk space OK: {free_gb:.2f} GB free", metadata
    except Exception as exc:
        return HealthStatus.UNKNOWN, f"Could not check disk space: {exc}", {}


async def check_memory(
    max_usage_percent: float = 90.0,
) -> tuple[HealthStatus, str | None, dict[str, Any]]:
    """Check memory usage"""
    try:
        import psutil
        
        memory = psutil.virtual_memory()
        used_percent = memory.percent
        available_gb = memory.available / (1024 ** 3)
        
        metadata = {
            "used_percent": round(used_percent, 2),
            "available_gb": round(available_gb, 2),
            "total_gb": round(memory.total / (1024 ** 3), 2),
        }
        
        if used_percent > max_usage_percent:
            return HealthStatus.UNHEALTHY, f"High memory usage: {used_percent:.1f}%", metadata
        elif used_percent > max_usage_percent * 0.8:
            return HealthStatus.DEGRADED, f"Memory usage elevated: {used_percent:.1f}%", metadata
        else:
            return HealthStatus.HEALTHY, f"Memory usage OK: {used_percent:.1f}%", metadata
    except ImportError:
        return HealthStatus.UNKNOWN, "psutil not installed", {}
    except Exception as exc:
        return HealthStatus.UNKNOWN, f"Could not check memory: {exc}", {}


# Example usage:
"""
from fastapi import FastAPI
from Backend.shared.health import (
    HealthCheckRegistry,
    HealthStatus,
    check_database,
    check_redis,
)

app = FastAPI()
health_registry = HealthCheckRegistry(version="1.0.0")

# Register health checks
health_registry.register(
    "database",
    lambda: check_database(db_engine),
    timeout_seconds=3.0,
    critical=True,
)

health_registry.register(
    "redis",
    lambda: check_redis(redis_client),
    timeout_seconds=2.0,
    critical=False,
)

@app.get("/health")
async def health():
    system_health = await health_registry.run_all()
    return system_health.to_dict()

@app.get("/health/{check_name}")
async def health_check(check_name: str):
    result = await health_registry.run_check(check_name)
    if result is None:
        return {"error": "Check not found"}, 404
    return result.to_dict()
"""
