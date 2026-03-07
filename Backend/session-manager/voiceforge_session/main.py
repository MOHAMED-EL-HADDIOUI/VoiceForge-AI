from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from redis.asyncio import Redis


LOGGER = logging.getLogger("voiceforge.session_manager")


def _configure_logging(level: str) -> None:
    resolved = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=resolved,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


class Settings(BaseSettings):
    service_name: str = "voiceforge-session-manager"
    environment: str = "development"
    log_level: str = "INFO"
    redis_url: str = "redis://localhost:6379/0"
    ttl_seconds: int = Field(default=86400, ge=60, le=7 * 24 * 3600)
    fail_open: bool = True
    redis_prefix: str = "voiceforge:sessions"

    model_config = SettingsConfigDict(
        env_prefix="VOICEFORGE_SESSION_MANAGER_",
        extra="ignore",
        protected_namespaces=(),
    )


class ServiceMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._requests_total = 0
        self._errors_total = 0
        self._request_latency_seconds_sum = 0.0
        self._request_latency_seconds_count = 0

        self._sessions_created_total = 0
        self._sessions_updated_total = 0
        self._sessions_deleted_total = 0
        self._stream_requests_set_total = 0
        self._requests_set_total = 0

    def observe_request(self, *, success: bool, latency_seconds: float) -> None:
        with self._lock:
            self._requests_total += 1
            if not success:
                self._errors_total += 1
            self._request_latency_seconds_sum += max(0.0, latency_seconds)
            self._request_latency_seconds_count += 1

    def observe_created(self) -> None:
        with self._lock:
            self._sessions_created_total += 1

    def observe_updated(self) -> None:
        with self._lock:
            self._sessions_updated_total += 1

    def observe_deleted(self, *, count: int = 1) -> None:
        with self._lock:
            self._sessions_deleted_total += max(0, count)

    def observe_stream_request_set(self) -> None:
        with self._lock:
            self._stream_requests_set_total += 1

    def observe_request_set(self) -> None:
        with self._lock:
            self._requests_set_total += 1

    def render(self, *, backend: str, redis_ready: bool) -> str:
        with self._lock:
            requests_total = self._requests_total
            errors_total = self._errors_total
            latency_sum = self._request_latency_seconds_sum
            latency_count = self._request_latency_seconds_count
            sessions_created_total = self._sessions_created_total
            sessions_updated_total = self._sessions_updated_total
            sessions_deleted_total = self._sessions_deleted_total
            stream_requests_set_total = self._stream_requests_set_total
            requests_set_total = self._requests_set_total

        backend_redis = 1 if backend == "redis" else 0
        redis_ready_flag = 1 if redis_ready else 0

        lines = [
            "# HELP voiceforge_session_manager_requests_total Total HTTP requests.",
            "# TYPE voiceforge_session_manager_requests_total counter",
            f"voiceforge_session_manager_requests_total {requests_total}",
            "# HELP voiceforge_session_manager_errors_total Total failed HTTP requests.",
            "# TYPE voiceforge_session_manager_errors_total counter",
            f"voiceforge_session_manager_errors_total {errors_total}",
            "# HELP voiceforge_session_manager_latency_seconds_sum Sum of HTTP request latency.",
            "# TYPE voiceforge_session_manager_latency_seconds_sum counter",
            f"voiceforge_session_manager_latency_seconds_sum {latency_sum:.9f}",
            "# HELP voiceforge_session_manager_latency_seconds_count Count of latency samples.",
            "# TYPE voiceforge_session_manager_latency_seconds_count counter",
            f"voiceforge_session_manager_latency_seconds_count {latency_count}",
            "# HELP voiceforge_session_manager_sessions_created_total Sessions created.",
            "# TYPE voiceforge_session_manager_sessions_created_total counter",
            f"voiceforge_session_manager_sessions_created_total {sessions_created_total}",
            "# HELP voiceforge_session_manager_sessions_updated_total Sessions updated.",
            "# TYPE voiceforge_session_manager_sessions_updated_total counter",
            f"voiceforge_session_manager_sessions_updated_total {sessions_updated_total}",
            "# HELP voiceforge_session_manager_sessions_deleted_total Sessions deleted.",
            "# TYPE voiceforge_session_manager_sessions_deleted_total counter",
            f"voiceforge_session_manager_sessions_deleted_total {sessions_deleted_total}",
            "# HELP voiceforge_session_manager_stream_requests_set_total Stream replay entries set.",
            "# TYPE voiceforge_session_manager_stream_requests_set_total counter",
            f"voiceforge_session_manager_stream_requests_set_total {stream_requests_set_total}",
            "# HELP voiceforge_session_manager_requests_set_total Request replay entries set.",
            "# TYPE voiceforge_session_manager_requests_set_total counter",
            f"voiceforge_session_manager_requests_set_total {requests_set_total}",
            "# HELP voiceforge_session_manager_backend_redis 1 when redis backend is active.",
            "# TYPE voiceforge_session_manager_backend_redis gauge",
            f"voiceforge_session_manager_backend_redis {backend_redis}",
            "# HELP voiceforge_session_manager_redis_ready 1 when redis is reachable.",
            "# TYPE voiceforge_session_manager_redis_ready gauge",
            f"voiceforge_session_manager_redis_ready {redis_ready_flag}",
        ]
        return "\n".join(lines) + "\n"


class SessionStore:
    def __init__(
        self,
        *,
        redis_url: str,
        ttl_seconds: int,
        redis_prefix: str,
        fail_open: bool,
    ) -> None:
        self._redis_url = redis_url
        self._ttl_seconds = ttl_seconds
        self._redis_prefix = redis_prefix.strip() or "voiceforge:sessions"
        self._fail_open = fail_open

        self._redis: Redis | None = None
        self._memory_sessions: dict[str, dict[str, Any]] = {}
        self._memory_session_expiry: dict[str, float] = {}
        self._memory_stream_requests: dict[str, dict[str, Any]] = {}
        self._memory_stream_request_expiry: dict[str, float] = {}
        self._memory_requests: dict[str, dict[str, Any]] = {}
        self._memory_request_expiry: dict[str, float] = {}
        self._lock = asyncio.Lock()

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    async def connect(self) -> None:
        try:
            redis = Redis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=0.25,
                socket_timeout=0.25,
            )
            await asyncio.wait_for(redis.ping(), timeout=0.25)
            self._redis = redis
        except Exception:
            self._redis = None

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.close()
            self._redis = None

    async def redis_ready(self) -> bool:
        if self._redis is None:
            return False
        try:
            await asyncio.wait_for(self._redis.ping(), timeout=0.25)
            return True
        except Exception:
            return False

    async def readiness(self) -> tuple[bool, str]:
        if self._redis is None:
            return self._fail_open, "memory_mode"
        ready = await self.redis_ready()
        return ready, "redis_ready" if ready else "redis_unreachable"

    async def get_or_create(
        self,
        *,
        session_id: str,
        conversation_id: str | None,
        owner: str | None,
        org_id: str | None,
        default_models: dict[str, str] | None,
        model_preferences: dict[str, str] | None,
        cache_fingerprints: dict[str, str] | None,
        metadata: dict[str, Any] | None,
        ttl_seconds: int | None,
    ) -> dict[str, Any]:
        session = await self.get(session_id)
        if session is not None:
            changed = False
            if owner and not session.get("owner"):
                session["owner"] = owner
                session["user_id"] = owner
                changed = True
            if org_id and not session.get("org_id"):
                session["org_id"] = org_id
                changed = True
            if conversation_id and not session.get("conversation_id"):
                session["conversation_id"] = conversation_id
                changed = True
            if changed:
                await self.set(session_id=session_id, payload=session, ttl_seconds=ttl_seconds)
            return session

        timestamp = _utc_now_iso()
        normalized_owner = owner.strip().lower() if isinstance(owner, str) and owner.strip() else None
        normalized_org = org_id.strip() if isinstance(org_id, str) and org_id.strip() else None
        normalized_conversation_id = (
            conversation_id.strip() if isinstance(conversation_id, str) and conversation_id.strip() else session_id
        )

        session = {
            "session_id": session_id,
            "conversation_id": normalized_conversation_id,
            "owner": normalized_owner,
            "user_id": normalized_owner,
            "org_id": normalized_org,
            "active_models": default_models or {},
            "model_preferences": model_preferences or default_models or {},
            "cache_fingerprints": cache_fingerprints or {},
            "metadata": metadata or {},
            "turns": [],
            "title": "Untitled conversation",
            "updated_at": timestamp,
            "created_at": timestamp,
        }
        await self.set(session_id=session_id, payload=session, ttl_seconds=ttl_seconds)
        return session

    async def get(self, session_id: str) -> dict[str, Any] | None:
        key = self._session_key(session_id)
        redis = self._redis
        if redis is not None:
            try:
                raw = await redis.get(key)
                if raw:
                    return json.loads(raw)
            except Exception:
                if not self._fail_open:
                    raise

        async with self._lock:
            self._purge_memory_expired_locked()
            payload = self._memory_sessions.get(key)
            if payload is None:
                return None
            return json.loads(json.dumps(payload))

    async def set(self, *, session_id: str, payload: dict[str, Any], ttl_seconds: int | None = None) -> None:
        key = self._session_key(session_id)
        ttl = max(60, ttl_seconds or self._ttl_seconds)

        redis = self._redis
        if redis is not None:
            try:
                await redis.set(key, json.dumps(payload), ex=ttl)
            except Exception:
                if not self._fail_open:
                    raise

        async with self._lock:
            self._memory_sessions[key] = json.loads(json.dumps(payload))
            self._memory_session_expiry[key] = time.monotonic() + ttl

    async def update(self, *, session_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        session = await self.get(session_id)
        if session is None:
            raise KeyError(session_id)

        for key, value in patch.items():
            if value is None:
                continue
            session[key] = value
        session["updated_at"] = _utc_now_iso()
        await self.set(session_id=session_id, payload=session)
        return session

    async def delete(self, *, session_id: str, owner: str | None = None, org_id: str | None = None) -> bool:
        session = await self.get(session_id)
        if session is None:
            return False

        if owner and session.get("owner") not in {None, owner}:
            return False
        if org_id and session.get("org_id") not in {None, org_id}:
            return False

        key = self._session_key(session_id)
        redis = self._redis
        if redis is not None:
            try:
                pipe = redis.pipeline(transaction=True)
                pipe.delete(key)
                stream_keys = await redis.keys(self._stream_request_key_pattern(session_id))
                for stream_key in stream_keys:
                    pipe.delete(stream_key)
                request_keys = await redis.keys(self._request_key_pattern(session_id))
                for request_key in request_keys:
                    pipe.delete(request_key)
                await pipe.execute()
            except Exception:
                if not self._fail_open:
                    raise

        async with self._lock:
            self._memory_sessions.pop(key, None)
            self._memory_session_expiry.pop(key, None)
            for stream_key in list(self._memory_stream_requests.keys()):
                if stream_key.startswith(self._stream_request_key_prefix(session_id)):
                    self._memory_stream_requests.pop(stream_key, None)
                    self._memory_stream_request_expiry.pop(stream_key, None)
            for request_key in list(self._memory_requests.keys()):
                if request_key.startswith(self._request_key_prefix(session_id)):
                    self._memory_requests.pop(request_key, None)
                    self._memory_request_expiry.pop(request_key, None)

        return True

    async def list(self, *, owner: str | None, org_id: str | None, limit: int) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 1000))
        sessions = await self._load_all_sessions()

        output: list[dict[str, Any]] = []
        for session in sessions:
            if owner and session.get("owner") != owner:
                continue
            if not owner and session.get("owner") not in {None, ""}:
                continue
            if org_id and session.get("org_id") != org_id:
                continue

            conversation_id = session.get("conversation_id") or session.get("session_id")
            if not isinstance(conversation_id, str) or not conversation_id:
                continue

            title = session.get("title")
            if not isinstance(title, str) or not title.strip():
                title = "Untitled conversation"

            updated_at = session.get("updated_at")
            if not isinstance(updated_at, str) or not updated_at:
                updated_at = _utc_now_iso()

            output.append(
                {
                    "session_id": str(session.get("session_id") or conversation_id),
                    "conversation_id": conversation_id,
                    "title": title,
                    "updated_at": updated_at,
                    "owner": session.get("owner"),
                    "org_id": session.get("org_id"),
                }
            )

        output.sort(key=lambda item: str(item.get("updated_at", "")), reverse=True)
        return output[:bounded]

    async def export_owner_data(self, *, owner: str, limit: int) -> list[dict[str, Any]]:
        normalized_owner = owner.strip().lower()
        if not normalized_owner:
            return []

        sessions = await self._load_all_sessions()
        filtered = [session for session in sessions if session.get("owner") == normalized_owner]
        filtered.sort(key=lambda item: str(item.get("updated_at", "")), reverse=True)
        return filtered[: max(1, min(limit, 5000))]

    async def delete_owner_data(self, *, owner: str) -> int:
        normalized_owner = owner.strip().lower()
        if not normalized_owner:
            return 0

        sessions = await self.export_owner_data(owner=normalized_owner, limit=5000)
        session_ids = [
            str(item.get("session_id") or item.get("conversation_id"))
            for item in sessions
            if (item.get("session_id") or item.get("conversation_id"))
        ]

        deleted = 0
        for session_id in session_ids:
            if await self.delete(session_id=session_id):
                deleted += 1
        return deleted

    async def set_models(self, *, session_id: str, models: dict[str, str]) -> dict[str, Any]:
        session = await self.get_or_create(
            session_id=session_id,
            conversation_id=None,
            owner=None,
            org_id=None,
            default_models=models,
            model_preferences=models,
            cache_fingerprints=None,
            metadata=None,
            ttl_seconds=None,
        )
        session["active_models"] = models
        session["model_preferences"] = models
        session["updated_at"] = _utc_now_iso()
        await self.set(session_id=session_id, payload=session)
        return session

    async def append_turn(
        self,
        *,
        session_id: str,
        role: str,
        text: str,
        model_id: str | None = None,
        model_version: str | None = None,
        generation_config: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        session = await self.get_or_create(
            session_id=session_id,
            conversation_id=None,
            owner=None,
            org_id=None,
            default_models=None,
            model_preferences=None,
            cache_fingerprints=None,
            metadata=None,
            ttl_seconds=None,
        )

        timestamp = _utc_now_iso()
        turns = session.get("turns")
        if not isinstance(turns, list):
            turns = []
            session["turns"] = turns

        if role == "user" and session.get("title") in {None, "", "Untitled conversation"}:
            session["title"] = text.strip()[:80] or "Untitled conversation"

        turn: dict[str, Any] = {"role": role, "text": text, "timestamp": timestamp}
        if model_id:
            turn["model_id"] = model_id
        if model_version:
            turn["model_version"] = model_version
        if isinstance(generation_config, dict) and generation_config:
            turn["generation_config"] = json.loads(json.dumps(generation_config))
        if isinstance(metadata, dict) and metadata:
            turn["metadata"] = json.loads(json.dumps(metadata))
        turns.append(turn)
        session["updated_at"] = timestamp
        await self.set(session_id=session_id, payload=session)
        return session

    async def ensure_owner(self, *, session_id: str, owner: str) -> bool:
        session = await self.get(session_id)
        if session is None:
            return True

        existing_owner = session.get("owner")
        if existing_owner is None:
            session["owner"] = owner
            session["user_id"] = owner
            await self.set(session_id=session_id, payload=session)
            return True

        return existing_owner == owner

    async def ensure_org(self, *, session_id: str, org_id: str) -> bool:
        session = await self.get(session_id)
        if session is None:
            return True

        existing_org = session.get("org_id")
        if existing_org is None:
            session["org_id"] = org_id
            await self.set(session_id=session_id, payload=session)
            return True

        return existing_org == org_id

    async def get_stream_request(self, *, session_id: str, request_id: str) -> dict[str, Any] | None:
        key = self._stream_request_key(session_id, request_id)
        redis = self._redis
        if redis is not None:
            try:
                raw = await redis.get(key)
                if raw:
                    return json.loads(raw)
            except Exception:
                if not self._fail_open:
                    raise

        async with self._lock:
            self._purge_memory_expired_locked()
            payload = self._memory_stream_requests.get(key)
            if payload is None:
                return None
            return json.loads(json.dumps(payload))

    async def set_stream_request(
        self,
        *,
        session_id: str,
        request_id: str,
        payload: dict[str, Any],
        ttl_seconds: int | None = None,
    ) -> None:
        key = self._stream_request_key(session_id, request_id)
        ttl = max(60, ttl_seconds or self._ttl_seconds)
        snapshot = json.loads(json.dumps(payload))

        redis = self._redis
        if redis is not None:
            try:
                await redis.set(key, json.dumps(snapshot), ex=ttl)
            except Exception:
                if not self._fail_open:
                    raise

        async with self._lock:
            self._memory_stream_requests[key] = snapshot
            self._memory_stream_request_expiry[key] = time.monotonic() + ttl

    async def get_request(self, *, session_id: str, request_id: str) -> dict[str, Any] | None:
        key = self._request_key(session_id, request_id)
        redis = self._redis
        if redis is not None:
            try:
                raw = await redis.get(key)
                if raw:
                    return json.loads(raw)
            except Exception:
                if not self._fail_open:
                    raise

        async with self._lock:
            self._purge_memory_expired_locked()
            payload = self._memory_requests.get(key)
            if payload is None:
                return None
            return json.loads(json.dumps(payload))

    async def set_request(
        self,
        *,
        session_id: str,
        request_id: str,
        payload: dict[str, Any],
        ttl_seconds: int | None = None,
    ) -> None:
        key = self._request_key(session_id, request_id)
        ttl = max(60, ttl_seconds or self._ttl_seconds)
        snapshot = json.loads(json.dumps(payload))

        redis = self._redis
        if redis is not None:
            try:
                await redis.set(key, json.dumps(snapshot), ex=ttl)
            except Exception:
                if not self._fail_open:
                    raise

        async with self._lock:
            self._memory_requests[key] = snapshot
            self._memory_request_expiry[key] = time.monotonic() + ttl

    async def migrate(self, *, session_id: str, target_node: str, strategy: str) -> dict[str, Any]:
        session = await self.get(session_id)
        if session is None:
            raise KeyError(session_id)

        metadata = session.get("metadata")
        if not isinstance(metadata, dict):
            metadata = {}
            session["metadata"] = metadata

        metadata["migration"] = {
            "target_node": target_node,
            "strategy": strategy,
            "migrated_at": _utc_now_iso(),
        }
        session["updated_at"] = _utc_now_iso()
        await self.set(session_id=session_id, payload=session)
        return session

    async def _load_all_sessions(self) -> list[dict[str, Any]]:
        sessions: list[dict[str, Any]] = []

        redis = self._redis
        if redis is not None:
            try:
                keys = await redis.keys(self._session_key_pattern())
                if keys:
                    raw_sessions = await redis.mget(keys)
                    for raw in raw_sessions:
                        if not raw:
                            continue
                        try:
                            parsed = json.loads(raw)
                        except Exception:
                            continue
                        if isinstance(parsed, dict):
                            sessions.append(parsed)
            except Exception:
                if not self._fail_open:
                    raise

        if sessions:
            return sessions

        async with self._lock:
            self._purge_memory_expired_locked()
            for payload in self._memory_sessions.values():
                sessions.append(json.loads(json.dumps(payload)))
        return sessions

    def _session_key(self, session_id: str) -> str:
        return f"{self._redis_prefix}:session:{session_id}"

    def _session_key_pattern(self) -> str:
        return f"{self._redis_prefix}:session:*"

    def _stream_request_key(self, session_id: str, request_id: str) -> str:
        return f"{self._redis_prefix}:session:{session_id}:stream-request:{request_id}"

    def _stream_request_key_pattern(self, session_id: str) -> str:
        return f"{self._redis_prefix}:session:{session_id}:stream-request:*"

    def _stream_request_key_prefix(self, session_id: str) -> str:
        return f"{self._redis_prefix}:session:{session_id}:stream-request:"

    def _request_key(self, session_id: str, request_id: str) -> str:
        return f"{self._redis_prefix}:session:{session_id}:request:{request_id}"

    def _request_key_pattern(self, session_id: str) -> str:
        return f"{self._redis_prefix}:session:{session_id}:request:*"

    def _request_key_prefix(self, session_id: str) -> str:
        return f"{self._redis_prefix}:session:{session_id}:request:"

    def _purge_memory_expired_locked(self) -> None:
        now = time.monotonic()

        for key, expires_at in list(self._memory_session_expiry.items()):
            if expires_at <= now:
                self._memory_session_expiry.pop(key, None)
                self._memory_sessions.pop(key, None)

        for key, expires_at in list(self._memory_stream_request_expiry.items()):
            if expires_at <= now:
                self._memory_stream_request_expiry.pop(key, None)
                self._memory_stream_requests.pop(key, None)

        for key, expires_at in list(self._memory_request_expiry.items()):
            if expires_at <= now:
                self._memory_request_expiry.pop(key, None)
                self._memory_requests.pop(key, None)


class SessionCreateRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=255)
    conversation_id: str | None = Field(default=None, max_length=255)
    user_id: str | None = Field(default=None, max_length=320)
    owner: str | None = Field(default=None, max_length=320)
    org_id: str | None = Field(default=None, max_length=255)
    default_models: dict[str, str] = Field(default_factory=dict)
    model_preferences: dict[str, str] | None = None
    cache_fingerprints: dict[str, str] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    ttl_seconds: int | None = Field(default=None, ge=60, le=7 * 24 * 3600)


class SessionUpdateRequest(BaseModel):
    conversation_id: str | None = Field(default=None, max_length=255)
    owner: str | None = Field(default=None, max_length=320)
    user_id: str | None = Field(default=None, max_length=320)
    org_id: str | None = Field(default=None, max_length=255)
    active_models: dict[str, str] | None = None
    model_preferences: dict[str, str] | None = None
    cache_fingerprints: dict[str, str] | None = None
    metadata: dict[str, Any] | None = None
    turns: list[dict[str, Any]] | None = None
    title: str | None = Field(default=None, max_length=255)


class SessionModelUpdateRequest(BaseModel):
    models: dict[str, str] = Field(default_factory=dict)


class SessionTurnAppendRequest(BaseModel):
    role: str = Field(min_length=1, max_length=32)
    text: str = Field(min_length=1, max_length=8000)
    model_id: str | None = Field(default=None, max_length=255)
    model_version: str | None = Field(default=None, max_length=64)
    generation_config: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SessionEnsureOwnerRequest(BaseModel):
    owner: str = Field(min_length=1, max_length=320)


class SessionEnsureOrgRequest(BaseModel):
    org_id: str = Field(min_length=1, max_length=255)


class StreamRequestUpdate(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)
    ttl_seconds: int | None = Field(default=None, ge=60, le=7 * 24 * 3600)


class RequestRecordUpdate(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)
    ttl_seconds: int | None = Field(default=None, ge=60, le=7 * 24 * 3600)


class SessionMigrationRequest(BaseModel):
    target_node: str = Field(min_length=1, max_length=255)
    strategy: str = Field(default="active-passive", min_length=1, max_length=64)


class AppState:
    def __init__(self, *, settings: Settings) -> None:
        self.settings = settings
        self.store = SessionStore(
            redis_url=settings.redis_url,
            ttl_seconds=settings.ttl_seconds,
            redis_prefix=settings.redis_prefix,
            fail_open=settings.fail_open,
        )
        self.metrics = ServiceMetrics()


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or Settings()
    _configure_logging(resolved_settings.log_level)
    state = AppState(settings=resolved_settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await state.store.connect()
        ready, detail = await state.store.readiness()
        LOGGER.info(
            "session_manager_started backend=%s ready=%s detail=%s",
            state.store.backend,
            ready,
            detail,
        )
        try:
            yield
        finally:
            await state.store.close()

    app = FastAPI(
        title="VoiceForge Session Manager",
        version="0.1.0",
        description="Centralized session service with Redis HA and memory fallback",
        lifespan=lifespan,
    )
    app.state.container = state

    @app.middleware("http")
    async def metrics_middleware(request: Request, call_next):
        started = time.perf_counter()
        try:
            response = await call_next(request)
            state.metrics.observe_request(
                success=response.status_code < 500,
                latency_seconds=time.perf_counter() - started,
            )
            return response
        except Exception:
            state.metrics.observe_request(success=False, latency_seconds=time.perf_counter() - started)
            raise

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready() -> dict[str, object]:
        redis_ready = await state.store.redis_ready()
        ready, detail = await state.store.readiness()
        return {
            "status": "ready" if ready else "degraded",
            "backend": state.store.backend,
            "dependencies": {
                "redis": "up" if redis_ready else "down",
            },
            "detail": detail,
        }

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics() -> str:
        redis_ready = await state.store.redis_ready()
        return state.metrics.render(backend=state.store.backend, redis_ready=redis_ready)

    @app.get("/sessions")
    async def list_sessions(
        owner: str | None = Query(default=None),
        org_id: str | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=1000),
    ) -> dict[str, Any]:
        items = await state.store.list(owner=owner, org_id=org_id, limit=limit)
        return {"count": len(items), "items": items}

    @app.get("/sessions/owner/{owner}")
    async def export_owner_sessions(owner: str, limit: int = Query(default=500, ge=1, le=5000)) -> dict[str, Any]:
        items = await state.store.export_owner_data(owner=owner, limit=limit)
        return {"owner": owner.strip().lower(), "count": len(items), "items": items}

    @app.delete("/sessions/owner/{owner}")
    async def delete_owner_sessions(owner: str) -> dict[str, Any]:
        deleted = await state.store.delete_owner_data(owner=owner)
        state.metrics.observe_deleted(count=deleted)
        return {"ok": True, "owner": owner.strip().lower(), "deleted": deleted}

    @app.post("/sessions")
    async def create_session(payload: SessionCreateRequest) -> dict[str, Any]:
        owner = payload.owner or payload.user_id
        session = await state.store.get_or_create(
            session_id=payload.session_id,
            conversation_id=payload.conversation_id,
            owner=owner,
            org_id=payload.org_id,
            default_models=payload.default_models,
            model_preferences=payload.model_preferences,
            cache_fingerprints=payload.cache_fingerprints,
            metadata=payload.metadata,
            ttl_seconds=payload.ttl_seconds,
        )
        state.metrics.observe_created()
        return session

    @app.get("/sessions/{session_id}")
    async def get_session(session_id: str) -> dict[str, Any]:
        session = await state.store.get(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return session

    @app.put("/sessions/{session_id}")
    async def update_session(session_id: str, payload: SessionUpdateRequest) -> dict[str, Any]:
        patch = payload.model_dump(exclude_none=True)
        try:
            session = await state.store.update(session_id=session_id, patch=patch)
        except KeyError:
            raise HTTPException(status_code=404, detail="Session not found") from None
        state.metrics.observe_updated()
        return session

    @app.delete("/sessions/{session_id}")
    async def delete_session(
        session_id: str,
        owner: str | None = Query(default=None),
        org_id: str | None = Query(default=None),
    ) -> dict[str, Any]:
        deleted = await state.store.delete(session_id=session_id, owner=owner, org_id=org_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Session not found")
        state.metrics.observe_deleted()
        return {"ok": True, "session_id": session_id}

    @app.post("/sessions/{session_id}/models")
    async def set_models(session_id: str, payload: SessionModelUpdateRequest) -> dict[str, Any]:
        session = await state.store.set_models(session_id=session_id, models=payload.models)
        state.metrics.observe_updated()
        return session

    @app.post("/sessions/{session_id}/turns")
    async def append_turn(session_id: str, payload: SessionTurnAppendRequest) -> dict[str, Any]:
        session = await state.store.append_turn(
            session_id=session_id,
            role=payload.role,
            text=payload.text,
            model_id=payload.model_id,
            model_version=payload.model_version,
            generation_config=payload.generation_config,
            metadata=payload.metadata,
        )
        state.metrics.observe_updated()
        return session

    @app.post("/sessions/{session_id}/ensure-owner")
    async def ensure_owner(session_id: str, payload: SessionEnsureOwnerRequest) -> dict[str, Any]:
        ok = await state.store.ensure_owner(session_id=session_id, owner=payload.owner.strip().lower())
        return {"ok": ok}

    @app.post("/sessions/{session_id}/ensure-org")
    async def ensure_org(session_id: str, payload: SessionEnsureOrgRequest) -> dict[str, Any]:
        ok = await state.store.ensure_org(session_id=session_id, org_id=payload.org_id)
        return {"ok": ok}

    @app.get("/sessions/{session_id}/stream-requests/{request_id}")
    async def get_stream_request(session_id: str, request_id: str) -> dict[str, Any]:
        payload = await state.store.get_stream_request(session_id=session_id, request_id=request_id)
        if payload is None:
            raise HTTPException(status_code=404, detail="Stream request not found")
        return payload

    @app.put("/sessions/{session_id}/stream-requests/{request_id}")
    async def set_stream_request(
        session_id: str,
        request_id: str,
        payload: StreamRequestUpdate,
    ) -> dict[str, Any]:
        await state.store.set_stream_request(
            session_id=session_id,
            request_id=request_id,
            payload=payload.payload,
            ttl_seconds=payload.ttl_seconds,
        )
        state.metrics.observe_stream_request_set()
        return {"ok": True, "session_id": session_id, "request_id": request_id}

    @app.get("/sessions/{session_id}/requests/{request_id}")
    async def get_request_record(session_id: str, request_id: str) -> dict[str, Any]:
        payload = await state.store.get_request(session_id=session_id, request_id=request_id)
        if payload is None:
            raise HTTPException(status_code=404, detail="Request record not found")
        return payload

    @app.put("/sessions/{session_id}/requests/{request_id}")
    async def set_request_record(
        session_id: str,
        request_id: str,
        payload: RequestRecordUpdate,
    ) -> dict[str, Any]:
        await state.store.set_request(
            session_id=session_id,
            request_id=request_id,
            payload=payload.payload,
            ttl_seconds=payload.ttl_seconds,
        )
        state.metrics.observe_request_set()
        return {"ok": True, "session_id": session_id, "request_id": request_id}

    @app.post("/sessions/{session_id}/migrate")
    async def migrate_session(session_id: str, payload: SessionMigrationRequest) -> dict[str, Any]:
        try:
            session = await state.store.migrate(
                session_id=session_id,
                target_node=payload.target_node,
                strategy=payload.strategy,
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Session not found") from None
        return {
            "ok": True,
            "session_id": session_id,
            "strategy": payload.strategy,
            "target_node": payload.target_node,
            "session": session,
        }

    return app


app = create_app()
