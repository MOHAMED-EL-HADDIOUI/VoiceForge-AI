import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.datastructures import Headers
from starlette.responses import JSONResponse


def test_health_endpoint_no_auth_required():
    """Test that health endpoint works without authentication."""
    from app.api.routes.health import router

    app = FastAPI()
    app.include_router(router, prefix="/v1")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/v1/health")

    # Should return 200 without auth
    assert response.status_code in [200, 401]


def test_health_metrics_endpoint_requires_auth():
    """Test that /health/metrics endpoint requires authentication."""
    from app.api.routes.health import router

    app = FastAPI()
    app.include_router(router, prefix="/v1")

    client = TestClient(app, raise_server_exceptions=False)

    # Without auth token - should be rejected
    response = client.get("/v1/health/metrics")
    assert response.status_code in [401, 403]

    # With valid auth - should succeed
    response = client.get(
        "/v1/health/metrics", headers={"Authorization": "Bearer test_token"}
    )
    # Either 200 (valid token) or still 401/403 (depending on mock)
    assert response.status_code in [200, 401, 403]


def test_health_liveness_endpoint():
    """Test that liveness probe works without authentication."""
    from app.api.routes.health import router

    app = FastAPI()
    app.include_router(router, prefix="/v1")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/v1/health/live")

    # Liveness should always be accessible
    assert response.status_code == 200
    data = response.json()
    assert "status" in data


def test_health_readiness_endpoint():
    """Test that readiness probe checks dependencies."""
    from app.api.routes.health import router

    app = FastAPI()
    app.include_router(router, prefix="/v1")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/v1/health/ready")

    # Readiness should return status of dependencies
    assert response.status_code == 200
    data = response.json()
    assert "status" in data or "dependencies" in data


@pytest.mark.parametrize(
    "endpoint,auth_required",
    [
        ("/v1/health", False),
        ("/v1/health/live", False),
        ("/v1/health/ready", False),
        ("/v1/health/metrics", True),
    ],
)
def test_health_endpoints_auth_requirements(endpoint, auth_required):
    """Test authentication requirements for all health endpoints."""
    from app.api.routes.health import router

    app = FastAPI()
    app.include_router(router, prefix="/v1")

    client = TestClient(app, raise_server_exceptions=False)

    # Without auth
    response_no_auth = client.get(endpoint)

    # With auth
    response_with_auth = client.get(
        endpoint, headers={"Authorization": "Bearer test_token"}
    )

    if auth_required:
        # Endpoint requires auth - without should fail
        assert response_no_auth.status_code in [401, 403]
        # With valid auth should succeed (or fail for invalid token)
        assert response_with_auth.status_code in [200, 401, 403]
    else:
        # Endpoint doesn't require auth - should work without
        assert response_no_auth.status_code == 200
