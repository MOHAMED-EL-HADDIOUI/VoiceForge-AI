import asyncio
import logging
import math
import struct
from dataclasses import dataclass
from typing import AsyncGenerator

import httpx


@dataclass
class TTSConfig:
    """Runtime configuration for the TTS service."""
    mode: str = "mock"
    api_base_url: str = ""
    api_key: str = ""
    api_timeout_seconds: float = 10.0
    default_sample_rate: int = 44100
    max_text_length: int = 5000


@dataclass
class TTSUsageStats:
    """Tracks usage statistics for monitoring and billing."""
    total_requests: int = 0
    total_characters: int = 0
    total_chunks_generated: int = 0
    total_errors: int = 0
    active_streams: int = 0


class TTSService:
    """
    Text-to-Speech service that generates audio streams.

    Usage::

        tts = TTSService(config=TTSConfig(mode="mock"))
        await tts.connect()

        async for chunk in tts.generate_audio_stream(
            text="Hello world",
            voice_profile_id="vp_abc123",
        ):
            # `chunk` is raw WAV/PCM bytes
            ...

        await tts.close()
    """

    def __init__(self, config: TTSConfig | None = None, mode: str = "mock") -> None:
        self._config = config or TTSConfig(mode=mode)
        self._mode = self._config.mode
        self._logger = logging.getLogger("voiceforge.tts")
        self._stats = TTSUsageStats()
        self._connected = False
        self._client: httpx.AsyncClient | None = None

    # ── public API ──

    @property
    def stats(self) -> TTSUsageStats:
        return self._stats

    @property
    def is_connected(self) -> bool:
        return self._connected

    async def generate_audio_stream(
        self,
        text: str,
        voice_profile_id: str,
        request_id: str | None = None,
    ) -> AsyncGenerator[bytes, None]:
        """
        Generates audio for the given text using the specified voice profile.
        Yields chunks of audio data (WAV bytes with headers).
        """
        if not text.strip():
            return

        # Enforce text length limit
        trimmed_text = text[: self._config.max_text_length]

        self._stats.total_requests += 1
        self._stats.total_characters += len(trimmed_text)
        self._stats.active_streams += 1

        try:
            if self._mode == "mock":
                async for chunk in self._generate_mock_audio(
                    trimmed_text, voice_profile_id, request_id
                ):
                    self._stats.total_chunks_generated += 1
                    yield chunk

            elif self._mode == "api":
                async for chunk in self._generate_api_audio(
                    trimmed_text, voice_profile_id, request_id
                ):
                    self._stats.total_chunks_generated += 1
                    yield chunk

            else:
                self._logger.warning(
                    "Unknown TTS mode '%s', falling back to mock", self._mode
                )
                async for chunk in self._generate_mock_audio(
                    trimmed_text, voice_profile_id, request_id
                ):
                    self._stats.total_chunks_generated += 1
                    yield chunk

        except Exception as exc:
            self._stats.total_errors += 1
            self._logger.error(
                "TTS generation failed: %s (request_id=%s)", exc, request_id
            )
            raise
        finally:
            self._stats.active_streams -= 1

    async def generate_single(
        self,
        text: str,
        voice_profile_id: str,
        request_id: str | None = None,
    ) -> bytes:
        """
        Convenience method: generates the full audio as a single blob.
        """
        chunks: list[bytes] = []
        async for chunk in self.generate_audio_stream(text, voice_profile_id, request_id):
            chunks.append(chunk)
        return b"".join(chunks)

    async def connect(self) -> None:
        """Initialize any external connections (API clients, model loading, etc.)."""
        self._logger.info("TTS service connecting (mode=%s)", self._mode)
        if self._mode == "api" and not self._client:
            self._client = httpx.AsyncClient(
                timeout=self._config.api_timeout_seconds,
                headers={"Authorization": f"Bearer {self._config.api_key}"} if self._config.api_key else {}
            )
        self._connected = True

    async def close(self) -> None:
        """Teardown connections."""
        self._logger.info("TTS service closing")
        if self._client:
            await self._client.aclose()
            self._client = None
        self._connected = False

    # ── mock audio generator ──

    async def _generate_mock_audio(
        self,
        text: str,
        voice_profile_id: str,
        request_id: str | None = None,
    ) -> AsyncGenerator[bytes, None]:
        """Generate a sine-wave tone to verify the audio pipeline."""
        self._logger.info(
            "Generating mock audio for text='%s' voice_profile_id='%s' request_id='%s'",
            text[:50],
            voice_profile_id,
            request_id,
        )

        await asyncio.sleep(0.05)

        sample_rate = self._config.default_sample_rate
        duration = 0.5
        num_samples = int(sample_rate * duration)
        data_size = num_samples * 2

        # Generate different tones per chunk for audible variety
        base_frequencies = [440.0, 523.25, 659.25]  # A4, C5, E5 (A-major chord)

        for chunk_index, freq in enumerate(base_frequencies):
            samples: list[bytes] = []
            for i in range(num_samples):
                t = float(i) / sample_rate
                # Apply an envelope to avoid clicks
                envelope = min(1.0, i / 200) * min(1.0, (num_samples - i) / 200)
                value = int(32767.0 * envelope * math.sin(2.0 * math.pi * freq * t))
                samples.append(struct.pack("<h", value))

            audio_data = b"".join(samples)

            header = (
                b"RIFF"
                + struct.pack("<I", 36 + data_size)
                + b"WAVE"
                + b"fmt "
                + struct.pack("<I", 16)
                + struct.pack("<H", 1)       # PCM
                + struct.pack("<H", 1)       # mono
                + struct.pack("<I", sample_rate)
                + struct.pack("<I", sample_rate * 2)
                + struct.pack("<H", 2)       # block align
                + struct.pack("<H", 16)      # bits per sample
                + b"data"
                + struct.pack("<I", data_size)
            )

            yield header + audio_data
            await asyncio.sleep(0.3)

    # ── external API generator ──

    async def _generate_api_audio(
        self,
        text: str,
        voice_profile_id: str,
        request_id: str | None = None,
    ) -> AsyncGenerator[bytes, None]:
        if not self._client or not self._config.api_base_url:
             self._logger.warning("TTS API integration triggered but not configured (base_url='%s')", self._config.api_base_url)
             async for chunk in self._generate_mock_audio(text, voice_profile_id, request_id):
                 yield chunk
             return

        payload = {
            "text": text,
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75
            },
            "voice_id": voice_profile_id
        }

        try:
            async with self._client.stream(
                "POST", 
                f"{self._config.api_base_url.rstrip('/')}/v1/text-to-speech/{voice_profile_id}/stream",
                json=payload
            ) as response:
                if response.status_code != 200:
                    error_text = await response.aread()
                    self._logger.error("TTS API error status=%s detail=%s", response.status_code, error_text)
                    # Fallback to mock if API fails
                    async for chunk in self._generate_mock_audio(text, voice_profile_id, request_id):
                        yield chunk
                    return

                async for chunk in response.aiter_bytes():
                    if chunk:
                        yield chunk
        except Exception as exc:
            self._logger.error("TTS API streaming failed: %s", exc)
            async for chunk in self._generate_mock_audio(text, voice_profile_id, request_id):
                yield chunk
