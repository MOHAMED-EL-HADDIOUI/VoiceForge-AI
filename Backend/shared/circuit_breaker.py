"""
Circuit Breaker pattern for fault tolerance
Prevents cascade failures in microservices
"""
import asyncio
import time
from enum import Enum
from typing import Callable, Any, Optional
from dataclasses import dataclass, field
import logging

LOGGER = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration"""
    failure_threshold: int = 5  # Failures before opening
    success_threshold: int = 2  # Successes to close from half-open
    timeout_seconds: float = 60.0  # Time before trying again
    expected_exception: type = Exception


@dataclass
class CircuitBreakerStats:
    """Circuit breaker statistics"""
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[float] = None
    last_success_time: Optional[float] = None
    total_calls: int = 0
    total_failures: int = 0
    total_successes: int = 0


class CircuitBreaker:
    """
    Circuit Breaker implementation
    
    Usage:
        breaker = CircuitBreaker(name="external_api")
        
        @breaker
        async def call_external_api():
            return await api_client.get("/data")
    """
    
    def __init__(
        self,
        name: str,
        config: Optional[CircuitBreakerConfig] = None
    ):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self.state = CircuitState.CLOSED
        self.stats = CircuitBreakerStats()
        self._lock = asyncio.Lock()
    
    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection"""
        async with self._lock:
            self.stats.total_calls += 1
            
            # Check if circuit is open
            if self.state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    LOGGER.info(f"Circuit breaker '{self.name}' entering HALF_OPEN state")
                    self.state = CircuitState.HALF_OPEN
                else:
                    raise CircuitBreakerOpenError(
                        f"Circuit breaker '{self.name}' is OPEN. "
                        f"Service unavailable. Try again in {self._time_until_retry():.1f}s"
                    )
        
        # Execute function
        try:
            result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
            await self._on_success()
            return result
        
        except self.config.expected_exception as e:
            await self._on_failure()
            raise
    
    async def _on_success(self):
        """Handle successful call"""
        async with self._lock:
            self.stats.success_count += 1
            self.stats.total_successes += 1
            self.stats.last_success_time = time.time()
            
            if self.state == CircuitState.HALF_OPEN:
                if self.stats.success_count >= self.config.success_threshold:
                    LOGGER.info(f"Circuit breaker '{self.name}' closing after {self.stats.success_count} successes")
                    self.state = CircuitState.CLOSED
                    self.stats.failure_count = 0
                    self.stats.success_count = 0
    
    async def _on_failure(self):
        """Handle failed call"""
        async with self._lock:
            self.stats.failure_count += 1
            self.stats.total_failures += 1
            self.stats.last_failure_time = time.time()
            
            if self.state == CircuitState.HALF_OPEN:
                LOGGER.warning(f"Circuit breaker '{self.name}' opening after failure in HALF_OPEN state")
                self.state = CircuitState.OPEN
                self.stats.success_count = 0
            
            elif self.state == CircuitState.CLOSED:
                if self.stats.failure_count >= self.config.failure_threshold:
                    LOGGER.error(
                        f"Circuit breaker '{self.name}' opening after {self.stats.failure_count} failures"
                    )
                    self.state = CircuitState.OPEN
                    self.stats.success_count = 0
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to try again"""
        if self.stats.last_failure_time is None:
            return True
        
        elapsed = time.time() - self.stats.last_failure_time
        return elapsed >= self.config.timeout_seconds
    
    def _time_until_retry(self) -> float:
        """Calculate time until next retry attempt"""
        if self.stats.last_failure_time is None:
            return 0.0
        
        elapsed = time.time() - self.stats.last_failure_time
        remaining = self.config.timeout_seconds - elapsed
        return max(0.0, remaining)
    
    def get_stats(self) -> dict:
        """Get circuit breaker statistics"""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.stats.failure_count,
            "success_count": self.stats.success_count,
            "total_calls": self.stats.total_calls,
            "total_failures": self.stats.total_failures,
            "total_successes": self.stats.total_successes,
            "failure_rate": self.stats.total_failures / max(self.stats.total_calls, 1),
            "time_until_retry": self._time_until_retry() if self.state == CircuitState.OPEN else 0,
        }
    
    async def reset(self):
        """Manually reset circuit breaker"""
        async with self._lock:
            LOGGER.info(f"Circuit breaker '{self.name}' manually reset")
            self.state = CircuitState.CLOSED
            self.stats.failure_count = 0
            self.stats.success_count = 0
    
    def __call__(self, func: Callable) -> Callable:
        """Decorator usage"""
        async def wrapper(*args, **kwargs):
            return await self.call(func, *args, **kwargs)
        return wrapper


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is open"""
    pass


# Global circuit breaker registry
_circuit_breakers: dict[str, CircuitBreaker] = {}


def get_circuit_breaker(
    name: str,
    config: Optional[CircuitBreakerConfig] = None
) -> CircuitBreaker:
    """Get or create circuit breaker"""
    if name not in _circuit_breakers:
        _circuit_breakers[name] = CircuitBreaker(name, config)
    return _circuit_breakers[name]


def get_all_circuit_breakers() -> dict[str, dict]:
    """Get statistics for all circuit breakers"""
    return {
        name: breaker.get_stats()
        for name, breaker in _circuit_breakers.items()
    }
