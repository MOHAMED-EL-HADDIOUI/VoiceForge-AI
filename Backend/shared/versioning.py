"""
API Versioning Strategy
Supports URL-based and header-based versioning
"""
from __future__ import annotations

import re
from typing import Callable

from fastapi import FastAPI, Request, Response
from fastapi.routing import APIRoute


class APIVersion:
    """API version representation"""
    
    def __init__(self, major: int, minor: int = 0, patch: int = 0):
        self.major = major
        self.minor = minor
        self.patch = patch
    
    def __str__(self) -> str:
        return f"v{self.major}.{self.minor}.{self.patch}"
    
    def __repr__(self) -> str:
        return f"APIVersion({self.major}, {self.minor}, {self.patch})"
    
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, APIVersion):
            return False
        return (self.major, self.minor, self.patch) == (other.major, other.minor, other.patch)
    
    def __lt__(self, other: APIVersion) -> bool:
        return (self.major, self.minor, self.patch) < (other.major, other.minor, other.patch)
    
    def __le__(self, other: APIVersion) -> bool:
        return self < other or self == other
    
    def __gt__(self, other: APIVersion) -> bool:
        return not self <= other
    
    def __ge__(self, other: APIVersion) -> bool:
        return not self < other
    
    @classmethod
    def from_string(cls, version_str: str) -> APIVersion:
        """Parse version from string like 'v1.2.3' or '1.2.3'"""
        version_str = version_str.strip().lower()
        if version_str.startswith('v'):
            version_str = version_str[1:]
        
        parts = version_str.split('.')
        major = int(parts[0]) if len(parts) > 0 else 1
        minor = int(parts[1]) if len(parts) > 1 else 0
        patch = int(parts[2]) if len(parts) > 2 else 0
        
        return cls(major, minor, patch)


def extract_version_from_path(path: str) -> tuple[APIVersion | None, str]:
    """
    Extract version from URL path
    
    Args:
        path: URL path like '/v1/users' or '/api/v2/users'
    
    Returns:
        Tuple of (version, path_without_version)
    """
    # Match patterns like /v1/, /v1.2/, /v1.2.3/, /api/v1/, etc.
    pattern = r'^(/api)?/v(\d+)(?:\.(\d+))?(?:\.(\d+))?(/.*)?$'
    match = re.match(pattern, path)
    
    if not match:
        return None, path
    
    _, major, minor, patch, remaining = match.groups()
    
    version = APIVersion(
        major=int(major),
        minor=int(minor) if minor else 0,
        patch=int(patch) if patch else 0,
    )
    
    # Reconstruct path without version
    remaining_path = remaining if remaining else '/'
    
    return version, remaining_path


def extract_version_from_header(request: Request, header_name: str = "X-API-Version") -> APIVersion | None:
    """
    Extract version from request header
    
    Args:
        request: FastAPI request
        header_name: Header name to check
    
    Returns:
        APIVersion or None
    """
    version_str = request.headers.get(header_name)
    if not version_str:
        return None
    
    try:
        return APIVersion.from_string(version_str)
    except (ValueError, IndexError):
        return None


def get_api_version(
    request: Request,
    default_version: APIVersion | None = None,
    header_name: str = "X-API-Version",
) -> APIVersion:
    """
    Get API version from request (path or header)
    
    Priority:
    1. URL path version (/v1/endpoint)
    2. Header version (X-API-Version: v1.0.0)
    3. Default version
    
    Args:
        request: FastAPI request
        default_version: Default version if none specified
        header_name: Header name to check
    
    Returns:
        APIVersion
    """
    # Try path first
    path_version, _ = extract_version_from_path(request.url.path)
    if path_version:
        return path_version
    
    # Try header
    header_version = extract_version_from_header(request, header_name)
    if header_version:
        return header_version
    
    # Use default
    return default_version or APIVersion(1, 0, 0)


class VersionedAPIRoute(APIRoute):
    """API route with version support"""
    
    def __init__(
        self,
        path: str,
        endpoint: Callable,
        *,
        min_version: APIVersion | None = None,
        max_version: APIVersion | None = None,
        deprecated_version: APIVersion | None = None,
        **kwargs,
    ):
        super().__init__(path, endpoint, **kwargs)
        self.min_version = min_version
        self.max_version = max_version
        self.deprecated_version = deprecated_version


def add_version_middleware(
    app: FastAPI,
    default_version: APIVersion | None = None,
    header_name: str = "X-API-Version",
) -> None:
    """
    Add versioning middleware to FastAPI app
    
    Args:
        app: FastAPI application
        default_version: Default API version
        header_name: Header name for version
    """
    @app.middleware("http")
    async def version_middleware(request: Request, call_next):
        # Extract version
        version = get_api_version(request, default_version, header_name)
        
        # Store in request state
        request.state.api_version = version
        
        # Call next middleware/endpoint
        response: Response = await call_next(request)
        
        # Add version to response headers
        response.headers["X-API-Version"] = str(version)
        
        return response


def require_version(
    min_version: APIVersion | None = None,
    max_version: APIVersion | None = None,
) -> Callable:
    """
    Decorator to require specific API version
    
    Args:
        min_version: Minimum required version
        max_version: Maximum allowed version
    
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        async def wrapper(request: Request, *args, **kwargs):
            from fastapi import HTTPException
            
            version = getattr(request.state, 'api_version', APIVersion(1, 0, 0))
            
            if min_version and version < min_version:
                raise HTTPException(
                    status_code=400,
                    detail=f"API version {version} is too old. Minimum version is {min_version}",
                )
            
            if max_version and version > max_version:
                raise HTTPException(
                    status_code=400,
                    detail=f"API version {version} is not supported. Maximum version is {max_version}",
                )
            
            return await func(request, *args, **kwargs)
        
        return wrapper
    
    return decorator


def deprecated_version(deprecated_in: APIVersion, removed_in: APIVersion | None = None) -> Callable:
    """
    Decorator to mark endpoint as deprecated in specific version
    
    Args:
        deprecated_in: Version where endpoint was deprecated
        removed_in: Version where endpoint will be removed
    
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        async def wrapper(request: Request, *args, **kwargs):
            import warnings
            
            version = getattr(request.state, 'api_version', APIVersion(1, 0, 0))
            
            if version >= deprecated_in:
                message = f"This endpoint is deprecated as of version {deprecated_in}"
                if removed_in:
                    message += f" and will be removed in version {removed_in}"
                
                warnings.warn(message, DeprecationWarning, stacklevel=2)
                
                # Add deprecation header
                response = await func(request, *args, **kwargs)
                if hasattr(response, 'headers'):
                    response.headers["X-API-Deprecated"] = "true"
                    response.headers["X-API-Deprecated-Since"] = str(deprecated_in)
                    if removed_in:
                        response.headers["X-API-Removed-In"] = str(removed_in)
                
                return response
            
            return await func(request, *args, **kwargs)
        
        return wrapper
    
    return decorator


# Example usage:
"""
from fastapi import FastAPI, Request
from Backend.shared.versioning import (
    APIVersion,
    add_version_middleware,
    require_version,
    deprecated_version,
)

app = FastAPI()

# Add versioning middleware
add_version_middleware(app, default_version=APIVersion(1, 0, 0))

# Endpoint available in all versions
@app.get("/v1/users")
async def get_users_v1():
    return {"users": []}

# Endpoint requiring minimum version
@app.get("/v2/users")
@require_version(min_version=APIVersion(2, 0, 0))
async def get_users_v2(request: Request):
    return {"users": [], "version": str(request.state.api_version)}

# Deprecated endpoint
@app.get("/v1/old-endpoint")
@deprecated_version(
    deprecated_in=APIVersion(1, 5, 0),
    removed_in=APIVersion(2, 0, 0)
)
async def old_endpoint():
    return {"message": "This endpoint is deprecated"}
"""
