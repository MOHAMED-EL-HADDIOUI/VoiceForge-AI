from __future__ import annotations

import asyncio
import base64
import logging
import time
import wave
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from io import BytesIO
from threading import Lock
from typing import Any

from fastapi import FastAPI, HTTPException, Response, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

try:
    import numpy as np
    from scipy import signal
    from .audio_processor import AudioProcessor, AudioConfig, AudioProcessingError
    from .effects import EffectChain
    AUDIO_LIBS_AVAILABLE = True
except ImportError:
    np = None
    signal = None
    AudioProcessor = None
    AudioConfig = None
    AudioProcessingError = None
    EffectChain = None
    AUDIO_LIBS_AVAILABLE = False


LOGGER = logging.getLogger("voiceforge.voice_effects")


def _configure_logging(level: str) -> None:
    resolved = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=resolved, format="%(asctime)s %(levelname)s %(name)s %(message)s")


class VoiceEffectsSettings(BaseSettings):
    service_name: str = "voiceforge-voice-effects"
    log_level: str = "INFO"
    max_audio_size_mb: int = Field(default=10, ge=1, le=500)
    sample_rate: int = Field(default=24000, ge=8000, le=48000)

    model_config = SettingsConfigDict(env_prefix="VOICEFORGE_VOICE_EFFECTS_", extra="ignore")


class VoiceEffectRequest(BaseModel):
    audio_base64: str = Field(min_length=1, description="Base64-encoded audio data")
    effects: list[dict[str, Any]] = Field(min_length=1, description="List of effects to apply")
    output_format: str = Field(default="wav", description="Output audio format")
    
    @field_validator("effects")
    @classmethod
    def validate_effects(cls, v: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not v:
            raise ValueError("At least one effect must be specified")
        for effect in v:
            if "type" not in effect:
                raise ValueError("Each effect must have a 'type' field")
        return v


class VoiceEffectProcessor:
    """Apply audio effects to voice recordings"""
    
    def __init__(self, sample_rate: int):
        self.sample_rate = sample_rate
    
    async def apply_effects(self, audio_bytes: bytes, effects: list[dict[str, Any]]) -> bytes:
        """Apply a chain of effects to audio"""
        if np is None or signal is None:
            return audio_bytes  # Return original if scipy not available
        
        # Parse WAV
        audio_data = await asyncio.to_thread(self._parse_wav, audio_bytes)
        
        # Apply each effect
        for effect in effects:
            effect_type = effect.get("type", "").lower()
            params = effect.get("params", {})
            
            if effect_type == "pitch_shift":
                audio_data = await asyncio.to_thread(self._pitch_shift, audio_data, params)
            elif effect_type == "speed_change":
                audio_data = await asyncio.to_thread(self._speed_change, audio_data, params)
            elif effect_type == "reverb":
                audio_data = await asyncio.to_thread(self._reverb, audio_data, params)
            elif effect_type == "echo":
                audio_data = await asyncio.to_thread(self._echo, audio_data, params)
            elif effect_type == "noise_reduction":
                audio_data = await asyncio.to_thread(self._noise_reduction, audio_data, params)
            elif effect_type == "normalize":
                audio_data = await asyncio.to_thread(self._normalize, audio_data, params)
            elif effect_type == "bass_boost":
                audio_data = await asyncio.to_thread(self._bass_boost, audio_data, params)
            elif effect_type == "treble_boost":
                audio_data = await asyncio.to_thread(self._treble_boost, audio_data, params)
        
        # Convert back to WAV
        return await asyncio.to_thread(self._to_wav, audio_data)
    
    def _parse_wav(self, audio_bytes: bytes) -> np.ndarray:
        """Parse WAV bytes to numpy array"""
        with wave.open(BytesIO(audio_bytes), 'rb') as wav:
            frames = wav.readframes(wav.getnframes())
            audio = np.frombuffer(frames, dtype=np.int16)
            return audio.astype(np.float32) / 32768.0
    
    def _to_wav(self, audio_data: np.ndarray) -> bytes:
        """Convert numpy array to WAV bytes"""
        audio_int16 = (audio_data * 32767).astype(np.int16)
        
        buffer = BytesIO()
        with wave.open(buffer, 'wb') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(self.sample_rate)
            wav.writeframes(audio_int16.tobytes())
        
        return buffer.getvalue()
    
    def _pitch_shift(self, audio: np.ndarray, params: dict) -> np.ndarray:
        """Shift pitch by semitones"""
        semitones = params.get("semitones", 0)
        if semitones == 0:
            return audio
        
        # Simple pitch shift using resampling
        factor = 2 ** (semitones / 12)
        indices = np.arange(0, len(audio), factor)
        return np.interp(indices, np.arange(len(audio)), audio)
    
    def _speed_change(self, audio: np.ndarray, params: dict) -> np.ndarray:
        """Change playback speed"""
        speed = params.get("speed", 1.0)
        if speed == 1.0:
            return audio
        
        indices = np.arange(0, len(audio), speed)
        return np.interp(indices, np.arange(len(audio)), audio)
    
    def _reverb(self, audio: np.ndarray, params: dict) -> np.ndarray:
        """Add reverb effect"""
        room_size = params.get("room_size", 0.5)
        damping = params.get("damping", 0.5)
        
        # Simple reverb using comb filters
        delay_samples = int(self.sample_rate * 0.05 * room_size)
        decay = 0.5 * (1 - damping)
        
        reverb = np.zeros_like(audio)
        for i in range(len(audio)):
            reverb[i] = audio[i]
            if i >= delay_samples:
                reverb[i] += reverb[i - delay_samples] * decay
        
        return audio * 0.7 + reverb * 0.3
    
    def _echo(self, audio: np.ndarray, params: dict) -> np.ndarray:
        """Add echo effect"""
        delay_ms = params.get("delay_ms", 300)
        decay = params.get("decay", 0.5)
        
        delay_samples = int(self.sample_rate * delay_ms / 1000)
        echo = np.zeros_like(audio)
        
        for i in range(len(audio)):
            echo[i] = audio[i]
            if i >= delay_samples:
                echo[i] += audio[i - delay_samples] * decay
        
        return echo
    
    def _noise_reduction(self, audio: np.ndarray, params: dict) -> np.ndarray:
        """Reduce background noise"""
        strength = params.get("strength", 0.5)
        
        # Simple noise gate
        threshold = np.percentile(np.abs(audio), 10) * (1 + strength)
        mask = np.abs(audio) > threshold
        return audio * mask
    
    def _normalize(self, audio: np.ndarray, params: dict) -> np.ndarray:
        """Normalize audio levels"""
        target_level = params.get("target_level", 0.9)
        
        max_val = np.max(np.abs(audio))
        if max_val > 0:
            return audio * (target_level / max_val)
        return audio
    
    def _bass_boost(self, audio: np.ndarray, params: dict) -> np.ndarray:
        """Boost bass frequencies"""
        gain_db = params.get("gain_db", 6)
        
        # Low-pass filter
        cutoff = 200  # Hz
        nyquist = self.sample_rate / 2
        normalized_cutoff = cutoff / nyquist
        b, a = signal.butter(2, normalized_cutoff, btype='low')
        
        bass = signal.filtfilt(b, a, audio)
        gain = 10 ** (gain_db / 20)
        
        return audio + bass * (gain - 1)
    
    def _treble_boost(self, audio: np.ndarray, params: dict) -> np.ndarray:
        """Boost treble frequencies"""
        gain_db = params.get("gain_db", 6)
        
        # High-pass filter
        cutoff = 3000  # Hz
        nyquist = self.sample_rate / 2
        normalized_cutoff = cutoff / nyquist
        b, a = signal.butter(2, normalized_cutoff, btype='high')
        
        treble = signal.filtfilt(b, a, audio)
        gain = 10 ** (gain_db / 20)
        
        return audio + treble * (gain - 1)


@dataclass(slots=True)
class AppState:
    settings: VoiceEffectsSettings
    processor: VoiceEffectProcessor | None
    audio_processor: AudioProcessor | None
    effect_chain: EffectChain | None
    metrics_lock: Lock = field(default_factory=Lock)
    effects_applied: int = 0
    errors_total: int = 0
    processing_time_ms: float = 0.0


def create_app(settings: VoiceEffectsSettings | None = None) -> FastAPI:
    resolved_settings = settings or VoiceEffectsSettings()
    _configure_logging(resolved_settings.log_level)
    
    # Initialize audio processing components
    audio_processor = None
    effect_chain = None
    basic_processor = None
    
    if AUDIO_LIBS_AVAILABLE:
        try:
            audio_config = AudioConfig(
                sample_rate=resolved_settings.sample_rate,
                bit_depth=16,
                channels=1,
                max_duration_seconds=resolved_settings.max_audio_size_mb * 8.0,  # Rough estimate
            )
            audio_processor = AudioProcessor(audio_config)
            effect_chain = EffectChain(audio_processor)
            LOGGER.info("Professional audio processing enabled")
        except Exception as exc:
            LOGGER.warning(f"Failed to initialize professional audio processor: {exc}")
            basic_processor = VoiceEffectProcessor(resolved_settings.sample_rate)
    else:
        LOGGER.warning("scipy/numpy not available, using basic audio processing")
        basic_processor = VoiceEffectProcessor(resolved_settings.sample_rate)
    
    state = AppState(
        settings=resolved_settings,
        processor=basic_processor,
        audio_processor=audio_processor,
        effect_chain=effect_chain,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        LOGGER.info("voice_effects_service_started")
        try:
            yield
        finally:
            LOGGER.info("voice_effects_service_stopped")

    app = FastAPI(
        title="VoiceForge Voice Effects",
        version="0.1.0",
        description="Real-time voice effects processing",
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
            effects = state.effects_applied
            errors = state.errors_total
            avg_time = state.processing_time_ms / max(effects, 1)
        
        return f"""# HELP voiceforge_voice_effects_applied_total Total effects applied
# TYPE voiceforge_voice_effects_applied_total counter
voiceforge_voice_effects_applied_total {effects}
# HELP voiceforge_voice_effects_errors_total Total processing errors
# TYPE voiceforge_voice_effects_errors_total counter
voiceforge_voice_effects_errors_total {errors}
# HELP voiceforge_voice_effects_avg_processing_ms Average processing time
# TYPE voiceforge_voice_effects_avg_processing_ms gauge
voiceforge_voice_effects_avg_processing_ms {avg_time:.2f}
"""

    @app.get("/v1/effects")
    async def list_effects() -> dict[str, Any]:
        """List available voice effects"""
        return {
            "effects": [
                {
                    "type": "pitch_shift",
                    "description": "Shift pitch up or down",
                    "params": {"semitones": {"type": "float", "range": [-12, 12], "default": 0}},
                },
                {
                    "type": "speed_change",
                    "description": "Change playback speed",
                    "params": {"speed": {"type": "float", "range": [0.5, 2.0], "default": 1.0}},
                },
                {
                    "type": "reverb",
                    "description": "Add room reverb",
                    "params": {
                        "room_size": {"type": "float", "range": [0, 1], "default": 0.5},
                        "damping": {"type": "float", "range": [0, 1], "default": 0.5},
                    },
                },
                {
                    "type": "echo",
                    "description": "Add echo effect",
                    "params": {
                        "delay_ms": {"type": "int", "range": [50, 1000], "default": 300},
                        "decay": {"type": "float", "range": [0, 1], "default": 0.5},
                    },
                },
                {
                    "type": "noise_reduction",
                    "description": "Reduce background noise",
                    "params": {"strength": {"type": "float", "range": [0, 1], "default": 0.5}},
                },
                {
                    "type": "normalize",
                    "description": "Normalize audio levels",
                    "params": {"target_level": {"type": "float", "range": [0, 1], "default": 0.9}},
                },
                {
                    "type": "bass_boost",
                    "description": "Boost bass frequencies",
                    "params": {"gain_db": {"type": "float", "range": [0, 12], "default": 6}},
                },
                {
                    "type": "treble_boost",
                    "description": "Boost treble frequencies",
                    "params": {"gain_db": {"type": "float", "range": [0, 12], "default": 6}},
                },
            ]
        }

    @app.post("/v1/effects/apply")
    async def apply_effects(request: Request, payload: VoiceEffectRequest) -> Response:
        """Apply effects to audio with production-grade processing"""
        start_time = time.time()
        
        # Decode audio
        try:
            audio_bytes = base64.b64decode(payload.audio_base64)
        except Exception as exc:
            LOGGER.error(f"Invalid base64 audio: {exc}")
            with state.metrics_lock:
                state.errors_total += 1
            raise HTTPException(status_code=422, detail="Invalid base64 audio") from exc
        
        # Check size
        max_bytes = state.settings.max_audio_size_mb * 1024 * 1024
        if len(audio_bytes) > max_bytes:
            LOGGER.warning(f"Audio too large: {len(audio_bytes)} bytes")
            with state.metrics_lock:
                state.errors_total += 1
            raise HTTPException(status_code=413, detail="Audio file too large")
        
        # Use professional audio processing if available
        if state.effect_chain and state.audio_processor:
            try:
                # Parse WAV
                audio_data = await asyncio.to_thread(
                    state.audio_processor.normalize_audio,
                    await asyncio.to_thread(_parse_wav_simple, audio_bytes)
                )
                
                # Validate audio
                state.audio_processor.validate_audio(audio_data)
                
                # Apply effect chain
                processed = await asyncio.to_thread(
                    state.effect_chain.apply_chain,
                    audio_data,
                    payload.effects
                )
                
                # Apply limiter to prevent clipping
                processed = await asyncio.to_thread(
                    state.audio_processor.apply_limiter,
                    processed
                )
                
                # Convert back to WAV
                processed_bytes = await asyncio.to_thread(
                    _to_wav_simple,
                    state.audio_processor.denormalize_audio(processed),
                    state.settings.sample_rate
                )
                
                LOGGER.info(f"Applied {len(payload.effects)} effects using professional processor")
            
            except AudioProcessingError as exc:
                LOGGER.error(f"Audio processing error: {exc}")
                with state.metrics_lock:
                    state.errors_total += 1
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            
            except Exception as exc:
                LOGGER.error(f"Unexpected error in professional processor: {exc}")
                with state.metrics_lock:
                    state.errors_total += 1
                raise HTTPException(status_code=500, detail="Audio processing failed") from exc
        
        # Fallback to basic processing
        elif state.processor:
            try:
                processed_bytes = await state.processor.apply_effects(audio_bytes, payload.effects)
                LOGGER.info(f"Applied {len(payload.effects)} effects using basic processor")
            except Exception as exc:
                LOGGER.error(f"Basic processor error: {exc}")
                with state.metrics_lock:
                    state.errors_total += 1
                raise HTTPException(status_code=500, detail="Audio processing failed") from exc
        
        else:
            LOGGER.error("No audio processor available")
            with state.metrics_lock:
                state.errors_total += 1
            raise HTTPException(status_code=503, detail="Audio processing unavailable")
        
        # Update metrics
        processing_time = (time.time() - start_time) * 1000
        with state.metrics_lock:
            state.effects_applied += len(payload.effects)
            state.processing_time_ms += processing_time
        
        LOGGER.debug(f"Processing completed in {processing_time:.2f}ms")
        
        return Response(content=processed_bytes, media_type="audio/wav")

    return app


def _parse_wav_simple(audio_bytes: bytes) -> np.ndarray:
    """Parse WAV bytes to numpy array"""
    with wave.open(BytesIO(audio_bytes), 'rb') as wav:
        frames = wav.readframes(wav.getnframes())
        audio = np.frombuffer(frames, dtype=np.int16)
        return audio


def _to_wav_simple(audio_data: np.ndarray, sample_rate: int) -> bytes:
    """Convert numpy array to WAV bytes"""
    buffer = BytesIO()
    with wave.open(buffer, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(audio_data.tobytes())
    return buffer.getvalue()


app = create_app()
