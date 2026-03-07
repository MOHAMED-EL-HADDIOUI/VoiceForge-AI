from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from redis.asyncio import Redis


LOGGER = logging.getLogger("voiceforge.collaboration")


def _configure_logging(level: str) -> None:
    resolved = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=resolved, format="%(asctime)s %(levelname)s %(name)s %(message)s")


class CollaborationSettings(BaseSettings):
    service_name: str = "voiceforge-collaboration"
    log_level: str = "INFO"
    redis_url: str = "redis://localhost:6379/0"
    redis_prefix: str = "voiceforge:collab"
    max_room_participants: int = Field(default=50, ge=2, le=500)
    presence_ttl_seconds: int = Field(default=30, ge=5, le=300)
    room_ttl_seconds: int = Field(default=86400, ge=300, le=7 * 24 * 3600)

    model_config = SettingsConfigDict(env_prefix="VOICEFORGE_COLLABORATION_", extra="ignore")


class RoomCreateRequest(BaseModel):
    room_id: str = Field(min_length=1, max_length=128)
    conversation_id: str | None = Field(default=None, max_length=128)
    owner: str = Field(min_length=1, max_length=320)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RoomJoinRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=320)
    display_name: str = Field(min_length=1, max_length=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CollaborationEvent(BaseModel):
    event_type: str = Field(min_length=1, max_length=64)
    room_id: str = Field(min_length=1, max_length=128)
    user_id: str = Field(min_length=1, max_length=320)
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: str | None = None


@dataclass(slots=True)
class ConnectionManager:
    active_connections: dict[str, dict[str, WebSocket]] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def connect(self, room_id: str, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self.lock:
            if room_id not in self.active_connections:
                self.active_connections[room_id] = {}
            self.active_connections[room_id][user_id] = websocket

    async def disconnect(self, room_id: str, user_id: str) -> None:
        async with self.lock:
            if room_id in self.active_connections:
                self.active_connections[room_id].pop(user_id, None)
                if not self.active_connections[room_id]:
                    del self.active_connections[room_id]

    async def broadcast(self, room_id: str, message: dict[str, Any], exclude_user: str | None = None) -> None:
        async with self.lock:
            connections = self.active_connections.get(room_id, {}).copy()
        
        for user_id, websocket in connections.items():
            if exclude_user and user_id == exclude_user:
                continue
            try:
                await websocket.send_json(message)
            except Exception:
                pass


class CollaborationStore:
    def __init__(self, redis_url: str, redis_prefix: str, room_ttl_seconds: int, presence_ttl_seconds: int):
        self._redis_url = redis_url
        self._redis_prefix = redis_prefix
        self._room_ttl = room_ttl_seconds
        self._presence_ttl = presence_ttl_seconds
        self._redis: Redis | None = None

    async def connect(self) -> None:
        try:
            self._redis = Redis.from_url(self._redis_url, decode_responses=True)
            await self._redis.ping()
        except Exception:
            self._redis = None

    async def close(self) -> None:
        if self._redis:
            await self._redis.close()

    async def create_room(self, room_id: str, owner: str, conversation_id: str | None, metadata: dict[str, Any]) -> dict[str, Any]:
        if not self._redis:
            raise RuntimeError("Redis not connected")
        
        room_data = {
            "room_id": room_id,
            "owner": owner,
            "conversation_id": conversation_id or room_id,
            "metadata": json.dumps(metadata),
            "created_at": datetime.now(UTC).isoformat(),
        }
        
        key = f"{self._redis_prefix}:room:{room_id}"
        await self._redis.hset(key, mapping=room_data)
        await self._redis.expire(key, self._room_ttl)
        return room_data

    async def get_room(self, room_id: str) -> dict[str, Any] | None:
        if not self._redis:
            return None
        
        key = f"{self._redis_prefix}:room:{room_id}"
        data = await self._redis.hgetall(key)
        if not data:
            return None
        
        return {
            "room_id": data.get("room_id"),
            "owner": data.get("owner"),
            "conversation_id": data.get("conversation_id"),
            "metadata": json.loads(data.get("metadata", "{}")),
            "created_at": data.get("created_at"),
        }

    async def update_presence(self, room_id: str, user_id: str, display_name: str, metadata: dict[str, Any]) -> None:
        if not self._redis:
            return
        
        presence_key = f"{self._redis_prefix}:presence:{room_id}:{user_id}"
        presence_data = {
            "user_id": user_id,
            "display_name": display_name,
            "metadata": json.dumps(metadata),
            "last_seen": datetime.now(UTC).isoformat(),
        }
        await self._redis.hset(presence_key, mapping=presence_data)
        await self._redis.expire(presence_key, self._presence_ttl)
        
        # Add to room participants set
        participants_key = f"{self._redis_prefix}:participants:{room_id}"
        await self._redis.sadd(participants_key, user_id)
        await self._redis.expire(participants_key, self._room_ttl)

    async def get_participants(self, room_id: str) -> list[dict[str, Any]]:
        if not self._redis:
            return []
        
        participants_key = f"{self._redis_prefix}:participants:{room_id}"
        user_ids = await self._redis.smembers(participants_key)
        
        participants = []
        for user_id in user_ids:
            presence_key = f"{self._redis_prefix}:presence:{room_id}:{user_id}"
            data = await self._redis.hgetall(presence_key)
            if data:
                participants.append({
                    "user_id": data.get("user_id"),
                    "display_name": data.get("display_name"),
                    "metadata": json.loads(data.get("metadata", "{}")),
                    "last_seen": data.get("last_seen"),
                })
        
        return participants

    async def remove_participant(self, room_id: str, user_id: str) -> None:
        if not self._redis:
            return
        
        presence_key = f"{self._redis_prefix}:presence:{room_id}:{user_id}"
        await self._redis.delete(presence_key)
        
        participants_key = f"{self._redis_prefix}:participants:{room_id}"
        await self._redis.srem(participants_key, user_id)


@dataclass(slots=True)
class AppState:
    settings: CollaborationSettings
    store: CollaborationStore
    connection_manager: ConnectionManager
    metrics_lock: Lock = field(default_factory=Lock)
    rooms_created: int = 0
    connections_total: int = 0
    messages_broadcast: int = 0


def create_app(settings: CollaborationSettings | None = None) -> FastAPI:
    resolved_settings = settings or CollaborationSettings()
    _configure_logging(resolved_settings.log_level)
    
    state = AppState(
        settings=resolved_settings,
        store=CollaborationStore(
            redis_url=resolved_settings.redis_url,
            redis_prefix=resolved_settings.redis_prefix,
            room_ttl_seconds=resolved_settings.room_ttl_seconds,
            presence_ttl_seconds=resolved_settings.presence_ttl_seconds,
        ),
        connection_manager=ConnectionManager(),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await state.store.connect()
        LOGGER.info("collaboration_service_started")
        try:
            yield
        finally:
            await state.store.close()

    app = FastAPI(
        title="VoiceForge Collaboration",
        version="0.1.0",
        description="Real-time collaboration and presence service",
        lifespan=lifespan,
    )
    app.state.container = state

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready() -> dict[str, str]:
        return {"status": "ready"}

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics() -> str:
        with state.metrics_lock:
            rooms = state.rooms_created
            connections = state.connections_total
            messages = state.messages_broadcast
        
        return f"""# HELP voiceforge_collab_rooms_created_total Total rooms created
# TYPE voiceforge_collab_rooms_created_total counter
voiceforge_collab_rooms_created_total {rooms}
# HELP voiceforge_collab_connections_total Total WebSocket connections
# TYPE voiceforge_collab_connections_total counter
voiceforge_collab_connections_total {connections}
# HELP voiceforge_collab_messages_broadcast_total Total messages broadcast
# TYPE voiceforge_collab_messages_broadcast_total counter
voiceforge_collab_messages_broadcast_total {messages}
"""

    @app.post("/v1/rooms")
    async def create_room(payload: RoomCreateRequest) -> dict[str, Any]:
        room = await state.store.create_room(
            room_id=payload.room_id,
            owner=payload.owner,
            conversation_id=payload.conversation_id,
            metadata=payload.metadata,
        )
        with state.metrics_lock:
            state.rooms_created += 1
        return room

    @app.get("/v1/rooms/{room_id}")
    async def get_room(room_id: str) -> dict[str, Any]:
        room = await state.store.get_room(room_id)
        if not room:
            raise HTTPException(status_code=404, detail="Room not found")
        return room

    @app.get("/v1/rooms/{room_id}/participants")
    async def get_participants(room_id: str) -> dict[str, Any]:
        participants = await state.store.get_participants(room_id)
        return {"room_id": room_id, "count": len(participants), "participants": participants}

    @app.websocket("/v1/rooms/{room_id}/ws")
    async def websocket_endpoint(websocket: WebSocket, room_id: str, user_id: str, display_name: str = "Anonymous"):
        await state.connection_manager.connect(room_id, user_id, websocket)
        with state.metrics_lock:
            state.connections_total += 1
        
        await state.store.update_presence(room_id, user_id, display_name, {})
        
        # Notify others of join
        await state.connection_manager.broadcast(
            room_id,
            {
                "event": "user_joined",
                "room_id": room_id,
                "user_id": user_id,
                "display_name": display_name,
                "timestamp": datetime.now(UTC).isoformat(),
            },
            exclude_user=user_id,
        )
        
        try:
            while True:
                data = await websocket.receive_json()
                event_type = data.get("event_type", "message")
                payload = data.get("payload", {})
                
                # Broadcast to all participants
                message = {
                    "event": event_type,
                    "room_id": room_id,
                    "user_id": user_id,
                    "payload": payload,
                    "timestamp": datetime.now(UTC).isoformat(),
                }
                await state.connection_manager.broadcast(room_id, message)
                
                with state.metrics_lock:
                    state.messages_broadcast += 1
                
                # Update presence
                await state.store.update_presence(room_id, user_id, display_name, {})
        
        except WebSocketDisconnect:
            await state.connection_manager.disconnect(room_id, user_id)
            await state.store.remove_participant(room_id, user_id)
            
            # Notify others of leave
            await state.connection_manager.broadcast(
                room_id,
                {
                    "event": "user_left",
                    "room_id": room_id,
                    "user_id": user_id,
                    "timestamp": datetime.now(UTC).isoformat(),
                },
            )

    return app


app = create_app()
