from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Protocol

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .adapters.voxtral import VoxtralAdapterConfig, VoxtralONNXAdapter

try:
    from .coqui_backend import CoquiTTSBackend
except ImportError:
    CoquiTTSBackend = None  # type: ignore[assignment,misc]


LOGGER = logging.getLogger("voiceforge.model_server.tts")


def _configure_logging(level: str) -> None:
    resolved_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=resolved_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _log_event(event: str, **fields: object) -> None:
    payload = {"event": event, **fields}
    LOGGER.info(json.dumps(payload, default=str, ensure_ascii=True))


class TTSSettings(BaseSettings):
    service_name: str = "voiceforge-model-tts"
    log_level: str = "INFO"
    backend: str = "onnxruntime"
    enable_mock_fallback: bool = True
    model_id: str = "voxtral-mini-realtime"
    model_path: str = "D:/Files/Voxtral-mini-realtime"
    onnx_file: str = ""
    sample_rate: int = Field(default=24000, ge=8000, le=48000)
    default_voice: str = "alloy"
    max_input_chars: int = Field(default=2000, ge=32, le=10000)
    providers: str = "CUDAExecutionProvider,CPUExecutionProvider"
    fallback_tone_hz: float = Field(default=220.0, ge=80.0, le=1000.0)
    enable_phoneme_conversion: bool = False
    speaker_embedding_size: int = Field(default=256, ge=8, le=4096)
    max_input_tokens: int = Field(default=512, ge=16, le=8192)
    batch_enabled: bool = True
    batch_window_ms: int = Field(default=50, ge=1, le=1000)
    batch_max_size: int = Field(default=8, ge=1, le=128)
    batch_dynamic_enabled: bool = True
    batch_gpu_target_utilization: float = Field(default=0.9, ge=0.1, le=1.0)
    batch_gpu_index: int = Field(default=0, ge=0, le=16)

    model_config = SettingsConfigDict(
        env_prefix="VOICEFORGE_MODEL_TTS_",
        extra="ignore",
        protected_namespaces=(),
    )


class SpeechRequest(BaseModel):
    model: str | None = None
    input: str = Field(min_length=1)
    voice: str | None = None
    format: str = "wav"
    sample_rate: int | None = Field(default=None, ge=8000, le=48000)
    speaker_embedding: list[float] | None = None
    reference_audio: str | None = None


@dataclass(slots=True)
class BatchSynthesisRequest:
    text: str
    voice: str
    speaker_embedding: list[float] | None
    reference_audio: str | None
    sample_rate: int | None


class ServiceMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._requests_total = 0
        self._errors_total = 0
        self._latency_seconds_sum = 0.0
        self._latency_seconds_count = 0

    def observe(self, *, success: bool, latency_seconds: float) -> None:
        with self._lock:
            self._requests_total += 1
            if not success:
                self._errors_total += 1
            self._latency_seconds_sum += max(0.0, latency_seconds)
            self._latency_seconds_count += 1

    def render_prometheus(self) -> str:
        with self._lock:
            requests_total = self._requests_total
            errors_total = self._errors_total
            latency_sum = self._latency_seconds_sum
            latency_count = self._latency_seconds_count

        lines = [
            "# HELP voiceforge_tts_requests_total Total speech synthesis requests.",
            "# TYPE voiceforge_tts_requests_total counter",
            f"voiceforge_tts_requests_total {requests_total}",
            "# HELP voiceforge_tts_errors_total Total failed speech synthesis requests.",
            "# TYPE voiceforge_tts_errors_total counter",
            f"voiceforge_tts_errors_total {errors_total}",
            "# HELP voiceforge_tts_latency_seconds_sum Sum of synthesis latency.",
            "# TYPE voiceforge_tts_latency_seconds_sum counter",
            f"voiceforge_tts_latency_seconds_sum {latency_sum:.9f}",
            "# HELP voiceforge_tts_latency_seconds_count Synthesis latency observations.",
            "# TYPE voiceforge_tts_latency_seconds_count counter",
            f"voiceforge_tts_latency_seconds_count {latency_count}",
        ]
        return "\n".join(lines) + "\n"


class TTSBackend(Protocol):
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
        requests: list[BatchSynthesisRequest],
    ) -> list[bytes]:
        ...

    async def close(self) -> None:
        ...


class MockTTSBackend:
    backend_name = "mock"

    def __init__(
        self,
        *,
        settings: TTSSettings,
        reason: str | None = None,
    ) -> None:
        self._settings = settings
        self._reason = reason
        self._adapter = VoxtralONNXAdapter(
            VoxtralAdapterConfig(
                model_path=settings.model_path,
                onnx_file=settings.onnx_file,
                providers=[],
                sample_rate=settings.sample_rate,
                default_voice=settings.default_voice,
                enable_phoneme_conversion=settings.enable_phoneme_conversion,
                speaker_embedding_size=settings.speaker_embedding_size,
                max_input_tokens=settings.max_input_tokens,
            )
        )

    async def startup(self) -> None:
        return None

    async def readiness(self) -> tuple[bool, str]:
        status = "mock"
        if self._reason:
            status = f"mock_fallback:{self._reason}"
        return True, status

    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        speaker_embedding: list[float] | None,
        reference_audio: str | None,
        sample_rate: int | None,
    ) -> bytes:
        del voice
        del speaker_embedding
        del reference_audio
        del sample_rate
        return self._adapter.fallback_tone(text=text, tone_hz=self._settings.fallback_tone_hz)

    async def synthesize_batch(
        self,
        *,
        requests: list[BatchSynthesisRequest],
    ) -> list[bytes]:
        return [
            await self.synthesize(
                text=request.text,
                voice=request.voice,
                speaker_embedding=request.speaker_embedding,
                reference_audio=request.reference_audio,
                sample_rate=request.sample_rate,
            )
            for request in requests
        ]

    async def close(self) -> None:
        return None


class ONNXTTSBackend:
    backend_name = "onnxruntime"

    def __init__(self, settings: TTSSettings) -> None:
        self._settings = settings
        providers = [
            item.strip()
            for item in settings.providers.split(",")
            if item.strip()
        ]
        self._adapter = VoxtralONNXAdapter(
            VoxtralAdapterConfig(
                model_path=settings.model_path,
                onnx_file=settings.onnx_file,
                providers=providers,
                sample_rate=settings.sample_rate,
                default_voice=settings.default_voice,
                enable_phoneme_conversion=settings.enable_phoneme_conversion,
                speaker_embedding_size=settings.speaker_embedding_size,
                max_input_tokens=settings.max_input_tokens,
            )
        )

    async def startup(self) -> None:
        await asyncio.to_thread(self._adapter.load)

    async def readiness(self) -> tuple[bool, str]:
        return (True, "onnxruntime_ready") if self._adapter.loaded else (False, "onnxruntime_not_loaded")

    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        speaker_embedding: list[float] | None,
        reference_audio: str | None,
        sample_rate: int | None,
    ) -> bytes:
        return await asyncio.to_thread(
            self._adapter.synthesize,
            text=text,
            voice=voice,
            speaker_embedding=speaker_embedding,
            reference_audio=reference_audio,
            output_sample_rate=sample_rate,
        )

    async def synthesize_batch(
        self,
        *,
        requests: list[BatchSynthesisRequest],
    ) -> list[bytes]:
        if not requests:
            return []
        return await asyncio.to_thread(self._synthesize_batch_sync, requests)

    def _synthesize_batch_sync(self, requests: list[BatchSynthesisRequest]) -> list[bytes]:
        return [
            self._adapter.synthesize(
                text=request.text,
                voice=request.voice,
                speaker_embedding=request.speaker_embedding,
                reference_audio=request.reference_audio,
                output_sample_rate=request.sample_rate,
            )
            for request in requests
        ]

    async def close(self) -> None:
        await asyncio.to_thread(self._adapter.close)


class BatchSizeController:
    def __init__(
        self,
        *,
        max_size: int,
        dynamic_enabled: bool,
        target_utilization: float,
        gpu_index: int,
    ) -> None:
        self._max_size = max(1, max_size)
        self._dynamic_enabled = dynamic_enabled
        self._target_utilization = max(0.1, min(target_utilization, 1.0))
        self._gpu_index = max(0, gpu_index)
        self._last_limit = self._max_size

    @property
    def last_limit(self) -> int:
        return self._last_limit

    def current_limit(self) -> int:
        if not self._dynamic_enabled:
            self._last_limit = self._max_size
            return self._max_size

        utilization = self._read_gpu_memory_utilization()
        if utilization is None or utilization <= self._target_utilization:
            self._last_limit = self._max_size
            return self._max_size

        over_target = min(1.0, utilization - self._target_utilization)
        reduction_factor = max(0.25, 1.0 - over_target * 2.0)
        adjusted = max(1, int(round(self._max_size * reduction_factor)))
        self._last_limit = adjusted
        return adjusted

    def _read_gpu_memory_utilization(self) -> float | None:
        try:
            import pynvml  # type: ignore[import-not-found]

            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(self._gpu_index)
            info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            if info.total <= 0:
                return None
            return float(info.used) / float(info.total)
        except Exception:
            return None
        finally:
            try:
                import pynvml  # type: ignore[import-not-found]

                pynvml.nvmlShutdown()
            except Exception:
                pass


@dataclass(slots=True)
class _QueuedSynthesis:
    payload: BatchSynthesisRequest
    future: asyncio.Future[bytes]


class BatchingTTSBackend:
    backend_name = "batched"

    def __init__(
        self,
        *,
        backend: TTSBackend,
        batch_window_ms: int,
        batch_max_size: int,
        dynamic_enabled: bool,
        gpu_target_utilization: float,
        gpu_index: int,
    ) -> None:
        self._backend = backend
        self._batch_window_seconds = max(0.001, batch_window_ms / 1000)
        self._queue: asyncio.Queue[_QueuedSynthesis | None] = asyncio.Queue()
        self._worker: asyncio.Task[None] | None = None
        self._closed = False
        self._size_controller = BatchSizeController(
            max_size=batch_max_size,
            dynamic_enabled=dynamic_enabled,
            target_utilization=gpu_target_utilization,
            gpu_index=gpu_index,
        )

        self._metrics_lock = Lock()
        self._requests_total = 0
        self._batches_total = 0
        self._batch_size_sum = 0
        self._batch_size_max = 0
        self._batch_processing_seconds_sum = 0.0
        self._batch_processing_seconds_count = 0

    async def startup(self) -> None:
        if self._worker is None:
            self._worker = asyncio.create_task(self._worker_loop(), name="voiceforge-tts-batcher")

    async def readiness(self) -> tuple[bool, str]:
        ready, status = await self._backend.readiness()
        if not ready:
            return False, status
        return True, f"batching_ready:{status}"

    async def synthesize(
        self,
        *,
        text: str,
        voice: str,
        speaker_embedding: list[float] | None,
        reference_audio: str | None,
        sample_rate: int | None,
    ) -> bytes:
        if self._closed:
            raise RuntimeError("batching backend is closed")
        loop = asyncio.get_running_loop()
        future: asyncio.Future[bytes] = loop.create_future()
        await self._queue.put(
            _QueuedSynthesis(
                payload=BatchSynthesisRequest(
                    text=text,
                    voice=voice,
                    speaker_embedding=speaker_embedding,
                    reference_audio=reference_audio,
                    sample_rate=sample_rate,
                ),
                future=future,
            )
        )
        return await future

    async def synthesize_batch(
        self,
        *,
        requests: list[BatchSynthesisRequest],
    ) -> list[bytes]:
        return await self._backend.synthesize_batch(requests=requests)

    async def close(self) -> None:
        self._closed = True
        if self._worker is not None:
            await self._queue.put(None)
            await self._worker
            self._worker = None
        await self._backend.close()

    async def _worker_loop(self) -> None:
        while True:
            first = await self._queue.get()
            if first is None:
                return

            batch = [first]
            dynamic_limit = self._size_controller.current_limit()
            deadline = time.perf_counter() + self._batch_window_seconds
            shutdown = False
            while len(batch) < dynamic_limit:
                remaining = deadline - time.perf_counter()
                if remaining <= 0:
                    break
                try:
                    candidate = await asyncio.wait_for(self._queue.get(), timeout=remaining)
                except TimeoutError:
                    break
                if candidate is None:
                    shutdown = True
                    break
                batch.append(candidate)

            started = time.perf_counter()
            payloads = [item.payload for item in batch]
            try:
                results = await self._backend.synthesize_batch(requests=payloads)
                if len(results) != len(batch):
                    raise RuntimeError("mismatched batch synthesis result size")
                for queued, audio_bytes in zip(batch, results, strict=True):
                    if not queued.future.done():
                        queued.future.set_result(audio_bytes)
            except Exception as exc:
                for queued in batch:
                    if not queued.future.done():
                        queued.future.set_exception(exc)
            finally:
                elapsed = time.perf_counter() - started
                with self._metrics_lock:
                    batch_size = len(batch)
                    self._requests_total += batch_size
                    self._batches_total += 1
                    self._batch_size_sum += batch_size
                    self._batch_size_max = max(self._batch_size_max, batch_size)
                    self._batch_processing_seconds_sum += max(0.0, elapsed)
                    self._batch_processing_seconds_count += 1
            if shutdown:
                return

    def render_prometheus(self, *, metric_prefix: str) -> str:
        with self._metrics_lock:
            requests_total = self._requests_total
            batches_total = self._batches_total
            batch_size_sum = self._batch_size_sum
            batch_size_max = self._batch_size_max
            processing_sum = self._batch_processing_seconds_sum
            processing_count = self._batch_processing_seconds_count
            dynamic_limit = self._size_controller.last_limit

        lines = [
            f"# HELP {metric_prefix}_batch_requests_total Total requests handled by batcher.",
            f"# TYPE {metric_prefix}_batch_requests_total counter",
            f"{metric_prefix}_batch_requests_total {requests_total}",
            f"# HELP {metric_prefix}_batch_groups_total Total micro-batches processed.",
            f"# TYPE {metric_prefix}_batch_groups_total counter",
            f"{metric_prefix}_batch_groups_total {batches_total}",
            f"# HELP {metric_prefix}_batch_size_sum Sum of processed batch sizes.",
            f"# TYPE {metric_prefix}_batch_size_sum counter",
            f"{metric_prefix}_batch_size_sum {batch_size_sum}",
            f"# HELP {metric_prefix}_batch_size_max Largest observed batch size.",
            f"# TYPE {metric_prefix}_batch_size_max gauge",
            f"{metric_prefix}_batch_size_max {batch_size_max}",
            f"# HELP {metric_prefix}_batch_processing_seconds_sum Sum of batched processing latency.",
            f"# TYPE {metric_prefix}_batch_processing_seconds_sum counter",
            f"{metric_prefix}_batch_processing_seconds_sum {processing_sum:.9f}",
            f"# HELP {metric_prefix}_batch_processing_seconds_count Batched processing observations.",
            f"# TYPE {metric_prefix}_batch_processing_seconds_count counter",
            f"{metric_prefix}_batch_processing_seconds_count {processing_count}",
            f"# HELP {metric_prefix}_batch_dynamic_limit Current dynamic batch limit.",
            f"# TYPE {metric_prefix}_batch_dynamic_limit gauge",
            f"{metric_prefix}_batch_dynamic_limit {dynamic_limit}",
        ]
        return "\n".join(lines) + "\n"


@dataclass(slots=True)
class AppState:
    settings: TTSSettings
    metrics: ServiceMetrics
    backend: TTSBackend | None = None
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))


async def _build_backend(settings: TTSSettings) -> TTSBackend:
    backend_name = settings.backend.strip().lower()
    if backend_name == "mock":
        backend: TTSBackend = MockTTSBackend(settings=settings)
        await backend.startup()
        if settings.batch_enabled:
            batched_backend = BatchingTTSBackend(
                backend=backend,
                batch_window_ms=settings.batch_window_ms,
                batch_max_size=settings.batch_max_size,
                dynamic_enabled=settings.batch_dynamic_enabled,
                gpu_target_utilization=settings.batch_gpu_target_utilization,
                gpu_index=settings.batch_gpu_index,
            )
            await batched_backend.startup()
            return batched_backend
        return backend

    if backend_name == "coqui":
        if CoquiTTSBackend is None:
            _log_event(
                "tts_backend_fallback",
                requested_backend="coqui",
                reason="TTS library not installed",
            )
            if not settings.enable_mock_fallback:
                raise RuntimeError("TTS library is not installed")
            mock_backend: TTSBackend = MockTTSBackend(settings=settings, reason="TTS library not installed")
            await mock_backend.startup()
            if settings.batch_enabled:
                batched_backend = BatchingTTSBackend(
                    backend=mock_backend,
                    batch_window_ms=settings.batch_window_ms,
                    batch_max_size=settings.batch_max_size,
                    dynamic_enabled=settings.batch_dynamic_enabled,
                    gpu_target_utilization=settings.batch_gpu_target_utilization,
                    gpu_index=settings.batch_gpu_index,
                )
                await batched_backend.startup()
                return batched_backend
            return mock_backend
        
        backend = CoquiTTSBackend(
            model_name=settings.model_id,
            device=settings.backend if settings.backend != "coqui" else "auto",
            use_cuda=True,
        )
        try:
            await backend.startup()
            if settings.batch_enabled:
                batched_backend = BatchingTTSBackend(
                    backend=backend,
                    batch_window_ms=settings.batch_window_ms,
                    batch_max_size=settings.batch_max_size,
                    dynamic_enabled=settings.batch_dynamic_enabled,
                    gpu_target_utilization=settings.batch_gpu_target_utilization,
                    gpu_index=settings.batch_gpu_index,
                )
                await batched_backend.startup()
                return batched_backend
            return backend
        except Exception as exc:
            if not settings.enable_mock_fallback:
                raise
            _log_event(
                "tts_backend_fallback",
                requested_backend="coqui",
                reason=str(exc),
            )
            mock_backend = MockTTSBackend(settings=settings, reason=str(exc))
            await mock_backend.startup()
            if settings.batch_enabled:
                batched_backend = BatchingTTSBackend(
                    backend=mock_backend,
                    batch_window_ms=settings.batch_window_ms,
                    batch_max_size=settings.batch_max_size,
                    dynamic_enabled=settings.batch_dynamic_enabled,
                    gpu_target_utilization=settings.batch_gpu_target_utilization,
                    gpu_index=settings.batch_gpu_index,
                )
                await batched_backend.startup()
                return batched_backend
            return mock_backend

    if backend_name == "onnxruntime":
        backend = ONNXTTSBackend(settings)
        try:
            await backend.startup()
            if settings.batch_enabled:
                batched_backend = BatchingTTSBackend(
                    backend=backend,
                    batch_window_ms=settings.batch_window_ms,
                    batch_max_size=settings.batch_max_size,
                    dynamic_enabled=settings.batch_dynamic_enabled,
                    gpu_target_utilization=settings.batch_gpu_target_utilization,
                    gpu_index=settings.batch_gpu_index,
                )
                await batched_backend.startup()
                return batched_backend
            return backend
        except Exception as exc:
            if not settings.enable_mock_fallback:
                raise
            _log_event(
                "tts_backend_fallback",
                requested_backend="onnxruntime",
                reason=str(exc),
            )
            mock_backend = MockTTSBackend(settings=settings, reason=str(exc))
            await mock_backend.startup()
            if settings.batch_enabled:
                batched_backend = BatchingTTSBackend(
                    backend=mock_backend,
                    batch_window_ms=settings.batch_window_ms,
                    batch_max_size=settings.batch_max_size,
                    dynamic_enabled=settings.batch_dynamic_enabled,
                    gpu_target_utilization=settings.batch_gpu_target_utilization,
                    gpu_index=settings.batch_gpu_index,
                )
                await batched_backend.startup()
                return batched_backend
            return mock_backend

    raise ValueError(f"Unsupported backend '{settings.backend}'")


def create_app(settings: TTSSettings | None = None) -> FastAPI:
    resolved_settings = settings or TTSSettings()
    _configure_logging(resolved_settings.log_level)

    state = AppState(
        settings=resolved_settings,
        metrics=ServiceMetrics(),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state.backend = await _build_backend(state.settings)
        _log_event(
            "tts_service_started",
            service=state.settings.service_name,
            backend=state.backend.backend_name if state.backend else "unknown",
            model_id=state.settings.model_id,
            model_path=state.settings.model_path,
        )
        try:
            yield
        finally:
            if state.backend is not None:
                await state.backend.close()
            _log_event("tts_service_stopped", service=state.settings.service_name)

    app = FastAPI(
        title="VoiceForge Model TTS",
        version="0.2.0",
        description="Voxtral ONNX Runtime OpenAI-compatible speech service",
        lifespan=lifespan,
    )
    app.state.container = state

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready(request: Request) -> dict[str, object]:
        container: AppState = request.app.state.container
        backend = container.backend
        if backend is None:
            return {
                "status": "degraded",
                "backend": "initializing",
                "model_id": container.settings.model_id,
            }
        ready, backend_state = await backend.readiness()
        return {
            "status": "ready" if ready else "degraded",
            "backend": backend_state,
            "model_id": container.settings.model_id,
            "model_path": container.settings.model_path,
        }

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics(request: Request) -> str:
        container: AppState = request.app.state.container
        backend = container.backend
        backend_metrics = ""
        if isinstance(backend, BatchingTTSBackend):
            backend_metrics = backend.render_prometheus(metric_prefix="voiceforge_tts")
        return container.metrics.render_prometheus() + backend_metrics

    @app.get("/v1/models")
    async def list_models(request: Request) -> dict[str, object]:
        container: AppState = request.app.state.container
        return {
            "object": "list",
            "data": [
                {
                    "id": container.settings.model_id,
                    "object": "model",
                    "owned_by": "voiceforge",
                }
            ],
        }

    @app.post("/v1/audio/speech")
    async def synthesize(payload: SpeechRequest, request: Request) -> Response:
        container: AppState = request.app.state.container
        backend = container.backend
        if backend is None:
            raise HTTPException(status_code=503, detail="Backend is not ready")

        requested_model = (payload.model or container.settings.model_id).strip()
        if requested_model != container.settings.model_id:
            raise HTTPException(
                status_code=404,
                detail=f"Model '{requested_model}' is not served by this service",
            )

        output_format = payload.format.strip().lower()
        if output_format != "wav":
            raise HTTPException(status_code=400, detail="Only wav format is currently supported")

        text = payload.input.strip()
        if not text:
            raise HTTPException(status_code=422, detail="input must not be blank")
        if len(text) > container.settings.max_input_chars:
            raise HTTPException(status_code=422, detail="input is too long")

        voice = (payload.voice or container.settings.default_voice).strip()
        started = time.perf_counter()
        try:
            audio_bytes = await backend.synthesize(
                text=text,
                voice=voice,
                speaker_embedding=payload.speaker_embedding,
                reference_audio=payload.reference_audio,
                sample_rate=payload.sample_rate,
            )
            container.metrics.observe(success=True, latency_seconds=time.perf_counter() - started)
        except Exception as exc:
            container.metrics.observe(success=False, latency_seconds=time.perf_counter() - started)
            _log_event(
                "tts_request_failed",
                backend=backend.backend_name,
                error=str(exc),
            )
            raise HTTPException(status_code=502, detail="TTS inference failed") from exc

        return Response(content=audio_bytes, media_type="audio/wav")

    return app


app = create_app()
