"""
Graceful Shutdown Handler
Ensures clean shutdown of services and connections
"""
from __future__ import annotations

import asyncio
import logging
import signal
import sys
from typing import Any, Callable, Coroutine

LOGGER = logging.getLogger("voiceforge.shutdown")


class GracefulShutdown:
    """Graceful shutdown handler"""
    
    def __init__(self, timeout_seconds: float = 30.0):
        """
        Initialize graceful shutdown handler
        
        Args:
            timeout_seconds: Maximum time to wait for shutdown
        """
        self.timeout_seconds = timeout_seconds
        self.shutdown_handlers: list[tuple[str, Callable[[], Coroutine[Any, Any, None]]]] = []
        self.is_shutting_down = False
        self._shutdown_event = asyncio.Event()
    
    def register(
        self,
        name: str,
        handler: Callable[[], Coroutine[Any, Any, None]],
    ) -> None:
        """
        Register a shutdown handler
        
        Args:
            name: Handler name
            handler: Async function to call on shutdown
        """
        self.shutdown_handlers.append((name, handler))
        LOGGER.info(f"registered_shutdown_handler name={name}")
    
    async def shutdown(self) -> None:
        """Execute graceful shutdown"""
        if self.is_shutting_down:
            LOGGER.warning("shutdown_already_in_progress")
            return
        
        self.is_shutting_down = True
        LOGGER.info("graceful_shutdown_initiated")
        
        # Execute all handlers with timeout
        for name, handler in self.shutdown_handlers:
            try:
                LOGGER.info(f"executing_shutdown_handler name={name}")
                await asyncio.wait_for(
                    handler(),
                    timeout=self.timeout_seconds / len(self.shutdown_handlers),
                )
                LOGGER.info(f"shutdown_handler_completed name={name}")
            except asyncio.TimeoutError:
                LOGGER.error(f"shutdown_handler_timeout name={name}")
            except Exception as exc:
                LOGGER.exception(f"shutdown_handler_error name={name} error={exc}")
        
        LOGGER.info("graceful_shutdown_completed")
        self._shutdown_event.set()
    
    async def wait_for_shutdown(self) -> None:
        """Wait for shutdown to complete"""
        await self._shutdown_event.wait()
    
    def setup_signal_handlers(self) -> None:
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum: int, frame: Any) -> None:
            """Handle shutdown signals"""
            signal_name = signal.Signals(signum).name
            LOGGER.info(f"received_shutdown_signal signal={signal_name}")
            
            # Create task to run shutdown
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(self.shutdown())
            else:
                asyncio.run(self.shutdown())
        
        # Register signal handlers
        signal.signal(signal.SIGTERM, signal_handler)
        signal.signal(signal.SIGINT, signal_handler)
        
        if sys.platform != "win32":
            signal.signal(signal.SIGHUP, signal_handler)
        
        LOGGER.info("signal_handlers_registered")


async def close_database_connections(db_engine: Any) -> None:
    """Close database connections"""
    try:
        LOGGER.info("closing_database_connections")
        await db_engine.dispose()
        LOGGER.info("database_connections_closed")
    except Exception as exc:
        LOGGER.error(f"error_closing_database error={exc}")


async def close_redis_connections(redis_client: Any) -> None:
    """Close Redis connections"""
    try:
        LOGGER.info("closing_redis_connections")
        await redis_client.close()
        LOGGER.info("redis_connections_closed")
    except Exception as exc:
        LOGGER.error(f"error_closing_redis error={exc}")


async def close_http_clients(*clients: Any) -> None:
    """Close HTTP clients"""
    for client in clients:
        try:
            LOGGER.info("closing_http_client")
            await client.aclose()
            LOGGER.info("http_client_closed")
        except Exception as exc:
            LOGGER.error(f"error_closing_http_client error={exc}")


async def stop_background_tasks(*tasks: asyncio.Task) -> None:
    """Stop background tasks"""
    for task in tasks:
        if not task.done():
            try:
                LOGGER.info("cancelling_background_task")
                task.cancel()
                await task
            except asyncio.CancelledError:
                LOGGER.info("background_task_cancelled")
            except Exception as exc:
                LOGGER.error(f"error_stopping_background_task error={exc}")


async def drain_request_queue(
    queue: asyncio.Queue,
    timeout_seconds: float = 10.0,
) -> None:
    """Drain request queue"""
    try:
        LOGGER.info("draining_request_queue")
        start_time = asyncio.get_event_loop().time()
        
        while not queue.empty():
            # Check timeout
            if asyncio.get_event_loop().time() - start_time > timeout_seconds:
                LOGGER.warning("queue_drain_timeout")
                break
            
            try:
                await asyncio.wait_for(queue.get(), timeout=0.1)
                queue.task_done()
            except asyncio.TimeoutError:
                break
        
        LOGGER.info("request_queue_drained")
    except Exception as exc:
        LOGGER.error(f"error_draining_queue error={exc}")


async def wait_for_active_requests(
    active_requests: set[asyncio.Task],
    timeout_seconds: float = 15.0,
) -> None:
    """Wait for active requests to complete"""
    if not active_requests:
        return
    
    try:
        LOGGER.info(f"waiting_for_active_requests count={len(active_requests)}")
        await asyncio.wait_for(
            asyncio.gather(*active_requests, return_exceptions=True),
            timeout=timeout_seconds,
        )
        LOGGER.info("active_requests_completed")
    except asyncio.TimeoutError:
        LOGGER.warning("active_requests_timeout")
        # Cancel remaining requests
        for task in active_requests:
            if not task.done():
                task.cancel()


class ShutdownMiddleware:
    """Middleware to handle requests during shutdown"""
    
    def __init__(self, shutdown_handler: GracefulShutdown):
        self.shutdown_handler = shutdown_handler
    
    async def __call__(self, request, call_next):
        """Process request"""
        from fastapi import Response
        from fastapi.responses import JSONResponse
        
        # Reject new requests during shutdown
        if self.shutdown_handler.is_shutting_down:
            LOGGER.warning("rejecting_request_during_shutdown path=%s", request.url.path)
            return JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "message": "Service is shutting down",
                        "type": "service_unavailable",
                        "code": "shutting_down",
                    }
                },
                headers={"Connection": "close"},
            )
        
        # Process request normally
        response: Response = await call_next(request)
        
        # Add shutdown hint header if shutting down
        if self.shutdown_handler.is_shutting_down:
            response.headers["Connection"] = "close"
        
        return response


# Example usage:
"""
from fastapi import FastAPI
from Backend.shared.shutdown import (
    GracefulShutdown,
    ShutdownMiddleware,
    close_database_connections,
    close_redis_connections,
)

app = FastAPI()
shutdown_handler = GracefulShutdown(timeout_seconds=30.0)

# Register shutdown handlers
shutdown_handler.register(
    "database",
    lambda: close_database_connections(db_engine),
)

shutdown_handler.register(
    "redis",
    lambda: close_redis_connections(redis_client),
)

# Add middleware
app.add_middleware(ShutdownMiddleware, shutdown_handler=shutdown_handler)

# Setup signal handlers
shutdown_handler.setup_signal_handlers()

# In lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    yield
    # Shutdown
    await shutdown_handler.shutdown()
"""
