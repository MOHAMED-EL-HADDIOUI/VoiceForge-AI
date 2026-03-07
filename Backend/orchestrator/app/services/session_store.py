import asyncio
import json
import time
from datetime import UTC, datetime
from typing import Any

from redis.asyncio import Redis

TYPING_CACHE_TTL = 3


class SessionStore:
    def __init__(self, redis_url: str, ttl_seconds: int = 3600) -> None:
        self._redis_url = redis_url
        self._ttl_seconds = ttl_seconds
        self._redis: Redis | None = None
        self._memory_store: dict[str, dict[str, Any]] = {}
        self._stream_request_memory: dict[str, dict[str, Any]] = {}
        self._request_record_memory: dict[str, dict[str, Any]] = {}
        self._share_memory: dict[str, dict[str, Any]] = {}
        self._typing_memory: dict[str, float] = {}
        self._lock = asyncio.Lock()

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

    async def redis_ready(self) -> bool:
        if self._redis is None:
            return False
        try:
            await asyncio.wait_for(self._redis.ping(), timeout=0.25)
            return True
        except Exception:
            return False

    async def get_or_create(
        self,
        conversation_id: str,
        default_models: dict[str, str] | None = None,
        owner: str | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        session = await self.get(conversation_id)
        if session is not None:
            if owner and not session.get("owner"):
                session["owner"] = owner
            if org_id and not session.get("org_id"):
                session["org_id"] = org_id
            if org_id and session.get("org_id") not in {None, org_id}:
                raise ValueError("conversation belongs to another organization")
            if owner or org_id:
                await self._write(conversation_id, session)
            return session

        session = {
            "conversation_id": conversation_id,
            "owner": owner,
            "org_id": org_id,
            "active_models": default_models or {},
            "turns": [],
            "title": "Untitled conversation",
            "updated_at": datetime.now(UTC).isoformat(),
        }
        await self._write(conversation_id, session)
        return session

    async def get(self, conversation_id: str) -> dict[str, Any] | None:
        key = self._key(conversation_id)
        if self._redis is not None:
            try:
                raw = await self._redis.get(key)
                if raw:
                    return json.loads(raw)
            except Exception:
                pass

        async with self._lock:
            session = self._memory_store.get(conversation_id)
            return json.loads(json.dumps(session)) if session is not None else None

    async def set_models(
        self, conversation_id: str, models: dict[str, str]
    ) -> dict[str, Any]:
        session = await self.get_or_create(conversation_id, default_models=models)
        session["active_models"] = models
        await self._write(conversation_id, session)
        return session

    async def append_turn(
        self,
        conversation_id: str,
        role: str,
        text: str,
        *,
        model_id: str | None = None,
        model_version: str | None = None,
        generation_config: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        session = await self.get_or_create(conversation_id)
        timestamp = datetime.now(UTC).isoformat()
        if role == "user" and session.get("title") in {
            None,
            "",
            "Untitled conversation",
        }:
            session["title"] = text.strip()[:80] or "Untitled conversation"
        turn: dict[str, Any] = {
            "role": role,
            "text": text,
            "timestamp": timestamp,
        }
        if model_id:
            turn["model_id"] = model_id
        if model_version:
            turn["model_version"] = model_version
        if isinstance(generation_config, dict) and generation_config:
            turn["generation_config"] = json.loads(json.dumps(generation_config))
        if isinstance(metadata, dict) and metadata:
            turn["metadata"] = json.loads(json.dumps(metadata))
        session["turns"].append(turn)
        session["updated_at"] = timestamp
        await self._write(conversation_id, session)
        return session

    async def ensure_owner(self, conversation_id: str, owner: str) -> bool:
        session = await self.get(conversation_id)
        if session is None:
            return True

        existing_owner = session.get("owner")
        if existing_owner is None:
            session["owner"] = owner
            await self._write(conversation_id, session)
            return True

        return existing_owner == owner

    async def ensure_org(self, conversation_id: str, org_id: str) -> bool:
        session = await self.get(conversation_id)
        if session is None:
            return True

        existing_org = session.get("org_id")
        if existing_org is None:
            session["org_id"] = org_id
            await self._write(conversation_id, session)
            return True

        return existing_org == org_id

    async def list_conversations(
        self,
        *,
        owner: str | None,
        org_id: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        sessions: list[dict[str, Any]] = []

        if self._redis is not None:
            try:
                keys = await self._redis.keys("conversation:*")
                conversation_keys = [
                    key for key in keys if ":stream-request:" not in key
                ]
                if conversation_keys:
                    raw_sessions = await self._redis.mget(conversation_keys)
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
                sessions = []

        if not sessions:
            async with self._lock:
                sessions = [
                    json.loads(json.dumps(session))
                    for session in self._memory_store.values()
                ]

        filtered = []
        for session in sessions:
            if owner and session.get("owner") != owner:
                continue
            if not owner and session.get("owner") not in {None, ""}:
                continue
            if org_id and session.get("org_id") != org_id:
                continue
            conversation_id = session.get("conversation_id")
            if not isinstance(conversation_id, str) or not conversation_id:
                continue
            updated_at = session.get("updated_at")
            if not isinstance(updated_at, str) or not updated_at:
                updated_at = datetime.now(UTC).isoformat()
            title = session.get("title")
            if not isinstance(title, str) or not title.strip():
                title = "Untitled conversation"
            filtered.append(
                {
                    "conversation_id": conversation_id,
                    "title": title,
                    "updated_at": updated_at,
                }
            )

        filtered.sort(key=lambda item: item["updated_at"], reverse=True)
        return filtered[: max(1, limit)]

    async def export_owner_data(
        self,
        *,
        owner: str,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        normalized_owner = owner.strip().lower()
        if not normalized_owner:
            return []

        sessions: list[dict[str, Any]] = []
        if self._redis is not None:
            try:
                keys = await self._redis.keys("conversation:*")
                conversation_keys = [
                    key for key in keys if ":stream-request:" not in key
                ]
                if conversation_keys:
                    raw_sessions = await self._redis.mget(conversation_keys)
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
                sessions = []

        if not sessions:
            async with self._lock:
                sessions = [
                    json.loads(json.dumps(session))
                    for session in self._memory_store.values()
                ]

        filtered = []
        for session in sessions:
            if session.get("owner") != normalized_owner:
                continue
            filtered.append(session)
        filtered.sort(key=lambda item: str(item.get("updated_at", "")), reverse=True)
        return filtered[: max(1, min(limit, 5000))]

    async def delete_owner_data(self, *, owner: str) -> int:
        normalized_owner = owner.strip().lower()
        if not normalized_owner:
            return 0

        sessions = await self.export_owner_data(owner=normalized_owner, limit=5000)
        conversation_ids = [
            session.get("conversation_id")
            for session in sessions
            if isinstance(session.get("conversation_id"), str)
            and session.get("conversation_id")
        ]
        if not conversation_ids:
            return 0

        if self._redis is not None:
            try:
                pipeline = self._redis.pipeline(transaction=True)
                for conversation_id in conversation_ids:
                    pipeline.delete(self._key(conversation_id))
                    stream_request_keys = await self._redis.keys(
                        f"conversation:{conversation_id}:stream-request:*"
                    )
                    for stream_key in stream_request_keys:
                        pipeline.delete(stream_key)
                    request_record_keys = await self._redis.keys(
                        f"conversation:{conversation_id}:request:*"
                    )
                    for request_key in request_record_keys:
                        pipeline.delete(request_key)
                await pipeline.execute()
            except Exception:
                pass

        async with self._lock:
            for conversation_id in conversation_ids:
                self._memory_store.pop(conversation_id, None)
            for key in list(self._stream_request_memory.keys()):
                if any(
                    key.startswith(f"conversation:{conversation_id}:stream-request:")
                    for conversation_id in conversation_ids
                ):
                    self._stream_request_memory.pop(key, None)
            for key in list(self._request_record_memory.keys()):
                if any(
                    key.startswith(f"conversation:{conversation_id}:request:")
                    for conversation_id in conversation_ids
                ):
                    self._request_record_memory.pop(key, None)

        return len(conversation_ids)

    async def delete_conversation(
        self,
        conversation_id: str,
        *,
        owner: str | None = None,
        org_id: str | None = None,
    ) -> bool:
        session = await self.get(conversation_id)
        if session is None:
            return False

        if owner and session.get("owner") != owner:
            return False
        if org_id and session.get("org_id") != org_id:
            return False

        if self._redis is not None:
            try:
                pipeline = self._redis.pipeline(transaction=True)
                pipeline.delete(self._key(conversation_id))
                stream_request_keys = await self._redis.keys(
                    f"conversation:{conversation_id}:stream-request:*"
                )
                for stream_key in stream_request_keys:
                    pipeline.delete(stream_key)
                request_record_keys = await self._redis.keys(
                    f"conversation:{conversation_id}:request:*"
                )
                for request_key in request_record_keys:
                    pipeline.delete(request_key)
                await pipeline.execute()
            except Exception:
                pass

        async with self._lock:
            self._memory_store.pop(conversation_id, None)
            for key in list(self._stream_request_memory.keys()):
                if key.startswith(f"conversation:{conversation_id}:stream-request:"):
                    self._stream_request_memory.pop(key, None)
            for key in list(self._request_record_memory.keys()):
                if key.startswith(f"conversation:{conversation_id}:request:"):
                    self._request_record_memory.pop(key, None)

        return True

    async def update_title(
        self,
        conversation_id: str,
        title: str,
        *,
        owner: str | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any] | None:
        session = await self.get(conversation_id)
        if session is None:
            return None

        if owner and session.get("owner") != owner:
            return None
        if org_id and session.get("org_id") != org_id:
            return None

        safe_title = title.strip()[:80] or "Untitled conversation"
        session["title"] = safe_title
        session["updated_at"] = datetime.now(UTC).isoformat()
        await self._write(conversation_id, session)
        return session

    async def search_conversations(
        self,
        query: str,
        *,
        owner: str | None,
        org_id: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        normalized_query = query.strip().lower()
        if not normalized_query:
            return []

        sessions = await self.export_owner_data(owner=owner or "", limit=5000)
        if owner:
            sessions = [s for s in sessions if s.get("owner") == owner]
        if org_id:
            sessions = [s for s in sessions if s.get("org_id") == org_id]

        results = []
        for session in sessions:
            title = session.get("title", "")
            turns = session.get("turns", [])
            matched = False

            if normalized_query in title.lower():
                matched = True
            else:
                for turn in turns:
                    if isinstance(turn, dict):
                        text = turn.get("text", "")
                        if normalized_query in text.lower():
                            matched = True
                            break

            if matched:
                results.append(
                    {
                        "conversation_id": session.get("conversation_id"),
                        "title": title,
                        "updated_at": session.get("updated_at"),
                        "match_type": "title"
                        if normalized_query in title.lower()
                        else "message",
                    }
                )

        results.sort(key=lambda item: item["updated_at"], reverse=True)
        return results[: max(1, min(limit, 100))]

    async def set_share(
        self,
        conversation_id: str,
        share_id: str,
        expires_at: datetime,
    ) -> None:
        key = self._share_key(share_id)
        payload = {
            "conversation_id": conversation_id,
            "expires_at": expires_at.isoformat(),
        }

        if self._redis is not None:
            try:
                ttl = int((expires_at - datetime.now(UTC)).total_seconds())
                await self._redis.set(key, json.dumps(payload), ex=max(ttl, 3600))
            except Exception:
                pass

        async with self._lock:
            self._share_memory[share_id] = json.loads(json.dumps(payload))

    async def get_share_conversation(self, share_id: str) -> str | None:
        key = self._share_key(share_id)

        if self._redis is not None:
            try:
                raw = await self._redis.get(key)
                if raw:
                    payload = json.loads(raw)
                    expires_at = payload.get("expires_at")
                    if expires_at:
                        exp = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
                        if exp < datetime.now(UTC):
                            return None
                    return payload.get("conversation_id")
            except Exception:
                pass

        async with self._lock:
            payload = self._share_memory.get(share_id)
            if payload:
                expires_at = payload.get("expires_at")
                if expires_at:
                    exp = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
                    if exp < datetime.now(UTC):
                        return None
                return payload.get("conversation_id")
        return None

    @staticmethod
    def _share_key(share_id: str) -> str:
        return f"share:{share_id}"

    async def set_typing(
        self,
        conversation_id: str,
        user_id: str,
    ) -> None:
        key = self._typing_key(conversation_id, user_id)
        if self._redis is not None:
            try:
                await self._redis.setex(key, TYPING_CACHE_TTL, "1")
            except Exception:
                pass
        async with self._lock:
            now = time.monotonic()
            for cache_key, expires_at in list(self._typing_memory.items()):
                if expires_at <= now:
                    self._typing_memory.pop(cache_key, None)
            self._typing_memory[key] = now + TYPING_CACHE_TTL

    async def get_typing_users(
        self,
        conversation_id: str,
        exclude_user: str | None = None,
    ) -> list[str]:
        pattern = self._typing_key(conversation_id, "*")
        users = []

        if self._redis is not None:
            try:
                keys = await self._redis.keys(pattern)
                for key in keys:
                    user_id = key.split(":")[-1]
                    if user_id != exclude_user:
                        users.append(user_id)
            except Exception:
                pass

        async with self._lock:
            now = time.monotonic()
            for key, expires_at in list(self._typing_memory.items()):
                if expires_at <= now:
                    self._typing_memory.pop(key, None)
                    continue
                if key.startswith(f"typing:{conversation_id}:"):
                    user_id = key.split(":")[-1]
                    if user_id != exclude_user and user_id not in users:
                        users.append(user_id)

        return users[:5]

    @staticmethod
    def _typing_key(conversation_id: str, user_id: str) -> str:
        return f"typing:{conversation_id}:{user_id}"

    async def get_stream_request(
        self,
        conversation_id: str,
        request_id: str,
    ) -> dict[str, Any] | None:
        key = self._stream_request_key(conversation_id, request_id)
        if self._redis is not None:
            try:
                raw = await self._redis.get(key)
                if raw:
                    return json.loads(raw)
            except Exception:
                pass

        async with self._lock:
            cached = self._stream_request_memory.get(key)
            return json.loads(json.dumps(cached)) if cached is not None else None

    async def set_stream_request(
        self,
        conversation_id: str,
        request_id: str,
        payload: dict[str, Any],
    ) -> None:
        key = self._stream_request_key(conversation_id, request_id)
        snapshot = json.loads(json.dumps(payload))

        if self._redis is not None:
            try:
                await self._redis.set(key, json.dumps(snapshot), ex=self._ttl_seconds)
            except Exception:
                pass

        async with self._lock:
            self._stream_request_memory[key] = json.loads(json.dumps(snapshot))

    async def get_request_record(
        self,
        conversation_id: str,
        request_id: str,
    ) -> dict[str, Any] | None:
        key = self._request_record_key(conversation_id, request_id)
        if self._redis is not None:
            try:
                raw = await self._redis.get(key)
                if raw:
                    return json.loads(raw)
            except Exception:
                pass

        async with self._lock:
            cached = self._request_record_memory.get(key)
            return json.loads(json.dumps(cached)) if cached is not None else None

    async def set_request_record(
        self,
        conversation_id: str,
        request_id: str,
        payload: dict[str, Any],
    ) -> None:
        key = self._request_record_key(conversation_id, request_id)
        snapshot = json.loads(json.dumps(payload))

        if self._redis is not None:
            try:
                await self._redis.set(key, json.dumps(snapshot), ex=self._ttl_seconds)
            except Exception:
                pass

        async with self._lock:
            self._request_record_memory[key] = json.loads(json.dumps(snapshot))

    async def _write(self, conversation_id: str, payload: dict[str, Any]) -> None:
        key = self._key(conversation_id)

        if self._redis is not None:
            try:
                await self._redis.set(key, json.dumps(payload), ex=self._ttl_seconds)
            except Exception:
                pass

        async with self._lock:
            self._memory_store[conversation_id] = json.loads(json.dumps(payload))

    @staticmethod
    def _key(conversation_id: str) -> str:
        return f"conversation:{conversation_id}"

    @staticmethod
    def _stream_request_key(conversation_id: str, request_id: str) -> str:
        return f"conversation:{conversation_id}:stream-request:{request_id}"

    @staticmethod
    def _request_record_key(conversation_id: str, request_id: str) -> str:
        return f"conversation:{conversation_id}:request:{request_id}"
