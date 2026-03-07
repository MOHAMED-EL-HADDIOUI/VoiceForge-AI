"""
Request/Response Validation Middleware
Comprehensive validation for API requests and responses
"""
from __future__ import annotations

import json
import logging
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError

from Backend.shared.sanitization import sanitize_json_payload, sanitize_string

LOGGER = logging.getLogger("voiceforge.validation")


class ValidationConfig(BaseModel):
    """Validation configuration"""
    max_request_size: int = 10 * 1024 * 1024  # 10 MB
    max_json_depth: int = 10
    max_array_length: int = 1000
    max_string_length: int = 100000
    validate_responses: bool = True
    sanitize_json_payloads: bool = True
    sanitize_query_params: bool = True
    strict_mode: bool = False


def check_json_depth(obj: Any, max_depth: int = 10, current_depth: int = 0) -> None:
    """
    Check JSON nesting depth
    
    Args:
        obj: Object to check
        max_depth: Maximum allowed depth
        current_depth: Current depth
    
    Raises:
        ValueError: If depth exceeds maximum
    """
    if current_depth > max_depth:
        raise ValueError(f"JSON nesting depth exceeds maximum of {max_depth}")
    
    if isinstance(obj, dict):
        for value in obj.values():
            check_json_depth(value, max_depth, current_depth + 1)
    elif isinstance(obj, list):
        for item in obj:
            check_json_depth(item, max_depth, current_depth + 1)


def check_array_length(obj: Any, max_length: int = 1000) -> None:
    """
    Check array lengths recursively
    
    Args:
        obj: Object to check
        max_length: Maximum allowed array length
    
    Raises:
        ValueError: If array length exceeds maximum
    """
    if isinstance(obj, list):
        if len(obj) > max_length:
            raise ValueError(f"Array length {len(obj)} exceeds maximum of {max_length}")
        for item in obj:
            check_array_length(item, max_length)
    elif isinstance(obj, dict):
        for value in obj.values():
            check_array_length(value, max_length)


def check_string_length(obj: Any, max_length: int = 100000) -> None:
    """
    Check string lengths recursively
    
    Args:
        obj: Object to check
        max_length: Maximum allowed string length
    
    Raises:
        ValueError: If string length exceeds maximum
    """
    if isinstance(obj, str):
        if len(obj) > max_length:
            raise ValueError(f"String length {len(obj)} exceeds maximum of {max_length}")
    elif isinstance(obj, dict):
        for value in obj.values():
            check_string_length(value, max_length)
    elif isinstance(obj, list):
        for item in obj:
            check_string_length(item, max_length)


def validate_request_size(request: Request, max_size: int) -> None:
    """
    Validate request size
    
    Args:
        request: FastAPI request
        max_size: Maximum allowed size in bytes
    
    Raises:
        ValueError: If request size exceeds maximum
    """
    content_length = request.headers.get("content-length")
    if content_length:
        size = int(content_length)
        if size > max_size:
            raise ValueError(
                f"Request size {size} bytes exceeds maximum of {max_size} bytes"
            )


def validate_json_payload(
    payload: dict[str, Any],
    config: ValidationConfig,
) -> None:
    """
    Validate JSON payload
    
    Args:
        payload: JSON payload
        config: Validation configuration
    
    Raises:
        ValueError: If validation fails
    """
    # Check depth
    check_json_depth(payload, config.max_json_depth)
    
    # Check array lengths
    check_array_length(payload, config.max_array_length)
    
    # Check string lengths
    check_string_length(payload, config.max_string_length)


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError | ValidationError,
) -> JSONResponse:
    """
    Handle validation exceptions
    
    Args:
        request: FastAPI request
        exc: Validation exception
    
    Returns:
        JSON error response
    """
    errors = []
    
    for error in exc.errors():
        error_detail = {
            "loc": list(error.get("loc", [])),
            "msg": error.get("msg", "Validation error"),
            "type": error.get("type", "value_error"),
        }
        errors.append(error_detail)
    
    LOGGER.warning(
        "validation_error path=%s errors=%s",
        request.url.path,
        json.dumps(errors),
    )
    
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "message": "Request validation failed",
                "type": "validation_error",
                "code": "invalid_request",
                "details": errors,
            }
        },
    )


def add_validation_middleware(
    app: FastAPI,
    config: ValidationConfig | None = None,
) -> None:
    """
    Add validation middleware to FastAPI app
    
    Args:
        app: FastAPI application
        config: Validation configuration
    """
    config = config or ValidationConfig()
    
    # Add exception handler
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(ValidationError, validation_exception_handler)
    
    @app.middleware("http")
    async def validation_middleware(request: Request, call_next):
        if config.sanitize_query_params:
            raw_query_string = request.scope.get("query_string", b"")
            if raw_query_string:
                parsed_pairs = parse_qsl(
                    raw_query_string.decode("utf-8", errors="ignore"),
                    keep_blank_values=True,
                )
                sanitized_pairs = [
                    (
                        sanitize_string(key, max_length=128),
                        sanitize_string(value, max_length=2048),
                    )
                    for key, value in parsed_pairs
                ]
                request.scope["query_string"] = urlencode(
                    sanitized_pairs, doseq=True
                ).encode("utf-8")

        # Validate request size
        try:
            validate_request_size(request, config.max_request_size)
        except ValueError as exc:
            LOGGER.warning("request_size_exceeded path=%s error=%s", request.url.path, str(exc))
            return JSONResponse(
                status_code=413,
                content={
                    "error": {
                        "message": str(exc),
                        "type": "request_too_large",
                        "code": "payload_too_large",
                    }
                },
            )
        
        # Validate JSON payload if present
        if request.method in ["POST", "PUT", "PATCH"]:
            content_type = request.headers.get("content-type", "")
            if "application/json" in content_type:
                try:
                    # Read body
                    body = await request.body()
                    if body:
                        payload = json.loads(body)
                        validate_json_payload(payload, config)

                        sanitized_payload = payload
                        if config.sanitize_json_payloads:
                            sanitized_payload = sanitize_json_payload(payload)

                            # Replace request body so downstream handlers receive sanitized content.
                            request._body = json.dumps(  # type: ignore[attr-defined]
                                sanitized_payload
                            ).encode("utf-8")

                            async def receive() -> dict[str, Any]:
                                return {
                                    "type": "http.request",
                                    "body": request._body,  # type: ignore[attr-defined]
                                    "more_body": False,
                                }

                            request._receive = receive  # type: ignore[attr-defined]

                        # Store validated payload in request state
                        request.state.validated_payload = sanitized_payload
                except json.JSONDecodeError as exc:
                    LOGGER.warning("invalid_json path=%s error=%s", request.url.path, str(exc))
                    return JSONResponse(
                        status_code=400,
                        content={
                            "error": {
                                "message": "Invalid JSON in request body",
                                "type": "parse_error",
                                "code": "invalid_json",
                            }
                        },
                    )
                except ValueError as exc:
                    LOGGER.warning("validation_failed path=%s error=%s", request.url.path, str(exc))
                    return JSONResponse(
                        status_code=400,
                        content={
                            "error": {
                                "message": str(exc),
                                "type": "validation_error",
                                "code": "invalid_request",
                            }
                        },
                    )
        
        # Call next middleware/endpoint
        response: Response = await call_next(request)
        
        # Validate response if enabled
        if config.validate_responses and response.status_code < 400:
            try:
                # Check response size
                if hasattr(response, "body"):
                    body_size = len(response.body)
                    if body_size > config.max_request_size:
                        LOGGER.error(
                            "response_too_large path=%s size=%s",
                            request.url.path,
                            body_size,
                        )
            except Exception as exc:
                LOGGER.error("response_validation_error path=%s error=%s", request.url.path, str(exc))
        
        return response


def validate_field(
    value: Any,
    field_name: str,
    *,
    required: bool = False,
    min_length: int | None = None,
    max_length: int | None = None,
    min_value: float | None = None,
    max_value: float | None = None,
    pattern: str | None = None,
) -> None:
    """
    Validate a single field
    
    Args:
        value: Field value
        field_name: Field name
        required: Whether field is required
        min_length: Minimum length for strings/arrays
        max_length: Maximum length for strings/arrays
        min_value: Minimum value for numbers
        max_value: Maximum value for numbers
        pattern: Regex pattern for strings
    
    Raises:
        ValueError: If validation fails
    """
    # Check required
    if required and value is None:
        raise ValueError(f"{field_name} is required")
    
    if value is None:
        return
    
    # Check string/array length
    if isinstance(value, (str, list)):
        length = len(value)
        if min_length is not None and length < min_length:
            raise ValueError(
                f"{field_name} length {length} is less than minimum {min_length}"
            )
        if max_length is not None and length > max_length:
            raise ValueError(
                f"{field_name} length {length} exceeds maximum {max_length}"
            )
    
    # Check numeric value
    if isinstance(value, (int, float)):
        if min_value is not None and value < min_value:
            raise ValueError(
                f"{field_name} value {value} is less than minimum {min_value}"
            )
        if max_value is not None and value > max_value:
            raise ValueError(
                f"{field_name} value {value} exceeds maximum {max_value}"
            )
    
    # Check pattern
    if pattern and isinstance(value, str):
        import re
        if not re.match(pattern, value):
            raise ValueError(f"{field_name} does not match required pattern")


# Example usage:
"""
from fastapi import FastAPI, Request
from Backend.shared.validation import (
    ValidationConfig,
    add_validation_middleware,
    validate_field,
)

app = FastAPI()

# Add validation middleware
config = ValidationConfig(
    max_request_size=5 * 1024 * 1024,  # 5 MB
    max_json_depth=5,
    max_array_length=500,
    validate_responses=True,
)
add_validation_middleware(app, config)

@app.post("/users")
async def create_user(request: Request):
    # Access validated payload
    payload = getattr(request.state, 'validated_payload', {})
    
    # Additional field validation
    validate_field(
        payload.get("email"),
        "email",
        required=True,
        pattern=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
    )
    
    validate_field(
        payload.get("age"),
        "age",
        min_value=0,
        max_value=150,
    )
    
    return {"user": payload}
"""
