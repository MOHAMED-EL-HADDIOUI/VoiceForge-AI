from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException, Request, UploadFile, File
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


LOGGER = logging.getLogger("voiceforge.voice_cloning")


def _configure_logging(level: str) -> None:
    resolved = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=resolved, format="%(asctime)s %(levelname)s %(name)s %(message)s")


class VoiceCloningSettings(BaseSettings):
    service_name: str = "voiceforge-voice-cloning"
    log_level: str = "INFO"
    storage_path: str = "artifacts/voice-clones"
    max_audio_size_mb: int = Field(default=50, ge=1, le=500)
    min_audio_duration_seconds: float = Field(default=3.0, ge=1.0, le=60.0)
    embedding_model: str = "wavlm-base-plus"
    enable_fine_tuning: bool = False
    fine_tune_steps: int = Field(default=1000, ge=100, le=10000)

    model_config = SettingsConfigDict(env_prefix="VOICEFORGE_VOICE_CLONING_", extra="ignore")


class VoiceCloneRequest(BaseModel):
    voice_id: str = Field(min_length=1, max_length=128)
    owner: str = Field(min_length=1, max_length=320)
    display_name: str = Field(min_length=1, max_length=100)
    audio_base64: str = Field(min_length=1)
    language: str = Field(default="en", min_length=2, max_length=10)
    metadata: dict[str, Any] = Field(default_factory=dict)


class VoiceSynthesisRequest(BaseModel):
    voice_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=5000)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: float = Field(default=1.0, ge=0.5, le=2.0)


class VoiceEmbeddingExtractor:
    """Mock embedding extractor - replace with real model in production"""
    
    def __init__(self, model_name: str):
        self.model_name = model_name
        self.embedding_dim = 512
    
    async def extract(self, audio_bytes: bytes) -> list[float]:
        """Extract voice embedding from audio"""
        await asyncio.sleep(0.1)  # Simulate processing
        
        # Generate deterministic embedding based on audio hash
        audio_hash = hashlib.sha256(audio_bytes).digest()
        embedding = [float(b) / 255.0 for b in audio_hash[:self.embedding_dim]]
        
        return embedding


class VoiceCloner:
    """Mock voice cloner - replace with real model in production"""
    
    def __init__(self, enable_fine_tuning: bool, fine_tune_steps: int):
        self.enable_fine_tuning = enable_fine_tuning
        self.fine_tune_steps = fine_tune_steps
    
    async def clone_voice(self, audio_bytes: bytes, embedding: list[float]) -> dict[str, Any]:
        """Clone voice from audio and embedding"""
        await asyncio.sleep(0.5)  # Simulate cloning
        
        return {
            "model_id": f"cloned-{uuid.uuid4().hex[:8]}",
            "embedding_dim": len(embedding),
            "fine_tuned": self.enable_fine_tuning,
            "steps": self.fine_tune_steps if self.enable_fine_tuning else 0,
        }
    
    async def synthesize(self, text: str, voice_model: dict[str, Any], speed: float, pitch: float) -> bytes:
        """Synthesize speech with cloned voice"""
        await asyncio.sleep(0.3)  # Simulate synthesis
        
        # Return mock audio (simple WAV header + silence)
        sample_rate = 24000
        duration_seconds = len(text) / 15.0  # ~15 chars per second
        num_samples = int(sample_rate * duration_seconds)
        
        # WAV header
        wav_header = bytearray([
            0x52, 0x49, 0x46, 0x46,  # "RIFF"
            0x00, 0x00, 0x00, 0x00,  # File size (placeholder)
            0x57, 0x41, 0x56, 0x45,  # "WAVE"
            0x66, 0x6D, 0x74, 0x20,  # "fmt "
            0x10, 0x00, 0x00, 0x00,  # Subchunk size
            0x01, 0x00,              # Audio format (PCM)
            0x01, 0x00,              # Num channels (mono)
            0xC0, 0x5D, 0x00, 0x00,  # Sample rate (24000)
            0x80, 0xBB, 0x00, 0x00,  # Byte rate
            0x02, 0x00,              # Block align
            0x10, 0x00,              # Bits per sample
            0x64, 0x61, 0x74, 0x61,  # "data"
            0x00, 0x00, 0x00, 0x00,  # Data size (placeholder)
        ])
        
        # Silence data
        audio_data = bytes(num_samples * 2)
        
        return bytes(wav_header) + audio_data


@dataclass(slots=True)
class VoiceCloneRecord:
    voice_id: str
    owner: str
    display_name: str
    embedding: list[float]
    model_data: dict[str, Any]
    language: str
    metadata: dict[str, Any]
    created_at: datetime
    audio_path: str | None = None


class VoiceCloneStore:
    def __init__(self, storage_path: str):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.voices: dict[str, VoiceCloneRecord] = {}
        self.lock = Lock()
    
    def save_voice(self, record: VoiceCloneRecord) -> None:
        with self.lock:
            self.voices[record.voice_id] = record
    
    def get_voice(self, voice_id: str) -> VoiceCloneRecord | None:
        with self.lock:
            return self.voices.get(voice_id)
    
    def list_voices(self, owner: str | None = None) -> list[dict[str, Any]]:
        with self.lock:
            voices = list(self.voices.values())
        
        if owner:
            voices = [v for v in voices if v.owner == owner]
        
        return [
            {
                "voice_id": v.voice_id,
                "owner": v.owner,
                "display_name": v.display_name,
                "language": v.language,
                "created_at": v.created_at.isoformat(),
                "metadata": v.metadata,
            }
            for v in voices
        ]
    
    def delete_voice(self, voice_id: str, owner: str) -> bool:
        with self.lock:
            voice = self.voices.get(voice_id)
            if not voice or voice.owner != owner:
                return False
            del self.voices[voice_id]
            return True


@dataclass(slots=True)
class AppState:
    settings: VoiceCloningSettings
    store: VoiceCloneStore
    embedding_extractor: VoiceEmbeddingExtractor
    voice_cloner: VoiceCloner
    metrics_lock: Lock = field(default_factory=Lock)
    clones_created: int = 0
    synthesis_requests: int = 0


def create_app(settings: VoiceCloningSettings | None = None) -> FastAPI:
    resolved_settings = settings or VoiceCloningSettings()
    _configure_logging(resolved_settings.log_level)
    
    state = AppState(
        settings=resolved_settings,
        store=VoiceCloneStore(resolved_settings.storage_path),
        embedding_extractor=VoiceEmbeddingExtractor(resolved_settings.embedding_model),
        voice_cloner=VoiceCloner(
            enable_fine_tuning=resolved_settings.enable_fine_tuning,
            fine_tune_steps=resolved_settings.fine_tune_steps,
        ),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        LOGGER.info("voice_cloning_service_started")
        try:
            yield
        finally:
            LOGGER.info("voice_cloning_service_stopped")

    app = FastAPI(
        title="VoiceForge Voice Cloning",
        version="0.1.0",
        description="Voice cloning and custom voice synthesis service",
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
            clones = state.clones_created
            synthesis = state.synthesis_requests
        
        return f"""# HELP voiceforge_voice_clones_created_total Total voice clones created
# TYPE voiceforge_voice_clones_created_total counter
voiceforge_voice_clones_created_total {clones}
# HELP voiceforge_voice_synthesis_requests_total Total synthesis requests
# TYPE voiceforge_voice_synthesis_requests_total counter
voiceforge_voice_synthesis_requests_total {synthesis}
"""

    @app.post("/v1/voices/clone")
    async def clone_voice(payload: VoiceCloneRequest) -> dict[str, Any]:
        # Decode audio
        try:
            audio_bytes = base64.b64decode(payload.audio_base64)
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Invalid base64 audio") from exc
        
        # Check size
        max_bytes = state.settings.max_audio_size_mb * 1024 * 1024
        if len(audio_bytes) > max_bytes:
            raise HTTPException(status_code=413, detail="Audio file too large")
        
        # Extract embedding
        embedding = await state.embedding_extractor.extract(audio_bytes)
        
        # Clone voice
        model_data = await state.voice_cloner.clone_voice(audio_bytes, embedding)
        
        # Save record
        record = VoiceCloneRecord(
            voice_id=payload.voice_id,
            owner=payload.owner,
            display_name=payload.display_name,
            embedding=embedding,
            model_data=model_data,
            language=payload.language,
            metadata=payload.metadata,
            created_at=datetime.now(UTC),
        )
        state.store.save_voice(record)
        
        with state.metrics_lock:
            state.clones_created += 1
        
        return {
            "voice_id": record.voice_id,
            "display_name": record.display_name,
            "language": record.language,
            "embedding_dim": len(embedding),
            "model_id": model_data["model_id"],
            "created_at": record.created_at.isoformat(),
        }

    @app.get("/v1/voices")
    async def list_voices(owner: str | None = None) -> dict[str, Any]:
        voices = state.store.list_voices(owner=owner)
        return {"count": len(voices), "voices": voices}

    @app.get("/v1/voices/{voice_id}")
    async def get_voice(voice_id: str) -> dict[str, Any]:
        voice = state.store.get_voice(voice_id)
        if not voice:
            raise HTTPException(status_code=404, detail="Voice not found")
        
        return {
            "voice_id": voice.voice_id,
            "owner": voice.owner,
            "display_name": voice.display_name,
            "language": voice.language,
            "embedding_dim": len(voice.embedding),
            "created_at": voice.created_at.isoformat(),
            "metadata": voice.metadata,
        }

    @app.delete("/v1/voices/{voice_id}")
    async def delete_voice(voice_id: str, owner: str) -> dict[str, Any]:
        deleted = state.store.delete_voice(voice_id, owner)
        if not deleted:
            raise HTTPException(status_code=404, detail="Voice not found or unauthorized")
        
        return {"ok": True, "voice_id": voice_id}

    @app.post("/v1/voices/{voice_id}/synthesize")
    async def synthesize_speech(voice_id: str, payload: VoiceSynthesisRequest) -> Response:
        voice = state.store.get_voice(voice_id)
        if not voice:
            raise HTTPException(status_code=404, detail="Voice not found")
        
        audio_bytes = await state.voice_cloner.synthesize(
            text=payload.text,
            voice_model=voice.model_data,
            speed=payload.speed,
            pitch=payload.pitch,
        )
        
        with state.metrics_lock:
            state.synthesis_requests += 1
        
        return Response(content=audio_bytes, media_type="audio/wav")

    return app


app = create_app()
