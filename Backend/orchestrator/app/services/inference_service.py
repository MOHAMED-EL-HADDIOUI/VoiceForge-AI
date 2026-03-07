from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Any

import httpx

try:
    from redis.asyncio import Redis
except Exception:  # pragma: no cover
    Redis = None  # type: ignore[assignment]


class InferenceMetrics:
    def __init__(self, window_size: int = 1000) -> None:
        self._lock = Lock()
        self._window_size = window_size

        self._prompt_tokens_total = 0
        self._completion_tokens_total = 0
        self._requests_total = 0
        self._errors_total = 0

        self._latency_ms_windows: dict[str, deque] = defaultdict(
            lambda: deque(maxlen=window_size)
        )
        self._error_counts: dict[str, int] = defaultdict(int)

        self._model_latency_sums: dict[str, float] = defaultdict(float)
        self._model_latency_counts: dict[str, int] = defaultdict(int)

    def observe(
        self,
        *,
        model_name: str,
        latency_ms: float,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        success: bool = True,
    ) -> None:
        with self._lock:
            self._requests_total += 1
            self._prompt_tokens_total += max(0, prompt_tokens)
            self._completion_tokens_total += max(0, completion_tokens)

            self._latency_ms_windows[model_name].append(latency_ms)

            if success:
                self._model_latency_sums[model_name] += latency_ms
                self._model_latency_counts[model_name] += 1
            else:
                self._errors_total += 1
                self._error_counts[model_name] += 1

    def _calculate_percentile(self, values: list[float], percentile: float) -> float:
        if not values:
            return 0.0
        sorted_values = sorted(values)
        index = int(len(sorted_values) * percentile / 100)
        return sorted_values[min(index, len(sorted_values) - 1)]

    def render_prometheus(self, *, service_name: str = "inference") -> str:
        with self._lock:
            lines = []

            lines.append(
                f"# HELP {service_name}_requests_total Total number of inference requests"
            )
            lines.append(f"# TYPE {service_name}_requests_total counter")
            lines.append(f"{service_name}_requests_total {self._requests_total}")

            lines.append(
                f"# HELP {service_name}_prompt_tokens_total Total prompt tokens used"
            )
            lines.append(f"# TYPE {service_name}_prompt_tokens_total counter")
            lines.append(
                f"{service_name}_prompt_tokens_total {self._prompt_tokens_total}"
            )

            lines.append(
                f"# HELP {service_name}_completion_tokens_total Total completion tokens generated"
            )
            lines.append(f"# TYPE {service_name}_completion_tokens_total counter")
            lines.append(
                f"{service_name}_completion_tokens_total {self._completion_tokens_total}"
            )

            lines.append(
                f"# HELP {service_name}_errors_total Total number of inference errors"
            )
            lines.append(f"# TYPE {service_name}_errors_total counter")
            lines.append(f"{service_name}_errors_total {self._errors_total}")

            for model_name in self._latency_ms_windows:
                window = list(self._latency_ms_windows[model_name])
                if window:
                    p50 = self._calculate_percentile(window, 50)
                    p95 = self._calculate_percentile(window, 95)
                    p99 = self._calculate_percentile(window, 99)

                    lines.append(
                        f"# HELP {service_name}_latency_ms Latency in milliseconds"
                    )
                    lines.append(f"# TYPE {service_name}_latency_ms summary")
                    lines.append(
                        f'{service_name}_latency_ms{{model="{model_name}",quantile="50"}} {p50:.2f}'
                    )
                    lines.append(
                        f'{service_name}_latency_ms{{model="{model_name}",quantile="95"}} {p95:.2f}'
                    )
                    lines.append(
                        f'{service_name}_latency_ms{{model="{model_name}",quantile="99"}} {p99:.2f}'
                    )

                    if self._model_latency_counts[model_name] > 0:
                        avg_latency = (
                            self._model_latency_sums[model_name]
                            / self._model_latency_counts[model_name]
                        )
                        lines.append(
                            f'{service_name}_latency_ms{{model="{model_name}",quantile="avg"}} {avg_latency:.2f}'
                        )

                    error_count = self._error_counts.get(model_name, 0)
                    lines.append(
                        f"# HELP {service_name}_errors_by_model_total Errors by model"
                    )
                    lines.append(f"# TYPE {service_name}_errors_by_model_total counter")
                    lines.append(
                        f'{service_name}_errors_by_model_total{{model="{model_name}"}} {error_count}'
                    )

            return "\n".join(lines)


try:  # pragma: no cover
    from opentelemetry.trace import format_span_id, format_trace_id, get_current_span
except Exception:  # pragma: no cover
    format_span_id = None  # type: ignore[assignment]
    format_trace_id = None  # type: ignore[assignment]
    get_current_span = None  # type: ignore[assignment]


INFERENCE_MODE_MOCK = "mock"
INFERENCE_MODE_OPENAI_COMPATIBLE = "openai_compatible"
SUPPORTED_INFERENCE_MODES = frozenset(
    {INFERENCE_MODE_MOCK, INFERENCE_MODE_OPENAI_COMPATIBLE}
)

logger = logging.getLogger("voiceforge.inference")


class ConversationInferenceError(RuntimeError):
    pass


class _SimpleCircuitBreaker:
    def __init__(
        self, *, failure_threshold: int = 5, open_seconds: float = 30.0
    ) -> None:
        self._failure_threshold = max(1, failure_threshold)
        self._open_seconds = max(1.0, open_seconds)
        self._failures = 0
        self._open_until = 0.0

    def allow(self) -> bool:
        return time.monotonic() >= self._open_until

    def on_success(self) -> None:
        self._failures = 0
        self._open_until = 0.0

    def on_failure(self) -> None:
        self._failures += 1
        if self._failures >= self._failure_threshold:
            self._open_until = time.monotonic() + self._open_seconds


class ConversationInferenceService:
    def __init__(
        self,
        *,
        mode: str,
        base_url: str,
        chat_path: str,
        health_path: str,
        api_key: str,
        timeout_seconds: float,
        temperature: float,
        max_output_tokens: int,
        fallback_to_mock: bool,
        personaplex_model_server_url: str = "",
        personaplex_timeout: float = 30.0,
        personaplex_retry_attempts: int = 3,
        personaplex_enable_caching: bool = False,
        personaplex_backup_model_server_url: str = "",
        personaplex_hedge_delay_seconds: float = 5.0,
        redis_url: str = "",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        normalized_mode = mode.strip().lower()
        if normalized_mode not in SUPPORTED_INFERENCE_MODES:
            raise ValueError(
                f"Unsupported inference mode '{mode}'. "
                f"Supported modes: {', '.join(sorted(SUPPORTED_INFERENCE_MODES))}"
            )

        self._mode = normalized_mode
        self._base_url = base_url.strip().rstrip("/")
        self._chat_path = chat_path.strip()
        self._health_path = health_path.strip()
        self._api_key = api_key.strip()
        self._timeout_seconds = timeout_seconds
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens
        self._fallback_to_mock = fallback_to_mock

        self._personaplex_model_server_url = (
            personaplex_model_server_url.strip().rstrip("/")
        )
        self._personaplex_timeout = max(1.0, personaplex_timeout)
        self._personaplex_retry_attempts = max(0, personaplex_retry_attempts)
        self._personaplex_enable_caching = bool(personaplex_enable_caching)
        self._personaplex_backup_model_server_url = (
            personaplex_backup_model_server_url.strip().rstrip("/")
        )
        self._personaplex_hedge_delay_seconds = max(
            0.0, personaplex_hedge_delay_seconds
        )
        self._redis_url = redis_url.strip()
        self._redis: Redis | None = None

        if (
            self._mode == INFERENCE_MODE_OPENAI_COMPATIBLE
            and not self._base_url
            and not self._personaplex_model_server_url
        ):
            raise ValueError(
                "VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL or VOICEFORGE_PERSONAPLEX_MODEL_SERVER_URL must be set "
                "when VOICEFORGE_CONVERSATION_INFERENCE_MODE=openai_compatible"
            )

        self._client = http_client
        self._owns_client = http_client is None
        self._breaker = _SimpleCircuitBreaker(failure_threshold=5, open_seconds=30.0)
        self._metrics = InferenceMetrics(window_size=1000)

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def generation_config(self) -> dict[str, Any]:
        return {
            "temperature": self._temperature,
            "max_tokens": self._max_output_tokens,
            "mode": self._mode,
        }

    def model_version(self, model_name: str) -> str:
        normalized = model_name.strip().lower()
        if normalized.startswith("personaplex-"):
            return "v1"
        return "unknown"

    def render_prometheus_metrics(self) -> str:
        return self._metrics.render_prometheus(service_name="voiceforge_inference")

    async def connect(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout_seconds)
        if self._redis is None and self._redis_url and Redis is not None:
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
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None
        if self._redis is not None:
            await self._redis.close()
            self._redis = None

    async def readiness(self) -> tuple[bool, str]:
        if self._mode == INFERENCE_MODE_MOCK:
            return True, "mock"

        if not self._health_path:
            return True, "up"

        client = self._get_client()
        base_url = self._personaplex_model_server_url or self._base_url
        if not base_url:
            return False, "down"

        try:
            response = await client.get(
                self._resolve_url(base_url, self._health_path),
                headers=self._build_headers(),
            )
        except Exception:
            return False, "down"
        return response.status_code < 400, (
            "up" if response.status_code < 400 else "down"
        )

    async def generate_reply(
        self,
        *,
        user_message: str,
        model_name: str,
        conversation_id: str,
        traceparent: str | None = None,
        request_id: str | None = None,
    ) -> str:
        if self._mode == INFERENCE_MODE_MOCK:
            return self._mock_reply(user_message, model_name)

        if not self._breaker.allow():
            logger.warning(
                "conversation_inference_circuit_open conversation_id=%s model=%s",
                conversation_id,
                model_name,
            )
            if self._fallback_to_mock:
                return self._mock_reply(user_message, model_name)
            raise ConversationInferenceError(
                "Conversation model circuit breaker is open"
            )

        cache_key = self._cache_key(user_message=user_message, model_name=model_name)
        if self._personaplex_enable_caching and self._temperature == 0:
            cached = await self._cache_get(cache_key)
            if cached:
                return cached

        started = time.perf_counter()
        try:
            response_text = await self._generate_with_retries(
                user_message=user_message,
                model_name=model_name,
                conversation_id=conversation_id,
                traceparent=traceparent,
                request_id=request_id,
            )
            self._breaker.on_success()
            if (
                self._personaplex_enable_caching
                and self._temperature == 0
                and response_text
            ):
                await self._cache_set(cache_key, response_text, ttl_seconds=3600)

            elapsed = time.perf_counter() - started
            logger.info(
                "conversation_inference_ok conversation_id=%s model=%s latency_ms=%s tokens_out=%s",
                conversation_id,
                model_name,
                int(elapsed * 1000),
                max(1, len(response_text.split())),
            )

            self._metrics.observe(
                model_name=model_name,
                latency_ms=int(elapsed * 1000),
                prompt_tokens=max(1, len(user_message.split())),
                completion_tokens=max(1, len(response_text.split())),
                success=True,
            )

            logger.info(
                "inference_metrics_json %s",
                json.dumps(
                    {
                        "conversation_id": conversation_id,
                        "model_name": model_name,
                        "latency_ms": int(elapsed * 1000),
                        "prompt_tokens": max(1, len(user_message.split())),
                        "completion_tokens": max(1, len(response_text.split())),
                        "success": True,
                    }
                ),
            )
            return response_text
        except Exception as exc:
            self._breaker.on_failure()
            elapsed = time.perf_counter() - started
            logger.exception(
                "conversation_inference_failed conversation_id=%s model=%s latency_ms=%s",
                conversation_id,
                model_name,
                int(elapsed * 1000),
            )

            self._metrics.observe(
                model_name=model_name,
                latency_ms=int(elapsed * 1000),
                prompt_tokens=max(1, len(user_message.split())),
                completion_tokens=0,
                success=False,
            )

            logger.info(
                "inference_metrics_json %s",
                json.dumps(
                    {
                        "conversation_id": conversation_id,
                        "model_name": model_name,
                        "latency_ms": int(elapsed * 1000),
                        "prompt_tokens": max(1, len(user_message.split())),
                        "completion_tokens": 0,
                        "success": False,
                    }
                ),
            )
            if self._fallback_to_mock:
                return self._mock_reply(user_message, model_name)
            raise ConversationInferenceError(
                "Conversation model inference failed"
            ) from exc

    async def _generate_with_retries(
        self,
        *,
        user_message: str,
        model_name: str,
        conversation_id: str,
        traceparent: str | None,
        request_id: str | None,
    ) -> str:
        max_attempts = max(1, self._personaplex_retry_attempts + 1)

        for attempt in range(max_attempts):
            try:
                return await self._generate_once(
                    user_message=user_message,
                    model_name=model_name,
                    conversation_id=conversation_id,
                    traceparent=traceparent,
                    request_id=request_id,
                )
            except Exception as exc:
                if not self._is_retryable(exc) or attempt >= max_attempts - 1:
                    raise
                backoff = float(2**attempt)
                await asyncio.sleep(backoff)
        raise ConversationInferenceError("Unexpected retry flow")

    async def _generate_once(
        self,
        *,
        user_message: str,
        model_name: str,
        conversation_id: str,
        traceparent: str | None,
        request_id: str | None,
    ) -> str:
        primary_base_url = self._personaplex_model_server_url or self._base_url
        if not primary_base_url:
            raise ConversationInferenceError("No model server URL configured")

        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": user_message}],
            "temperature": self._temperature,
            "max_tokens": self._max_output_tokens,
            "stream": False,
        }
        if isinstance(request_id, str) and request_id.strip():
            payload["request_id"] = request_id.strip()

        timeout_seconds = (
            self._personaplex_timeout
            if model_name == "personaplex-7b-v1"
            else self._timeout_seconds
        )

        if (
            model_name == "personaplex-7b-v1"
            and self._personaplex_backup_model_server_url
            and self._personaplex_hedge_delay_seconds > 0
        ):
            return await self._hedged_request(
                payload=payload,
                conversation_id=conversation_id,
                primary_base_url=primary_base_url,
                backup_base_url=self._personaplex_backup_model_server_url,
                timeout_seconds=timeout_seconds,
                traceparent=traceparent,
                request_id=request_id,
            )

        return await self._post_completion(
            payload=payload,
            conversation_id=conversation_id,
            base_url=primary_base_url,
            timeout_seconds=timeout_seconds,
            traceparent=traceparent,
            request_id=request_id,
        )

    async def _hedged_request(
        self,
        *,
        payload: dict[str, Any],
        conversation_id: str,
        primary_base_url: str,
        backup_base_url: str,
        timeout_seconds: float,
        traceparent: str | None,
        request_id: str | None,
    ) -> str:
        primary_task = asyncio.create_task(
            self._post_completion(
                payload=payload,
                conversation_id=conversation_id,
                base_url=primary_base_url,
                timeout_seconds=timeout_seconds,
                traceparent=traceparent,
                request_id=request_id,
            )
        )

        try:
            return await asyncio.wait_for(
                primary_task, timeout=self._personaplex_hedge_delay_seconds
            )
        except asyncio.TimeoutError:
            backup_task = asyncio.create_task(
                self._post_completion(
                    payload=payload,
                    conversation_id=conversation_id,
                    base_url=backup_base_url,
                    timeout_seconds=timeout_seconds,
                    traceparent=traceparent,
                    request_id=request_id,
                )
            )
            done, pending = await asyncio.wait(
                {primary_task, backup_task}, return_when=asyncio.FIRST_COMPLETED
            )
            for task in pending:
                task.cancel()
            first = done.pop()
            return await first

    async def _post_completion(
        self,
        *,
        payload: dict[str, Any],
        conversation_id: str,
        base_url: str,
        timeout_seconds: float,
        traceparent: str | None,
        request_id: str | None,
    ) -> str:
        client = self._get_client()

        # Ensure base_url doesn't end with slash and chat_path starts with slash
        endpoint = f"{base_url.rstrip('/')}{self._chat_path}"
        if not self._chat_path.startswith("/"):
            endpoint = f"{base_url.rstrip('/')}/{self._chat_path}"

        headers = self._build_headers(traceparent=traceparent, request_id=request_id)

        try:
            response = await client.post(
                endpoint,
                json=payload,
                headers=headers,
                timeout=timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()

            # Handle different response formats
            if "choices" in data:
                content = data["choices"][0]["message"]["content"]
                return content if content else ""
            elif "response" in data:
                return data["response"]
            else:
                # Fallback for other formats
                return str(data)

        except Exception as e:
            logger.error(f"Inference request failed: {e}")
            raise ConversationInferenceError(f"Request failed: {str(e)}")

    def _resolve_url(self, base_url: str, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        normalized_path = path if path.startswith("/") else f"/{path}"
        return f"{base_url.rstrip('/')}{normalized_path}"

    def _build_headers(
        self,
        *,
        traceparent: str | None = None,
        request_id: str | None = None,
    ) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        traceparent_value = (traceparent or "").strip() or self._current_traceparent()
        if traceparent_value:
            headers["traceparent"] = traceparent_value

        if isinstance(request_id, str) and request_id.strip():
            headers["X-Request-Id"] = request_id.strip()
        return headers

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout_seconds)
            self._owns_client = True
        return self._client

    @staticmethod
    def _mock_reply(user_message: str, model_name: str) -> str:
        clean_message = user_message.strip().replace("\n", " ")
        return f"[{model_name}] Processed message: {clean_message[:240]}"

    @staticmethod
    def _current_traceparent() -> str | None:
        if (
            get_current_span is None
            or format_trace_id is None
            or format_span_id is None
        ):
            return None
        try:
            span = get_current_span()
            span_context = span.get_span_context() if span is not None else None
            if span_context is None or not span_context.is_valid:
                return None
            trace_id = format_trace_id(span_context.trace_id)
            span_id = format_span_id(span_context.span_id)
            flags = f"{int(span_context.trace_flags):02x}"
            return f"00-{trace_id}-{span_id}-{flags}"
        except Exception:
            return None

    @staticmethod
    def _is_retryable(exc: Exception) -> bool:
        if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
            return True
        if isinstance(exc, httpx.HTTPStatusError):
            return exc.response.status_code in {429, 500, 502, 503, 504}
        return False

    def _cache_key(self, *, user_message: str, model_name: str) -> str:
        payload = f"{model_name}|{self._temperature}|{self._max_output_tokens}|{user_message.strip()}"
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        return f"voiceforge:inference-cache:{digest}"

    async def _cache_get(self, key: str) -> str | None:
        redis = self._redis
        if redis is None:
            return None
        try:
            value = await redis.get(key)
        except Exception:
            return None
        if not value:
            return None
        return value.strip() or None

    async def _cache_set(self, key: str, value: str, *, ttl_seconds: int) -> None:
        redis = self._redis
        if redis is None or not value.strip():
            return
        try:
            await redis.set(key, value, ex=ttl_seconds)
        except Exception:
            return


def _extract_response_text(payload: dict[str, Any]) -> str | None:
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        first_choice = choices[0]
        if isinstance(first_choice, dict):
            message = first_choice.get("message")
            if isinstance(message, dict):
                content = _content_to_text(message.get("content"))
                if content:
                    return content
            text = first_choice.get("text")
            if isinstance(text, str) and text.strip():
                return text.strip()

    output_text = _content_to_text(payload.get("output_text"))
    if output_text:
        return output_text

    return None


def _content_to_text(content: Any) -> str | None:
    if isinstance(content, str):
        text = content.strip()
        return text or None

    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, str) and part.strip():
                parts.append(part.strip())
                continue
            if isinstance(part, dict):
                text = part.get("text")
                if isinstance(text, str) and text.strip():
                    parts.append(text.strip())
        if parts:
            return "\n".join(parts)

    return None
