from __future__ import annotations

import asyncio
import hashlib
import secrets
import time
from datetime import UTC, datetime

from redis.asyncio import Redis

from app.core.config import APIKeyPolicy


def _normalize_identifier_part(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None


def build_auth_identifier(*, api_key: str | None = None, kid: str | None = None) -> str:
    normalized_kid = _normalize_identifier_part(kid)
    if normalized_kid:
        return f"kid:{normalized_kid}"

    normalized_api_key = _normalize_identifier_part(api_key)
    if not normalized_api_key:
        raise ValueError("Either api_key or kid must be provided")
    fingerprint = hashlib.sha256(normalized_api_key.encode("utf-8")).hexdigest()[:16]
    return f"key:{fingerprint}"


class APIKeyRegistry:
    def __init__(
        self,
        *,
        policies: dict[str, APIKeyPolicy],
        redis_url: str,
        cache_ttl_seconds: int = 15,
        redis_prefix: str = "voiceforge:auth",
    ) -> None:
        self._policies = policies
        self._redis_url = redis_url
        self._cache_ttl_seconds = cache_ttl_seconds
        self._redis_prefix = redis_prefix
        self._policy_by_kid: dict[str, str] = {
            policy.kid: api_key
            for api_key, policy in policies.items()
            if policy.kid
        }

        self._redis: Redis | None = None
        self._revoked_cache: dict[str, tuple[bool, float]] = {}
        self._expiry_cache: dict[str, tuple[datetime | None, float]] = {}
        self._local_revoked_overrides: dict[str, bool] = {}
        self._local_expiry_overrides: dict[str, datetime | None] = {}
        self._policy_lock = asyncio.Lock()

    @property
    def policies(self) -> dict[str, APIKeyPolicy]:
        return self._policies

    async def connect(self) -> None:
        try:
            self._redis = Redis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=0.25,
                socket_timeout=0.25,
            )
            await asyncio.wait_for(self._redis.ping(), timeout=0.25)
        except Exception:
            self._redis = None

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.close()

    def get_policy(self, api_key: str) -> APIKeyPolicy | None:
        return self._policies.get(api_key)

    def resolve_key_by_kid(self, key_id: str) -> str | None:
        return self._policy_by_kid.get(key_id)

    def build_identifier(self, *, api_key: str | None, key_id: str | None) -> str:
        normalized_key_id = _normalize_identifier_part(key_id)
        if normalized_key_id:
            return build_auth_identifier(kid=normalized_key_id)

        normalized_api_key = _normalize_identifier_part(api_key)
        if not normalized_api_key:
            raise ValueError("Either api_key or kid must be provided")

        policy = self.get_policy(normalized_api_key)
        if policy is not None and policy.kid:
            return build_auth_identifier(kid=policy.kid)

        return build_auth_identifier(api_key=normalized_api_key)

    async def is_revoked(self, *, api_key: str, policy: APIKeyPolicy) -> bool:
        identifier = build_auth_identifier(api_key=api_key, kid=policy.kid)
        revoked = await self.get_runtime_revoked(identifier=identifier)
        return policy.revoked or revoked

    async def is_expired(self, *, api_key: str, policy: APIKeyPolicy) -> bool:
        identifier = build_auth_identifier(api_key=api_key, kid=policy.kid)
        expiration = await self.get_runtime_expiration(identifier=identifier)
        expiration = expiration or policy.expires_at

        if expiration is None:
            return False
        return datetime.now(UTC) >= expiration

    async def get_runtime_revoked(self, *, identifier: str) -> bool:
        local_override = self._local_revoked_overrides.get(identifier)
        if local_override is not None:
            return local_override

        cache_key = f"revoked:{identifier}"
        cached = self._get_cached(self._revoked_cache, cache_key)
        if cached is not None:
            return cached

        revoked = await self._read_revoked_from_redis(identifier)
        self._set_cached(self._revoked_cache, cache_key, revoked)
        return revoked

    async def get_runtime_expiration(self, *, identifier: str) -> datetime | None:
        if identifier in self._local_expiry_overrides:
            return self._local_expiry_overrides[identifier]

        cache_key = f"expires:{identifier}"
        cached = self._get_cached(self._expiry_cache, cache_key)
        if cached is not None:
            return cached

        expiration = await self._read_expiration_from_redis(identifier)
        self._set_cached(self._expiry_cache, cache_key, expiration)
        return expiration

    async def get_effective_state(
        self,
        *,
        api_key: str | None,
        key_id: str | None,
    ) -> dict[str, object]:
        normalized_key_id = _normalize_identifier_part(key_id)
        normalized_api_key = _normalize_identifier_part(api_key)

        resolved_key: str | None = None
        policy: APIKeyPolicy | None = None

        if normalized_key_id:
            mapped_key = self.resolve_key_by_kid(normalized_key_id)
            if mapped_key:
                resolved_key = mapped_key
                policy = self.get_policy(mapped_key)
        elif normalized_api_key:
            resolved_key = normalized_api_key
            policy = self.get_policy(normalized_api_key)

        effective_kid = normalized_key_id or (policy.kid if policy else None)
        identifier = build_auth_identifier(api_key=resolved_key, kid=effective_kid)

        runtime_revoked = await self.get_runtime_revoked(identifier=identifier)
        runtime_expiration = await self.get_runtime_expiration(identifier=identifier)

        static_revoked = policy.revoked if policy else False
        static_expiration = policy.expires_at if policy else None

        revoked = static_revoked or runtime_revoked
        expires_at = runtime_expiration or static_expiration
        expired = expires_at is not None and datetime.now(UTC) >= expires_at

        return {
            "identifier": identifier,
            "revoked": revoked,
            "expires_at": expires_at,
            "expired": expired,
        }

    async def create_key(
        self,
        *,
        scopes: list[str] | None = None,
        key_id: str | None = None,
        expires_at: datetime | None = None,
    ) -> tuple[str, APIKeyPolicy]:
        normalized_key_id = _normalize_identifier_part(key_id)
        normalized_scopes: list[str] = []
        for scope in scopes or []:
            cleaned = scope.strip().lower()
            if cleaned and cleaned not in normalized_scopes:
                normalized_scopes.append(cleaned)
        effective_scopes = frozenset(normalized_scopes or {"*"})
        normalized_expiration = self._normalize_datetime(expires_at)

        async with self._policy_lock:
            if normalized_key_id and normalized_key_id in self._policy_by_kid:
                raise ValueError("key_id already exists")

            api_key: str | None = None
            for _ in range(16):
                candidate = f"vfk_{secrets.token_urlsafe(32)}"
                if candidate not in self._policies:
                    api_key = candidate
                    break
            if api_key is None:
                raise RuntimeError("failed to generate unique api_key")

            policy = APIKeyPolicy(
                scopes=effective_scopes,
                kid=normalized_key_id,
                expires_at=normalized_expiration,
                revoked=False,
            )
            self._policies[api_key] = policy
            if normalized_key_id:
                self._policy_by_kid[normalized_key_id] = api_key

        return api_key, policy

    async def list_key_states(self) -> list[dict[str, object]]:
        async with self._policy_lock:
            entries = list(self._policies.items())

        output: list[dict[str, object]] = []
        for api_key, policy in entries:
            identifier = build_auth_identifier(api_key=api_key, kid=policy.kid)
            runtime_revoked = await self.get_runtime_revoked(identifier=identifier)
            runtime_expiration = await self.get_runtime_expiration(identifier=identifier)
            effective_expiration = runtime_expiration or policy.expires_at
            expired = (
                effective_expiration is not None
                and datetime.now(UTC) >= effective_expiration
            )
            output.append(
                {
                    "identifier": identifier,
                    "scopes": sorted(policy.scopes),
                    "key_id": policy.kid,
                    "revoked": bool(policy.revoked or runtime_revoked),
                    "expires_at": effective_expiration,
                    "expired": expired,
                }
            )

        output.sort(key=lambda item: str(item.get("identifier", "")))
        return output

    async def set_revoked(self, *, identifier: str, revoked: bool) -> None:
        self._local_revoked_overrides[identifier] = revoked
        self._set_cached(self._revoked_cache, f"revoked:{identifier}", revoked)

        if self._redis is None:
            return

        redis_key = f"{self._redis_prefix}:revoked:{identifier}"
        try:
            if revoked:
                await self._redis.set(redis_key, "1")
            else:
                await self._redis.delete(redis_key)
        except Exception:
            return

    async def set_expiration(self, *, identifier: str, expires_at: datetime | None) -> None:
        normalized = self._normalize_datetime(expires_at)
        self._local_expiry_overrides[identifier] = normalized
        self._set_cached(self._expiry_cache, f"expires:{identifier}", normalized)

        if self._redis is None:
            return

        redis_key = f"{self._redis_prefix}:expires:{identifier}"
        try:
            if normalized is None:
                await self._redis.delete(redis_key)
            else:
                await self._redis.set(redis_key, normalized.isoformat())
        except Exception:
            return

    def _get_cached(self, cache: dict[str, tuple[object, float]], key: str):
        item = cache.get(key)
        if item is None:
            return None
        value, expires_at = item
        if expires_at < time.monotonic():
            cache.pop(key, None)
            return None
        return value

    def _set_cached(self, cache: dict[str, tuple[object, float]], key: str, value: object) -> None:
        cache[key] = (value, time.monotonic() + self._cache_ttl_seconds)

    async def _read_revoked_from_redis(self, identifier: str) -> bool:
        if self._redis is None:
            return False
        try:
            key = f"{self._redis_prefix}:revoked:{identifier}"
            value = await self._redis.get(key)
            if value is None:
                return False
            normalized = value.strip().lower()
            return normalized in {"1", "true", "yes", "revoked"}
        except Exception:
            return False

    async def _read_expiration_from_redis(self, identifier: str) -> datetime | None:
        if self._redis is None:
            return None
        try:
            key = f"{self._redis_prefix}:expires:{identifier}"
            value = await self._redis.get(key)
            if value is None:
                return None
            normalized = value.strip().replace("Z", "+00:00")
            parsed = datetime.fromisoformat(normalized)
            return self._normalize_datetime(parsed)
        except Exception:
            return None

    @staticmethod
    def _normalize_datetime(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
