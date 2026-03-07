"""Shared API security setup for VoiceForge services."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import FastAPI

from Backend.shared.rate_limiting import (
    EndpointRateLimiter,
    RateLimitConfig,
    RateLimitStrategy,
    add_rate_limiting_middleware,
)
from Backend.shared.validation import ValidationConfig, add_validation_middleware


@dataclass(slots=True)
class APISecurityConfig:
    """Configures request validation/sanitization + endpoint-wide rate limiting."""

    rate_limit_enabled: bool = True
    rate_limit_requests: int = 120
    rate_limit_window_seconds: float = 60.0
    rate_limit_strategy: RateLimitStrategy = RateLimitStrategy.SLIDING_WINDOW

    max_request_size: int = 10 * 1024 * 1024
    max_json_depth: int = 10
    max_array_length: int = 1000
    max_string_length: int = 100_000
    validate_responses: bool = True
    sanitize_json_payloads: bool = True
    sanitize_query_params: bool = True
    strict_mode: bool = False


def apply_api_security(app: FastAPI, config: APISecurityConfig | None = None) -> None:
    """Apply baseline OWASP-style API security controls to a FastAPI app."""
    if getattr(app.state, "_api_security_applied", False):
        return

    cfg = config or APISecurityConfig()

    add_validation_middleware(
        app,
        ValidationConfig(
            max_request_size=cfg.max_request_size,
            max_json_depth=cfg.max_json_depth,
            max_array_length=cfg.max_array_length,
            max_string_length=cfg.max_string_length,
            validate_responses=cfg.validate_responses,
            sanitize_json_payloads=cfg.sanitize_json_payloads,
            sanitize_query_params=cfg.sanitize_query_params,
            strict_mode=cfg.strict_mode,
        ),
    )

    if cfg.rate_limit_enabled:
        limiter = EndpointRateLimiter()
        limiter.add_limit(
            "/*",
            RateLimitConfig(
                requests=cfg.rate_limit_requests,
                window_seconds=cfg.rate_limit_window_seconds,
                strategy=cfg.rate_limit_strategy,
            ),
        )
        add_rate_limiting_middleware(app, limiter)

    app.state._api_security_applied = True

