import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.datastructures import Headers

from app.middleware.correlation_id import CorrelationIdMiddleware


@pytest.fixture
def app():
    """Create a test FastAPI app with the correlation ID middleware."""
    test_app = FastAPI()

    @test_app.middleware("http")
    async def correlation_middleware(request, call_next):
        middleware = CorrelationIdMiddleware(app=MagicMock())
        return await middleware.dispatch(request, call_next)

    @test_app.get("/test")
    async def test_endpoint(request: Request):
        return {
            "correlation_id": request.state.correlation_id,
            "x_correlation_id": request.headers.get("x-correlation-id"),
        }

    return test_app


def test_correlation_id_generation():
    """Test that a correlation ID is generated if not provided."""
    middleware = CorrelationIdMiddleware(app=MagicMock())

    request = MagicMock(spec=Request)
    request.headers = Headers({"host": "testserver"})
    request.state = MagicMock()

    async def mock_call_next(req):
        return MagicMock()

    import asyncio

    result = asyncio.run(middleware.dispatch(request, mock_call_next))

    assert hasattr(request.state, "correlation_id")
    assert len(request.state.correlation_id) > 0


def test_correlation_id_from_header():
    """Test that an existing correlation ID is preserved."""
    middleware = CorrelationIdMiddleware(app=MagicMock())

    request = MagicMock(spec=Request)
    request.headers = Headers(
        {"host": "testserver", "x-correlation-id": "existing-id-123"}
    )
    request.state = MagicMock()

    async def mock_call_next(req):
        return MagicMock()

    import asyncio

    result = asyncio.run(middleware.dispatch(request, mock_call_next))

    assert request.state.correlation_id == "existing-id-123"


def test_correlation_id_added_to_response():
    """Test that correlation ID is added to response headers."""
    middleware = CorrelationIdMiddleware(app=MagicMock())

    request = MagicMock(spec=Request)
    request.headers = Headers({"host": "testserver"})
    request.state = MagicMock()

    mock_response = MagicMock()
    mock_response.headers = {}

    async def mock_call_next(req):
        return mock_response

    import asyncio

    result = asyncio.run(middleware.dispatch(request, mock_call_next))

    assert "x-correlation-id" in result.headers
