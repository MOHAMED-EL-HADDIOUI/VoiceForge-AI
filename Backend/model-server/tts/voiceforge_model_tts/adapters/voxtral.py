from __future__ import annotations

import base64
import io
import math
import struct
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class VoxtralAdapterError(RuntimeError):
    """Base error for Voxtral adapter failures."""


class VoxtralModelLoadError(VoxtralAdapterError):
    """Raised when an ONNX model is missing or malformed."""


class VoxtralInferenceError(VoxtralAdapterError):
    """Raised when ONNX runtime inference fails."""


@dataclass(frozen=True, slots=True)
class VoxtralAdapterConfig:
    model_path: str
    onnx_file: str
    providers: list[str]
    sample_rate: int
    default_voice: str
    enable_phoneme_conversion: bool
    speaker_embedding_size: int
    max_input_tokens: int


def _generate_tone_wav_bytes(
    *,
    sample_rate: int,
    duration_seconds: float,
    tone_hz: float,
) -> bytes:
    frame_count = max(1, int(sample_rate * duration_seconds))
    amplitude = 0.25
    with io.BytesIO() as raw:
        with wave.open(raw, "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(sample_rate)
            for index in range(frame_count):
                angle = 2.0 * math.pi * tone_hz * (index / sample_rate)
                value = int(max(-1.0, min(1.0, amplitude * math.sin(angle))) * 32767)
                handle.writeframes(struct.pack("<h", value))
        return raw.getvalue()


def _normalize_waveform(waveform: list[float], *, peak: float = 0.98) -> list[float]:
    if not waveform:
        return waveform
    max_abs = max(abs(value) for value in waveform)
    if max_abs <= 1e-12:
        return waveform
    scale = peak / max_abs
    return [max(-1.0, min(1.0, value * scale)) for value in waveform]


def _resample_linear(
    waveform: list[float],
    *,
    source_rate: int,
    target_rate: int,
) -> list[float]:
    if source_rate == target_rate or not waveform:
        return waveform

    ratio = target_rate / source_rate
    target_len = max(1, int(len(waveform) * ratio))
    output = [0.0] * target_len
    for i in range(target_len):
        source_pos = i / ratio
        left = int(source_pos)
        right = min(left + 1, len(waveform) - 1)
        frac = source_pos - left
        output[i] = waveform[left] * (1.0 - frac) + waveform[right] * frac
    return output


def _waveform_to_wav_bytes(waveform: list[float], *, sample_rate: int) -> bytes:
    normalized = _normalize_waveform(waveform)
    if not normalized:
        raise VoxtralInferenceError("empty waveform output")
    with io.BytesIO() as raw:
        with wave.open(raw, "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(sample_rate)
            for value in normalized:
                pcm = int(max(-1.0, min(1.0, value)) * 32767)
                handle.writeframes(struct.pack("<h", pcm))
        return raw.getvalue()


def _simple_text_to_phonemes(text: str) -> str:
    lookup = {
        "a": "AH",
        "e": "EH",
        "i": "IH",
        "o": "OW",
        "u": "UH",
    }
    parts: list[str] = []
    for char in text.lower():
        if char.isalpha():
            parts.append(lookup.get(char, char.upper()))
    return " ".join(parts) or text


def _tokenize_text(text: str, *, max_tokens: int) -> list[int]:
    # Fallback tokenizer: deterministic byte-level mapping for portability.
    tokens = [ord(ch) % 255 for ch in text]
    if not tokens:
        return [0]
    return tokens[:max_tokens]


def _decode_reference_audio(reference_audio_b64: str) -> bytes:
    try:
        return base64.b64decode(reference_audio_b64.encode("utf-8"), validate=True)
    except Exception as exc:
        raise VoxtralAdapterError("reference_audio must be valid base64") from exc


def _derive_speaker_embedding_from_audio(reference_audio: bytes, *, size: int) -> list[float]:
    if not reference_audio:
        raise VoxtralAdapterError("reference_audio is empty")
    # Lightweight embedding approximation from signal statistics.
    values = [byte / 255.0 for byte in reference_audio[: max(16, size * 2)]]
    if not values:
        values = [0.0]
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    std = variance**0.5
    energy = sum(abs(value) for value in values) / len(values)
    seed = [mean, std, energy]
    embedding: list[float] = []
    while len(embedding) < size:
        embedding.extend(seed)
    return embedding[:size]


class VoxtralONNXAdapter:
    def __init__(self, config: VoxtralAdapterConfig) -> None:
        self._config = config
        self._session: Any | None = None
        self._input_names: list[str] = []
        self._output_name: str | None = None

    @property
    def loaded(self) -> bool:
        return self._session is not None

    def _resolve_model_file(self) -> Path:
        configured = self._config.onnx_file.strip()
        if configured:
            candidate = Path(configured)
            if candidate.is_file():
                return candidate
            raise VoxtralModelLoadError(f"Configured onnx_file does not exist: {configured}")

        model_path = Path(self._config.model_path)
        if model_path.is_file() and model_path.suffix.lower() == ".onnx":
            return model_path
        if not model_path.exists():
            raise VoxtralModelLoadError(f"model_path does not exist: {self._config.model_path}")

        matches = sorted(model_path.rglob("*.onnx"))
        if not matches:
            raise VoxtralModelLoadError(f"No .onnx file found under {self._config.model_path}")
        return matches[0]

    def load(self) -> None:
        try:
            import onnxruntime as ort  # type: ignore[import-not-found]
        except Exception as exc:
            raise VoxtralModelLoadError(f"unable to import onnxruntime: {exc}") from exc

        model_file = self._resolve_model_file()
        try:
            self._session = ort.InferenceSession(str(model_file), providers=self._config.providers or None)
        except Exception as exc:
            raise VoxtralModelLoadError(f"failed to create onnxruntime session: {exc}") from exc

        inputs = self._session.get_inputs()
        outputs = self._session.get_outputs()
        if not inputs:
            raise VoxtralModelLoadError("onnx model has no inputs")
        if not outputs:
            raise VoxtralModelLoadError("onnx model has no outputs")
        self._input_names = [str(item.name) for item in inputs]
        self._output_name = str(outputs[0].name)

    def close(self) -> None:
        self._session = None
        self._input_names = []
        self._output_name = None

    def synthesize(
        self,
        *,
        text: str,
        voice: str | None = None,
        speaker_embedding: list[float] | None = None,
        reference_audio: str | None = None,
        output_sample_rate: int | None = None,
    ) -> bytes:
        session = self._session
        if session is None or self._output_name is None:
            raise VoxtralInferenceError("voxtral adapter is not initialized")

        try:
            import numpy as np  # type: ignore[import-not-found]
        except Exception as exc:
            raise VoxtralInferenceError(f"unable to import numpy: {exc}") from exc

        processed_text = text.strip()
        if not processed_text:
            raise VoxtralInferenceError("input text is blank")
        if self._config.enable_phoneme_conversion:
            processed_text = _simple_text_to_phonemes(processed_text)
        tokens = _tokenize_text(processed_text, max_tokens=self._config.max_input_tokens)

        active_voice = (voice or self._config.default_voice).strip() or self._config.default_voice

        if speaker_embedding is None and reference_audio:
            reference_bytes = _decode_reference_audio(reference_audio)
            speaker_embedding = _derive_speaker_embedding_from_audio(
                reference_bytes,
                size=self._config.speaker_embedding_size,
            )
        if speaker_embedding is not None and len(speaker_embedding) < 4:
            raise VoxtralInferenceError("speaker_embedding must contain at least 4 values")

        token_array = np.array([tokens], dtype=np.int64)
        input_payload: dict[str, Any] = {}

        for name in self._input_names:
            normalized_name = name.lower()
            if any(marker in normalized_name for marker in ("input_ids", "token", "text", "ids")):
                input_payload[name] = token_array
                continue
            if any(marker in normalized_name for marker in ("length", "len")):
                input_payload[name] = np.array([[len(tokens)]], dtype=np.int64)
                continue
            if "speaker" in normalized_name or "embedding" in normalized_name:
                if speaker_embedding is None:
                    input_payload[name] = np.zeros(
                        (1, self._config.speaker_embedding_size),
                        dtype=np.float32,
                    )
                else:
                    input_payload[name] = np.array([speaker_embedding], dtype=np.float32)
                continue
            if "voice" in normalized_name:
                input_payload[name] = np.array([[hash(active_voice) % 1024]], dtype=np.int64)
                continue

            # Unknown input: provide safe fallback scalar.
            input_payload[name] = np.array([[0]], dtype=np.int64)

        try:
            outputs = session.run([self._output_name], input_payload)
        except Exception as exc:
            raise VoxtralInferenceError(f"onnx inference failed: {exc}") from exc
        if not outputs:
            raise VoxtralInferenceError("onnx inference returned no outputs")

        waveform = np.asarray(outputs[0]).reshape(-1).astype(np.float32).tolist()
        if not waveform:
            raise VoxtralInferenceError("onnx inference produced empty waveform")

        target_rate = output_sample_rate or self._config.sample_rate
        resampled = _resample_linear(
            waveform,
            source_rate=self._config.sample_rate,
            target_rate=target_rate,
        )
        return _waveform_to_wav_bytes(resampled, sample_rate=target_rate)

    def fallback_tone(self, *, text: str, tone_hz: float) -> bytes:
        duration_seconds = min(4.0, max(0.2, len(text) / 45.0))
        return _generate_tone_wav_bytes(
            sample_rate=self._config.sample_rate,
            duration_seconds=duration_seconds,
            tone_hz=tone_hz,
        )
