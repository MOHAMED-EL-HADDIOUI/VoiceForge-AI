from __future__ import annotations

import asyncio
import logging
import os
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock
from typing import Any, AsyncIterator


LOGGER = logging.getLogger("voiceforge.model_server.llm.personaplex")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    return normalized in {"1", "true", "yes", "on"}


def _safe_int(value: Any, fallback: int) -> int:
    try:
        return int(value)
    except Exception:
        return fallback


def _safe_float(value: Any, fallback: float) -> float:
    try:
        return float(value)
    except Exception:
        return fallback


def _extract_message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    parts.append(text.strip())
            elif isinstance(item, str) and item.strip():
                parts.append(item.strip())
        return "\n".join(parts)
    return str(content or "")


def _build_prompt(messages: list[dict[str, Any]]) -> str:
    rows: list[str] = []
    for entry in messages:
        role = str(entry.get("role", "user")).strip().lower() or "user"
        text = _extract_message_text(entry.get("content")).strip()
        rows.append(f"{role}: {text}")
    rows.append("assistant:")
    return "\n".join(rows)


def _now_utc() -> datetime:
    return datetime.now(UTC)


def _estimate_tokens(text: str) -> int:
    cleaned = text.strip()
    if not cleaned:
        return 0
    return max(1, len(cleaned.split()))


def _is_oom_error(exc: BaseException) -> bool:
    message = str(exc).lower()
    return "out of memory" in message or "cuda oom" in message or "torch.cuda.outofmemoryerror" in message


class PersonaPlexAdapterError(RuntimeError):
    pass


class PersonaPlexInvalidRequestError(PersonaPlexAdapterError):
    pass


class PersonaPlexModelUnavailableError(PersonaPlexAdapterError):
    pass


class PersonaPlexTimeoutError(PersonaPlexAdapterError):
    pass


@dataclass(slots=True)
class PersonaPlexStreamChunk:
    token_text: str
    index: int
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str | None = None
    is_final: bool = False


@dataclass(slots=True)
class PersonaPlexGenerationResult:
    request_id: str
    text: str
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str
    queue_time_seconds: float
    generation_time_seconds: float
    total_time_seconds: float


class PersonaPlexAdapter:
    """vLLM AsyncLLMEngine adapter for local PersonaPlex-7B inference."""

    def __init__(
        self,
        *,
        model_id: str = "personaplex-7b-v1",
        model_path: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self.model_id = model_id
        self.model_path = model_path or os.getenv("PERSONAPLEX_MODEL_PATH", "models/personaplex-7b-v1")
        self.timeout_seconds = timeout_seconds or _safe_float(os.getenv("PERSONAPLEX_TIMEOUT_SECONDS"), 60.0)

        self._engine: Any | None = None
        self._sampling_params_cls: Any | None = None
        self._startup_error: str | None = None
        self._started_at = _now_utc()
        self._last_success_at: datetime | None = None

        self._metrics_lock = Lock()
        self._total_requests = 0
        self._total_tokens_generated = 0
        self._total_generation_seconds = 0.0
        self._current_batch_size = 0
        self._last_gpu_memory_used_bytes = 0

    async def startup(self) -> None:
        LOGGER.info("personaplex_startup_begin model_path=%s model_id=%s", self.model_path, self.model_id)
        try:
            await asyncio.to_thread(self._startup_sync)
            self._startup_error = None
            LOGGER.info("personaplex_startup_ready model_path=%s model_id=%s", self.model_path, self.model_id)
        except Exception as exc:
            self._startup_error = str(exc)
            LOGGER.exception("personaplex_startup_failed model_path=%s", self.model_path)
            raise PersonaPlexModelUnavailableError(f"Failed to initialize PersonaPlex model: {exc}") from exc

    def _startup_sync(self) -> None:
        try:
            from vllm import AsyncEngineArgs, AsyncLLMEngine, SamplingParams  # type: ignore[import-not-found]
        except Exception as exc:  # pragma: no cover - depends on runtime
            raise RuntimeError(f"unable to import vllm: {exc}") from exc

        quantization_raw = os.getenv("PERSONAPLEX_QUANTIZATION")
        quantization = quantization_raw.strip() if isinstance(quantization_raw, str) and quantization_raw.strip() else None

        tensor_parallel_size = _safe_int(os.getenv("PERSONAPLEX_TENSOR_PARALLEL"), 1)
        gpu_memory_utilization = _safe_float(os.getenv("PERSONAPLEX_GPU_MEMORY_UTIL"), 0.90)
        max_model_len = _safe_int(os.getenv("PERSONAPLEX_MAX_CONTEXT"), 16384)

        engine_args = AsyncEngineArgs(
            model=self.model_path,
            tensor_parallel_size=max(1, tensor_parallel_size),
            gpu_memory_utilization=max(0.1, min(gpu_memory_utilization, 1.0)),
            max_model_len=max(1024, max_model_len),
            dtype=os.getenv("PERSONAPLEX_DTYPE", "auto"),
            trust_remote_code=_env_bool("PERSONAPLEX_TRUST_REMOTE_CODE", True),
            quantization=quantization,
            enforce_eager=False,
            disable_log_stats=False,
        )

        self._sampling_params_cls = SamplingParams
        self._engine = AsyncLLMEngine.from_engine_args(engine_args)

    async def close(self) -> None:
        engine = self._engine
        self._engine = None
        self._sampling_params_cls = None
        if engine is None:
            return
        try:
            shutdown = getattr(engine, "shutdown", None)
            if callable(shutdown):
                maybe_result = shutdown()
                if asyncio.iscoroutine(maybe_result):
                    await maybe_result
        except Exception:
            LOGGER.warning("personaplex_shutdown_warning", exc_info=True)

    async def cancel(self, request_id: str) -> None:
        if not request_id.strip() or self._engine is None:
            return
        abort_fn = getattr(self._engine, "abort", None)
        if not callable(abort_fn):
            return
        try:
            maybe_result = abort_fn(request_id)
            if asyncio.iscoroutine(maybe_result):
                await maybe_result
        except Exception:
            LOGGER.debug("personaplex_cancel_failed request_id=%s", request_id, exc_info=True)

    def is_ready(self) -> bool:
        return self._engine is not None and self._sampling_params_cls is not None and not self._startup_error

    def queue_depth(self) -> int:
        if self._engine is None:
            return 0
        getter = getattr(self._engine, "get_num_unfinished_requests", None)
        if not callable(getter):
            return 0
        try:
            return int(getter())
        except Exception:
            return 0

    async def generate(
        self,
        *,
        messages: list[dict[str, Any]],
        request_id: str | None = None,
        temperature: float = 0.2,
        top_p: float = 0.95,
        top_k: int = -1,
        max_tokens: int = 512,
        presence_penalty: float = 0.0,
        frequency_penalty: float = 0.0,
        stop: list[str] | str | None = None,
        priority: int = 0,
        timeout_seconds: float | None = None,
    ) -> PersonaPlexGenerationResult:
        normalized_request_id = request_id.strip() if isinstance(request_id, str) and request_id.strip() else str(uuid.uuid4())
        started = time.perf_counter()

        last_chunk: PersonaPlexStreamChunk | None = None
        text_parts: list[str] = []
        async for chunk in self.stream_generate(
            messages=messages,
            request_id=normalized_request_id,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_tokens=max_tokens,
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            stop=stop,
            priority=priority,
            timeout_seconds=timeout_seconds,
        ):
            last_chunk = chunk
            if chunk.token_text:
                text_parts.append(chunk.token_text)

        if last_chunk is None:
            raise PersonaPlexAdapterError("generation produced no output")

        total_time = time.perf_counter() - started
        queue_time = max(0.0, total_time - last_chunk.completion_tokens / max(1, self._average_tokens_per_second_raw()))
        generation_time = max(0.0, total_time - queue_time)

        return PersonaPlexGenerationResult(
            request_id=normalized_request_id,
            text="".join(text_parts).strip(),
            prompt_tokens=last_chunk.prompt_tokens,
            completion_tokens=last_chunk.completion_tokens,
            finish_reason=last_chunk.finish_reason or "stop",
            queue_time_seconds=queue_time,
            generation_time_seconds=generation_time,
            total_time_seconds=total_time,
        )

    async def stream_generate(
        self,
        *,
        messages: list[dict[str, Any]],
        request_id: str | None = None,
        temperature: float = 0.2,
        top_p: float = 0.95,
        top_k: int = -1,
        max_tokens: int = 512,
        presence_penalty: float = 0.0,
        frequency_penalty: float = 0.0,
        stop: list[str] | str | None = None,
        priority: int = 0,
        timeout_seconds: float | None = None,
    ) -> AsyncIterator[PersonaPlexStreamChunk]:
        if not self.is_ready():
            raise PersonaPlexModelUnavailableError(self._startup_error or "model is not ready")

        normalized_request_id = request_id.strip() if isinstance(request_id, str) and request_id.strip() else str(uuid.uuid4())
        timeout = timeout_seconds or self.timeout_seconds

        LOGGER.info("personaplex_request_received request_id=%s queue_depth=%s", normalized_request_id, self.queue_depth())
        request_started = time.perf_counter()

        try:
            sampling_params = self._build_sampling_params(
                temperature=temperature,
                top_p=top_p,
                top_k=top_k,
                max_tokens=max_tokens,
                presence_penalty=presence_penalty,
                frequency_penalty=frequency_penalty,
                stop=stop,
            )
        except Exception as exc:
            raise PersonaPlexInvalidRequestError(f"Invalid sampling parameters: {exc}") from exc

        prompt = _build_prompt(messages)
        prompt_tokens_guess = _estimate_tokens(prompt)

        iterator = self._build_iterator(
            prompt=prompt,
            sampling_params=sampling_params,
            request_id=normalized_request_id,
            priority=priority,
        )

        first_token_at: float | None = None
        previous_text = ""
        completion_tokens = 0
        final_finish_reason: str | None = None
        emitted_index = 0

        try:
            while True:
                try:
                    output = await asyncio.wait_for(iterator.__anext__(), timeout=timeout)
                except StopAsyncIteration:
                    break

                if first_token_at is None:
                    first_token_at = time.perf_counter()

                output_text, output_token_count, finish_reason, finished = self._parse_output(output)
                completion_tokens = max(completion_tokens, output_token_count)
                final_finish_reason = finish_reason or final_finish_reason

                delta = self._diff_text(previous_text, output_text)
                previous_text = output_text

                if delta:
                    emitted_index += 1
                    yield PersonaPlexStreamChunk(
                        token_text=delta,
                        index=emitted_index,
                        prompt_tokens=prompt_tokens_guess,
                        completion_tokens=completion_tokens,
                        finish_reason=None,
                        is_final=False,
                    )

                if finished:
                    break

            generation_finished = time.perf_counter()
            queue_time = 0.0
            generation_time = generation_finished - request_started
            if first_token_at is not None:
                queue_time = max(0.0, first_token_at - request_started)
                generation_time = max(0.0, generation_finished - first_token_at)

            if completion_tokens <= 0:
                completion_tokens = _estimate_tokens(previous_text)

            self._observe_success(
                completion_tokens=completion_tokens,
                generation_seconds=generation_time,
            )
            self._update_gpu_memory_metric()

            LOGGER.info(
                "personaplex_request_completed request_id=%s queue_time=%.4f generation_time=%.4f total_time=%.4f completion_tokens=%s tps=%.2f",
                normalized_request_id,
                queue_time,
                generation_time,
                generation_finished - request_started,
                completion_tokens,
                completion_tokens / max(0.001, generation_time),
            )

            emitted_index += 1
            yield PersonaPlexStreamChunk(
                token_text="",
                index=emitted_index,
                prompt_tokens=prompt_tokens_guess,
                completion_tokens=completion_tokens,
                finish_reason=final_finish_reason or "stop",
                is_final=True,
            )
        except asyncio.TimeoutError as exc:
            await self.cancel(normalized_request_id)
            raise PersonaPlexTimeoutError(f"generation timed out after {timeout:.1f}s") from exc
        except asyncio.CancelledError:
            await self.cancel(normalized_request_id)
            raise
        except Exception as exc:
            await self.cancel(normalized_request_id)
            if _is_oom_error(exc):
                raise PersonaPlexModelUnavailableError(
                    "GPU out of memory while generating response. Reduce max tokens or enable quantization."
                ) from exc
            if isinstance(exc, ValueError):
                raise PersonaPlexInvalidRequestError(str(exc)) from exc
            if isinstance(exc, RuntimeError):
                raise PersonaPlexModelUnavailableError(str(exc)) from exc
            raise PersonaPlexAdapterError(str(exc)) from exc

    def _build_sampling_params(
        self,
        *,
        temperature: float,
        top_p: float,
        top_k: int,
        max_tokens: int,
        presence_penalty: float,
        frequency_penalty: float,
        stop: list[str] | str | None,
    ) -> Any:
        sampling_params_cls = self._sampling_params_cls
        if sampling_params_cls is None:
            raise PersonaPlexModelUnavailableError("sampling params class is unavailable")

        stop_sequences: list[str] | None = None
        if isinstance(stop, str) and stop.strip():
            stop_sequences = [stop.strip()]
        elif isinstance(stop, list):
            stop_sequences = [str(item).strip() for item in stop if str(item).strip()]
            if not stop_sequences:
                stop_sequences = None

        return sampling_params_cls(
            temperature=max(0.0, min(2.0, temperature)),
            top_p=max(0.0, min(1.0, top_p)),
            top_k=top_k,
            max_tokens=max(1, max_tokens),
            presence_penalty=presence_penalty,
            frequency_penalty=frequency_penalty,
            stop=stop_sequences,
        )

    def _build_iterator(self, *, prompt: str, sampling_params: Any, request_id: str, priority: int) -> Any:
        engine = self._engine
        if engine is None:
            raise PersonaPlexModelUnavailableError("engine is not initialized")

        try:
            return engine.generate(prompt, sampling_params, request_id=request_id, priority=priority)
        except TypeError:
            try:
                return engine.generate(prompt, sampling_params, request_id=request_id)
            except TypeError:
                return engine.generate(prompt, sampling_params, request_id)

    @staticmethod
    def _diff_text(previous: str, current: str) -> str:
        if not previous:
            return current
        if current.startswith(previous):
            return current[len(previous) :]
        return current

    @staticmethod
    def _parse_output(output: Any) -> tuple[str, int, str | None, bool]:
        outputs = getattr(output, "outputs", None) or []
        if not outputs:
            return "", 0, None, bool(getattr(output, "finished", False))

        first = outputs[0]
        text = str(getattr(first, "text", "") or "")
        token_ids = getattr(first, "token_ids", None) or []
        finish_reason = getattr(first, "finish_reason", None)
        finished = bool(getattr(output, "finished", False)) or bool(finish_reason)

        token_count = len(token_ids)
        if token_count <= 0:
            token_count = _estimate_tokens(text)

        return text, token_count, (str(finish_reason) if finish_reason else None), finished

    def _observe_success(self, *, completion_tokens: int, generation_seconds: float) -> None:
        with self._metrics_lock:
            self._total_requests += 1
            self._total_tokens_generated += max(0, completion_tokens)
            self._total_generation_seconds += max(0.0, generation_seconds)
            self._current_batch_size = max(1, self._current_batch_size)
            self._last_success_at = _now_utc()

    def _update_gpu_memory_metric(self) -> None:
        try:
            import torch  # type: ignore[import-not-found]

            if torch.cuda.is_available():
                used = int(torch.cuda.memory_allocated())
            else:
                used = 0
        except Exception:
            used = 0

        with self._metrics_lock:
            self._last_gpu_memory_used_bytes = max(0, used)

    def _average_tokens_per_second_raw(self) -> float:
        with self._metrics_lock:
            if self._total_generation_seconds <= 0:
                return 0.0
            return self._total_tokens_generated / self._total_generation_seconds

    def get_metrics(self) -> dict[str, Any]:
        with self._metrics_lock:
            avg_tps = (
                self._total_tokens_generated / self._total_generation_seconds
                if self._total_generation_seconds > 0
                else 0.0
            )
            return {
                "total_requests": self._total_requests,
                "total_tokens_generated": self._total_tokens_generated,
                "average_tokens_per_second": avg_tps,
                "current_batch_size": self._current_batch_size,
                "gpu_memory_used_bytes": self._last_gpu_memory_used_bytes,
                "last_successful_inference": self._last_success_at.isoformat() if self._last_success_at else None,
            }

    async def health(self) -> dict[str, Any]:
        self._update_gpu_memory_metric()

        model_loaded = self.is_ready()
        queue_depth = self.queue_depth()
        status = "ready" if model_loaded else "loading"
        if self._startup_error:
            status = "error"

        return {
            "status": status,
            "model_loaded": model_loaded,
            "model_id": self.model_id,
            "model_path": self.model_path,
            "queue_depth": queue_depth,
            "engine_running": model_loaded,
            "uptime_seconds": int((_now_utc() - self._started_at).total_seconds()),
            "startup_error": self._startup_error,
            **self.get_metrics(),
        }
