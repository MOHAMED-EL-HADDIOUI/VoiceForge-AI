"""
Whisper Backend using openai-whisper library
Real ASR implementation
"""
from __future__ import annotations

import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Protocol

from .whisper_loader import WhisperASRModel

LOGGER = logging.getLogger("voiceforge.model_server.asr.whisper")


class ASRBackend(Protocol):
    """ASR Backend protocol"""
    backend_name: str

    async def startup(self) -> None:
        ...

    async def readiness(self) -> tuple[bool, str]:
        ...

    async def transcribe(self, *, audio_bytes: bytes, language: str | None) -> str:
        ...

    async def transcribe_batch(
        self,
        *,
        requests: list,
    ) -> list[str]:
        ...

    async def close(self) -> None:
        ...


class WhisperBackend:
    """Whisper ASR backend using openai-whisper"""
    
    backend_name = "whisper"
    
    def __init__(
        self,
        model_size: str = "base",
        device: str = "auto",
        download_root: str | None = None,
    ):
        self.model_size = model_size
        self.device = device
        self.download_root = download_root
        
        self._model = WhisperASRModel(
            model_size=model_size,
            device=device,
            download_root=download_root,
        )
    
    async def startup(self) -> None:
        """Load Whisper model"""
        LOGGER.info(f"whisper_backend_startup model_size={self.model_size}")
        try:
            await self._model.load()
            LOGGER.info("whisper_backend_ready")
        except Exception as exc:
            LOGGER.exception("whisper_backend_startup_failed")
            raise RuntimeError(f"Failed to load Whisper model: {exc}") from exc
    
    async def readiness(self) -> tuple[bool, str]:
        """Check if model is ready"""
        if self._model.is_loaded:
            return True, "whisper_ready"
        return False, "whisper_not_loaded"
    
    async def transcribe(self, *, audio_bytes: bytes, language: str | None) -> str:
        """Transcribe audio bytes to text"""
        if not self._model.is_loaded:
            raise RuntimeError("Whisper model is not loaded")
        
        try:
            # Save audio bytes to temporary file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                f.write(audio_bytes)
                temp_path = Path(f.name)
            
            try:
                # Transcribe
                result = await self._model.transcribe(
                    audio=temp_path,
                    language=language,
                    task="transcribe",
                )
                
                # Extract text
                text = result.get("text", "").strip()
                if not text:
                    raise RuntimeError("Empty transcription result")
                
                return text
            finally:
                # Clean up temp file
                try:
                    temp_path.unlink(missing_ok=True)
                except Exception:
                    pass
        except Exception as exc:
            LOGGER.error(f"transcription_failed: {exc}")
            raise
    
    async def transcribe_batch(
        self,
        *,
        requests: list,
    ) -> list[str]:
        """Transcribe multiple audio files"""
        if not self._model.is_loaded:
            raise RuntimeError("Whisper model is not loaded")
        
        results = []
        for request in requests:
            try:
                text = await self.transcribe(
                    audio_bytes=request.audio_bytes,
                    language=request.language,
                )
                results.append(text)
            except Exception as exc:
                LOGGER.error(f"batch_transcription_failed: {exc}")
                results.append(f"[transcription error: {exc}]")
        
        return results
    
    async def close(self) -> None:
        """Unload model"""
        self._model.unload()
