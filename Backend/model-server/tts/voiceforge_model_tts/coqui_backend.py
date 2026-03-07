"""
Coqui TTS Backend using TTS library
Real text-to-speech implementation
"""
from __future__ import annotations

import io
import logging
import wave
from typing import Protocol

import numpy as np

from .coqui_loader import CoquiTTSModel

LOGGER = logging.getLogger("voiceforge.model_server.tts.coqui")


class TTSBackend(Protocol):
    """TTS Backend protocol"""
    backend_name: str

    async def startup(self) -> None:
        ...

    async def readiness(self) -> tuple[bool, str]:
        ...

    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        speaker_embedding: list[float] | None,
        reference_audio: str | None,
        sample_rate: int | None,
    ) -> bytes:
        ...

    async def synthesize_batch(
        self,
        *,
        requests: list,
    ) -> list[bytes]:
        ...

    async def close(self) -> None:
        ...


def _numpy_to_wav_bytes(audio: np.ndarray, sample_rate: int) -> bytes:
    """Convert numpy array to WAV bytes"""
    # Ensure audio is in correct format
    if audio.dtype != np.int16:
        # Convert float to int16
        if audio.dtype in [np.float32, np.float64]:
            audio = np.clip(audio, -1.0, 1.0)
            audio = (audio * 32767).astype(np.int16)
        else:
            audio = audio.astype(np.int16)
    
    # Create WAV file in memory
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio.tobytes())
    
    return buffer.getvalue()


class CoquiTTSBackend:
    """Coqui TTS backend using TTS library"""
    
    backend_name = "coqui"
    
    def __init__(
        self,
        model_name: str = "tts_models/en/ljspeech/tacotron2-DDC",
        device: str = "auto",
        use_cuda: bool = True,
    ):
        self.model_name = model_name
        self.device = device
        self.use_cuda = use_cuda
        
        self._model = CoquiTTSModel(
            model_name=model_name,
            device=device,
            use_cuda=use_cuda,
        )
    
    async def startup(self) -> None:
        """Load Coqui TTS model"""
        LOGGER.info(f"coqui_backend_startup model={self.model_name}")
        try:
            await self._model.load()
            LOGGER.info("coqui_backend_ready")
        except Exception as exc:
            LOGGER.exception("coqui_backend_startup_failed")
            raise RuntimeError(f"Failed to load Coqui TTS model: {exc}") from exc
    
    async def readiness(self) -> tuple[bool, str]:
        """Check if model is ready"""
        if self._model.is_loaded:
            return True, "coqui_ready"
        return False, "coqui_not_loaded"
    
    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        speaker_embedding: list[float] | None,
        reference_audio: str | None,
        sample_rate: int | None,
    ) -> bytes:
        """Synthesize speech from text"""
        if not self._model.is_loaded:
            raise RuntimeError("Coqui TTS model is not loaded")
        
        try:
            # Synthesize
            audio_array = await self._model.synthesize(
                text=text,
                speaker=voice if voice else None,
                speaker_wav=reference_audio,
            )
            
            # Get sample rate
            output_sample_rate = sample_rate if sample_rate else self._model.sample_rate
            
            # Convert to WAV bytes
            wav_bytes = _numpy_to_wav_bytes(audio_array, output_sample_rate)
            
            return wav_bytes
        except Exception as exc:
            LOGGER.error(f"synthesis_failed: {exc}")
            raise
    
    async def synthesize_batch(
        self,
        *,
        requests: list,
    ) -> list[bytes]:
        """Synthesize multiple texts"""
        if not self._model.is_loaded:
            raise RuntimeError("Coqui TTS model is not loaded")
        
        results = []
        for request in requests:
            try:
                wav_bytes = await self.synthesize(
                    text=request.text,
                    voice=request.voice,
                    speaker_embedding=request.speaker_embedding,
                    reference_audio=request.reference_audio,
                    sample_rate=request.sample_rate,
                )
                results.append(wav_bytes)
            except Exception as exc:
                LOGGER.error(f"batch_synthesis_failed: {exc}")
                # Return silence on error
                silence = np.zeros(16000, dtype=np.int16)
                results.append(_numpy_to_wav_bytes(silence, 16000))
        
        return results
    
    async def close(self) -> None:
        """Unload model"""
        self._model.unload()
