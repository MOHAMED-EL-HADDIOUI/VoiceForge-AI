from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock
from typing import Any, AsyncIterator

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import AliasChoices, BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

try:
    from redis.asyncio import Redis
except Exception:  # pragma: no cover
    Redis = None  # type: ignore[assignment]

try:  # pragma: no cover
    from opentelemetry import trace
except Exception:  # pragma: no cover
    trace = None

try:  # pragma: no cover
    from opentelemetry.propagate import extract as otel_extract
except Exception:  # pragma: no cover
    otel_extract = None

from .adapters import (
    PersonaPlexAdapter,
    PersonaPlexAdapterError,
    PersonaPlexInvalidRequestError,
    PersonaPlexModelUnavailableError,
    PersonaPlexTimeoutError,
)

try:
    from .adapters.personaplex_transformers import PersonaPlexTransformersAdapter
except ImportError:
    PersonaPlexTransformersAdapter = None  # type: ignore[assignment,misc]


LOGGER = logging.getLogger("voiceforge.model_server.llm")


def _configure_logging(level: str) -> None:
    resolved_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=resolved_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def _as_list(csv_text: str) -> list[str]:
    return [item.strip() for item in csv_text.split(",") if item.strip()]


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _estimate_tokens(text: str) -> int:
    cleaned = text.strip()
    if not cleaned:
        return 0
    return max(1, len(cleaned.split()))


def _error_payload(*, message: str, error_type: str, code: str | None = None) -> dict[str, Any]:
    return {"error": {"message": message, "type": error_type, "code": code or error_type}}


def _openai_error_response(
    *, status_code: int, message: str, error_type: str, code: str | None = None, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=_error_payload(message=message, error_type=error_type, code=code), headers=headers)


def _sse_data(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=True)}\\n\\n"


def _truncate_log_text(value: str, *, limit: int = 200) -> str:
    text = value.strip()
    if len(text) <= limit:
        return text
    return f"{text[:limit]}..."


def _content_log_preview(content: Any) -> str:
    if isinstance(content, str):
        return _truncate_log_text(content)
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    parts.append(text.strip())
            elif isinstance(item, str) and item.strip():
                parts.append(item.strip())
        return _truncate_log_text("\\n".join(parts))
    return _truncate_log_text(str(content or ""))


def _chat_payload_log_preview(payload: dict[str, Any]) -> dict[str, Any]:
    messages = payload.get("messages")
    safe_messages: list[dict[str, str]] = []
    if isinstance(messages, list):
        for entry in messages[:8]:
            if not isinstance(entry, dict):
                continue
            role = str(entry.get("role", "")).strip().lower() or "user"
            safe_messages.append(
                {
                    "role": role,
                    "content": _content_log_preview(entry.get("content")),
                }
            )

    return {
        "model": str(payload.get("model", "") or "").strip(),
        "stream": bool(payload.get("stream", False)),
        "request_id": str(payload.get("request_id", "") or "").strip(),
        "messages": safe_messages,
    }


def _extract_trace_context(headers: Any) -> Any | None:
    if otel_extract is None:
        return None
    try:
        carrier = {str(key).lower(): str(value) for key, value in headers.items()}
        return otel_extract(carrier)
    except Exception:
        return None


class LLMSettings(BaseSettings):
    service_name: str = "voiceforge-model-llm"
    log_level: str = "INFO"
    backend: str = "personaplex"
    model_id: str = "personaplex-7b-v1"
    model_path: str = Field(
        default="models/personaplex-7b-v1",
        validation_alias=AliasChoices(
            "VOICEFORGE_MODEL_LLM_MODEL_PATH",
            "PERSONAPLEX_MODEL_PATH",
        ),
    )

    openai_compatible_base_url: str = ""
    openai_compatible_chat_path: str = "/v1/chat/completions"
    openai_compatible_api_key: str = ""

    timeout_seconds: float = Field(
        default=60.0,
        ge=1.0,
        le=600.0,
        validation_alias=AliasChoices(
            "VOICEFORGE_MODEL_LLM_TIMEOUT_SECONDS",
            "PERSONAPLEX_TIMEOUT_SECONDS",
        ),
    )
    cors_allow_origins: str = "*"

    redis_url: str = ""
    response_cache_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    response_cache_prefix: str = "voiceforge:llm:responses"
    rate_limit_prefix: str = "voiceforge:llm:ratelimit"
    rate_limit_rps: float = Field(
        default=8.0,
        ge=0.1,
        le=2000.0,
        validation_alias=AliasChoices(
            "VOICEFORGE_MODEL_LLM_RATE_LIMIT_RPS",
            "PERSONAPLEX_RATE_LIMIT_RPS",
        ),
    )

    admin_token: str = ""

    model_config = SettingsConfigDict(env_prefix="VOICEFORGE_MODEL_LLM_", extra="ignore", protected_namespaces=())


class ChatMessage(BaseModel):
    role: str
    content: str | list[dict[str, Any]]


class ChatCompletionRequest(BaseModel):
    model: str | None = None
    messages: list[ChatMessage] = Field(min_length=1)
    stream: bool = False
    request_id: str | None = Field(default=None, min_length=1, max_length=128)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int = Field(default=512, ge=1, le=8192)
    top_p: float = Field(default=0.95, ge=0.0, le=1.0)
    top_k: int = Field(default=-1, ge=-1, le=5000)
    presence_penalty: float = Field(default=0.0, ge=-2.0, le=2.0)
    frequency_penalty: float = Field(default=0.0, ge=-2.0, le=2.0)
    stop: list[str] | str | None = None


@dataclass(slots=True)
class CompletionEnvelope:
    completion_id: str
    created: int
    model: str
    text: str
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str


@dataclass(slots=True)
class AppState:
    settings: LLMSettings
    metrics: "MetricsRegistry"
    adapter: Any | None = None
    cache: "ResponseCache" | None = None
    rate_limiter: "TokenBucketRateLimiter" | None = None
    startup_task: asyncio.Task[None] | None = None
    started_at: datetime = _utc_now()
    last_successful_inference: datetime | None = None

class ResponseCache:
    def __init__(self, *, redis_url: str, prefix: str, ttl_seconds: int) -> None:
        self._redis_url = redis_url.strip()
        self._prefix = prefix.strip() or "voiceforge:llm:responses"
        self._ttl_seconds = ttl_seconds
        self._redis: Redis | None = None
        self._memory: dict[str, tuple[dict[str, Any], float]] = {}

    async def connect(self) -> None:
        if not self._redis_url or Redis is None:
            return
        try:
            self._redis = Redis.from_url(self._redis_url, decode_responses=True, socket_connect_timeout=0.25, socket_timeout=0.25)
            await asyncio.wait_for(self._redis.ping(), timeout=0.25)
        except Exception:
            self._redis = None

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.close()
            self._redis = None

    async def get(self, request_id: str) -> dict[str, Any] | None:
        key = self._key(request_id)
        if self._redis is not None:
            try:
                raw = await self._redis.get(key)
                if raw:
                    return json.loads(raw)
            except Exception:
                pass

        row = self._memory.get(key)
        if row is None:
            return None
        payload, expires_at = row
        if expires_at <= time.monotonic():
            self._memory.pop(key, None)
            return None
        return payload

    async def set(self, request_id: str, payload: dict[str, Any]) -> None:
        key = self._key(request_id)
        if self._redis is not None:
            try:
                await self._redis.set(key, json.dumps(payload, ensure_ascii=True), ex=self._ttl_seconds)
                return
            except Exception:
                pass
        self._memory[key] = (payload, time.monotonic() + self._ttl_seconds)

    def _key(self, request_id: str) -> str:
        return f"{self._prefix}:{request_id}"


class TokenBucketRateLimiter:
    def __init__(self, *, redis_url: str, prefix: str, requests_per_second: float) -> None:
        self._redis_url = redis_url.strip()
        self._prefix = prefix.strip() or "voiceforge:llm:ratelimit"
        self._rps = max(0.1, requests_per_second)
        self._capacity = max(1.0, self._rps)
        self._redis: Redis | None = None
        self._memory: dict[str, tuple[float, float]] = {}
        self._lock = asyncio.Lock()

    async def connect(self) -> None:
        if not self._redis_url or Redis is None:
            return
        try:
            self._redis = Redis.from_url(self._redis_url, decode_responses=True, socket_connect_timeout=0.25, socket_timeout=0.25)
            await asyncio.wait_for(self._redis.ping(), timeout=0.25)
        except Exception:
            self._redis = None

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.close()
            self._redis = None

    async def allow(self, identity: str) -> tuple[bool, float]:
        if self._redis is not None:
            return await self._allow_redis(identity)
        return await self._allow_memory(identity)

    async def _allow_memory(self, identity: str) -> tuple[bool, float]:
        now = time.monotonic()
        key = self._key(identity)
        async with self._lock:
            tokens, last_refill = self._memory.get(key, (self._capacity, now))
            elapsed = max(0.0, now - last_refill)
            tokens = min(self._capacity, tokens + elapsed * self._rps)
            if tokens < 1.0:
                retry_after = max(0.01, (1.0 - tokens) / self._rps)
                self._memory[key] = (tokens, now)
                return False, retry_after
            tokens -= 1.0
            self._memory[key] = (tokens, now)
            return True, 0.0

    async def _allow_redis(self, identity: str) -> tuple[bool, float]:
        assert self._redis is not None
        now = time.monotonic()
        key = self._key(identity)
        try:
            payload = await self._redis.hgetall(key)
            tokens = float(payload.get("tokens", self._capacity))
            last_refill = float(payload.get("last", now))
            elapsed = max(0.0, now - last_refill)
            tokens = min(self._capacity, tokens + elapsed * self._rps)
            if tokens < 1.0:
                retry_after = max(0.01, (1.0 - tokens) / self._rps)
                await self._redis.hset(key, mapping={"tokens": tokens, "last": now})
                await self._redis.expire(key, 120)
                return False, retry_after
            tokens -= 1.0
            await self._redis.hset(key, mapping={"tokens": tokens, "last": now})
            await self._redis.expire(key, 120)
            return True, 0.0
        except Exception:
            return await self._allow_memory(identity)

    def _key(self, identity: str) -> str:
        return f"{self._prefix}:{identity}"


class MetricsRegistry:
    def __init__(self) -> None:
        self._lock = Lock()
        self._requests_total: dict[tuple[str, str], int] = defaultdict(int)
        self._duration_sum: dict[str, float] = defaultdict(float)
        self._duration_count: dict[str, int] = defaultdict(int)
        self._tokens_total = 0
        self._gpu_memory_bytes = 0

    def observe_request(self, *, backend: str, status: str, duration_seconds: float) -> None:
        with self._lock:
            self._requests_total[(backend, status)] += 1
            self._duration_sum[backend] += max(0.0, duration_seconds)
            self._duration_count[backend] += 1

    def observe_tokens(self, count: int) -> None:
        with self._lock:
            self._tokens_total += max(0, count)

    def set_gpu_memory(self, bytes_used: int) -> None:
        with self._lock:
            self._gpu_memory_bytes = max(0, int(bytes_used))

    def render_prometheus(self) -> str:
        with self._lock:
            rows = dict(self._requests_total)
            duration_sum = dict(self._duration_sum)
            duration_count = dict(self._duration_count)
            tokens_total = self._tokens_total
            gpu_memory = self._gpu_memory_bytes

        lines = [
            "# HELP llm_requests_total Total LLM requests grouped by backend and status.",
            "# TYPE llm_requests_total counter",
        ]
        for (backend, status), value in sorted(rows.items()):
            lines.append(f'llm_requests_total{{backend="{backend}",status="{status}"}} {value}')

        lines.extend([
            "# HELP llm_request_duration_seconds_sum Total request duration by backend.",
            "# TYPE llm_request_duration_seconds_sum counter",
        ])
        for backend, value in sorted(duration_sum.items()):
            lines.append(f'llm_request_duration_seconds_sum{{backend="{backend}"}} {value:.9f}')

        lines.extend([
            "# HELP llm_request_duration_seconds_count Request duration count by backend.",
            "# TYPE llm_request_duration_seconds_count counter",
        ])
        for backend, value in sorted(duration_count.items()):
            lines.append(f'llm_request_duration_seconds_count{{backend="{backend}"}} {value}')

        lines.extend([
            "# HELP llm_tokens_generated_total Total generated completion tokens.",
            "# TYPE llm_tokens_generated_total counter",
            f"llm_tokens_generated_total {tokens_total}",
            "# HELP llm_gpu_memory_bytes Current GPU memory used by LLM backend.",
            "# TYPE llm_gpu_memory_bytes gauge",
            f"llm_gpu_memory_bytes {gpu_memory}",
        ])
        return "\\n".join(lines) + "\\n"

class MockAdapter:
    backend_name = "mock"

    def __init__(self, *, model_id: str) -> None:
        self.model_id = model_id

    async def startup(self) -> None:
        return None

    async def close(self) -> None:
        return None

    async def health(self) -> dict[str, Any]:
        return {
            "status": "ready",
            "model_loaded": True,
            "model_id": self.model_id,
            "queue_depth": 0,
            "engine_running": True,
            "startup_error": None,
            "gpu_memory_used_bytes": 0,
        }

    def queue_depth(self) -> int:
        return 0

    def get_metrics(self) -> dict[str, Any]:
        return {
            "gpu_memory_used_bytes": 0,
            "current_batch_size": 1,
        }

    async def cancel(self, request_id: str) -> None:
        return None

    async def generate(self, **kwargs: Any) -> Any:
        messages = kwargs.get("messages", []) or []
        prompt = ""
        for entry in reversed(messages):
            if str(entry.get("role", "")).lower() == "user":
                content = entry.get("content", "")
                prompt = content if isinstance(content, str) else json.dumps(content, ensure_ascii=True)
                break
        text = f"[{self.model_id}] {prompt[:240]}"

        class _Result:
            def __init__(self, text: str) -> None:
                self.text = text
                self.prompt_tokens = max(1, _estimate_tokens(prompt))
                self.completion_tokens = max(1, _estimate_tokens(text))
                self.finish_reason = "stop"

        return _Result(text)

    async def stream_generate(self, **kwargs: Any) -> AsyncIterator[Any]:
        result = await self.generate(**kwargs)

        class _Chunk:
            def __init__(self, token_text: str, prompt_tokens: int, completion_tokens: int, is_final: bool, finish_reason: str | None) -> None:
                self.token_text = token_text
                self.prompt_tokens = prompt_tokens
                self.completion_tokens = completion_tokens
                self.is_final = is_final
                self.finish_reason = finish_reason

        for token in result.text.split(" "):
            if token:
                yield _Chunk(token + " ", result.prompt_tokens, result.completion_tokens, False, None)
        yield _Chunk("", result.prompt_tokens, result.completion_tokens, True, "stop")


class OpenAICompatibleAdapter:
    backend_name = "openai_compatible"

    def __init__(self, *, base_url: str, chat_path: str, model_id: str, api_key: str, timeout_seconds: float) -> None:
        self._base_url = base_url.rstrip("/")
        self._chat_path = chat_path if chat_path.startswith("/") else f"/{chat_path}"
        self._api_key = api_key.strip()
        self.model_id = model_id
        self._timeout = timeout_seconds
        self._client: httpx.AsyncClient | None = None

    async def startup(self) -> None:
        self._client = httpx.AsyncClient(timeout=self._timeout)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def health(self) -> dict[str, Any]:
        return {
            "status": "ready" if self._client is not None else "loading",
            "model_loaded": self._client is not None,
            "model_id": self.model_id,
            "queue_depth": 0,
            "engine_running": self._client is not None,
            "startup_error": None,
            "gpu_memory_used_bytes": 0,
        }

    def queue_depth(self) -> int:
        return 0

    def get_metrics(self) -> dict[str, Any]:
        return {
            "gpu_memory_used_bytes": 0,
            "current_batch_size": 1,
        }

    async def cancel(self, request_id: str) -> None:
        return None

    async def generate(self, **kwargs: Any) -> Any:
        if self._client is None:
            raise PersonaPlexModelUnavailableError("OpenAI-compatible adapter is not initialized")

        payload = {
            "model": kwargs.get("model") or self.model_id,
            "messages": kwargs.get("messages") or [],
            "temperature": kwargs.get("temperature", 0.2),
            "max_tokens": kwargs.get("max_tokens", 512),
            "top_p": kwargs.get("top_p", 0.95),
            "frequency_penalty": kwargs.get("frequency_penalty", 0.0),
            "presence_penalty": kwargs.get("presence_penalty", 0.0),
            "stop": kwargs.get("stop"),
            "stream": False,
        }
        headers: dict[str, str] = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        response = await self._client.post(f"{self._base_url}{self._chat_path}", json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

        choices = data.get("choices", []) if isinstance(data, dict) else []
        text = ""
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message", {})
                if isinstance(message, dict) and isinstance(message.get("content"), str):
                    text = str(message.get("content"))

        class _Result:
            def __init__(self, text: str) -> None:
                self.text = text
                self.prompt_tokens = max(1, _estimate_tokens(json.dumps(payload["messages"], ensure_ascii=True)))
                self.completion_tokens = max(1, _estimate_tokens(text))
                self.finish_reason = "stop"

        return _Result(text)

    async def stream_generate(self, **kwargs: Any) -> AsyncIterator[Any]:
        result = await self.generate(**kwargs)

        class _Chunk:
            def __init__(self, token_text: str, prompt_tokens: int, completion_tokens: int, is_final: bool, finish_reason: str | None) -> None:
                self.token_text = token_text
                self.prompt_tokens = prompt_tokens
                self.completion_tokens = completion_tokens
                self.is_final = is_final
                self.finish_reason = finish_reason

        for token in result.text.split(" "):
            if token:
                yield _Chunk(token + " ", result.prompt_tokens, result.completion_tokens, False, None)
        yield _Chunk("", result.prompt_tokens, result.completion_tokens, True, "stop")


def _completion_response_payload(envelope: CompletionEnvelope) -> dict[str, Any]:
    return {
        "id": envelope.completion_id,
        "object": "chat.completion",
        "created": envelope.created,
        "model": envelope.model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": envelope.text}, "finish_reason": envelope.finish_reason}],
        "usage": {
            "prompt_tokens": envelope.prompt_tokens,
            "completion_tokens": envelope.completion_tokens,
            "total_tokens": envelope.prompt_tokens + envelope.completion_tokens,
        },
    }


def _build_rate_limit_identity(request: Request) -> str:
    key_id = request.headers.get("x-api-key-id", "").strip()
    if key_id:
        return f"kid:{key_id}"

    api_key = request.headers.get("x-api-key", "").strip()
    if api_key:
        fingerprint = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]
        return f"key:{fingerprint}"

    auth = request.headers.get("authorization", "").strip()
    if auth:
        fingerprint = hashlib.sha256(auth.encode("utf-8")).hexdigest()[:16]
        return f"auth:{fingerprint}"

    host = request.client.host if request.client else "unknown"
    return f"ip:{host}"


def _priority_from_header(value: str | None) -> int:
    if not value:
        return 0
    normalized = value.strip().lower()
    if normalized in {"high", "urgent", "vip"}:
        return 100
    if normalized in {"low", "background"}:
        return -10
    return 0


async def _create_adapter(settings: LLMSettings) -> Any:
    backend = settings.backend.strip().lower()
    if backend == "mock":
        adapter = MockAdapter(model_id=settings.model_id)
        await adapter.startup()
        return adapter
    if backend == "openai_compatible":
        adapter = OpenAICompatibleAdapter(
            base_url=settings.openai_compatible_base_url,
            chat_path=settings.openai_compatible_chat_path,
            model_id=settings.model_id,
            api_key=settings.openai_compatible_api_key,
            timeout_seconds=settings.timeout_seconds,
        )
        await adapter.startup()
        return adapter
    if backend == "personaplex":
        # Try vLLM first, fall back to transformers
        try:
            adapter = PersonaPlexAdapter(model_id=settings.model_id, model_path=settings.model_path, timeout_seconds=settings.timeout_seconds)
            await adapter.startup()
            return adapter
        except Exception as vllm_exc:
            LOGGER.warning(f"vLLM initialization failed, falling back to transformers: {vllm_exc}")
            if PersonaPlexTransformersAdapter is None:
                raise ValueError("Neither vLLM nor transformers are available for PersonaPlex backend") from vllm_exc
            adapter = PersonaPlexTransformersAdapter(
                model_id=settings.model_id,
                model_path=settings.model_path,
                timeout_seconds=settings.timeout_seconds,
            )
            await adapter.startup()
            return adapter
    if backend == "personaplex_transformers":
        if PersonaPlexTransformersAdapter is None:
            raise ValueError("transformers library is not available")
        adapter = PersonaPlexTransformersAdapter(
            model_id=settings.model_id,
            model_path=settings.model_path,
            timeout_seconds=settings.timeout_seconds,
        )
        await adapter.startup()
        return adapter
    raise ValueError("Unsupported backend. Use personaplex, personaplex_transformers, openai_compatible, or mock.")

def _require_admin(request: Request, *, x_admin_token: str | None) -> None:
    container: AppState = request.app.state.container
    configured = container.settings.admin_token.strip()
    if not configured:
        return

    bearer = request.headers.get("authorization", "")
    bearer_token = ""
    if bearer.lower().startswith("bearer "):
        bearer_token = bearer[7:].strip()

    candidate = (x_admin_token or "").strip() or bearer_token
    if candidate != configured:
        raise HTTPException(status_code=403, detail="Forbidden")


async def _stream_cached_completion(*, cached_payload: dict[str, Any], model: str) -> AsyncIterator[str]:
    completion_id = str(cached_payload.get("id") or f"chatcmpl-{uuid.uuid4().hex}")
    created = int(cached_payload.get("created") or time.time())

    text = ""
    try:
        choices = cached_payload.get("choices", [])
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message", {})
                if isinstance(message, dict):
                    content = message.get("content")
                    if isinstance(content, str):
                        text = content
    except Exception:
        text = ""

    sent_role = False
    for token in text.split(" "):
        if not token:
            continue
        delta: dict[str, Any] = {"content": token + " "}
        if not sent_role:
            delta = {"role": "assistant", "content": token + " "}
            sent_role = True

        payload = {
            "id": completion_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
        }
        yield _sse_data(payload)

    final_payload = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
    }
    yield _sse_data(final_payload)
    yield "data: [DONE]\\n\\n"


async def _stream_live_completion(
    *,
    adapter: Any,
    request: Request,
    request_id: str,
    completion_id: str,
    created: int,
    payload: ChatCompletionRequest,
    model_id: str,
    priority: int,
    cache: ResponseCache | None,
    metrics: MetricsRegistry,
    backend_name: str,
    container: AppState,
    tracer: Any,
    otel_context: Any | None,
) -> AsyncIterator[str]:
    started = time.perf_counter()

    completion_text_parts: list[str] = []
    prompt_tokens = 0
    completion_tokens = 0
    finish_reason = "stop"
    sent_role = False

    async def _iterate() -> AsyncIterator[str]:
        nonlocal prompt_tokens, completion_tokens, finish_reason, sent_role

        async for chunk in adapter.stream_generate(
            messages=[item.model_dump() for item in payload.messages],
            request_id=request_id,
            temperature=payload.temperature,
            top_p=payload.top_p,
            top_k=payload.top_k,
            max_tokens=payload.max_tokens,
            presence_penalty=payload.presence_penalty,
            frequency_penalty=payload.frequency_penalty,
            stop=payload.stop,
            priority=priority,
            timeout_seconds=container.settings.timeout_seconds,
        ):
            if await request.is_disconnected():
                await adapter.cancel(request_id)
                raise asyncio.CancelledError

            prompt_tokens = max(prompt_tokens, int(getattr(chunk, "prompt_tokens", 0) or 0))
            completion_tokens = max(completion_tokens, int(getattr(chunk, "completion_tokens", 0) or 0))

            token_text = str(getattr(chunk, "token_text", "") or "")
            is_final = bool(getattr(chunk, "is_final", False))
            current_finish_reason = getattr(chunk, "finish_reason", None)

            if token_text:
                completion_text_parts.append(token_text)
                delta: dict[str, Any] = {"content": token_text}
                if not sent_role:
                    delta = {"role": "assistant", "content": token_text}
                    sent_role = True
                event_payload = {
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created,
                    "model": model_id,
                    "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
                }
                yield _sse_data(event_payload)

            if is_final:
                finish_reason = str(current_finish_reason or "stop")
                final_payload = {
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created,
                    "model": model_id,
                    "choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}],
                }
                yield _sse_data(final_payload)
                yield "data: [DONE]\\n\\n"
                break

    try:
        if tracer is not None:
            span_kwargs: dict[str, Any] = {}
            if otel_context is not None:
                span_kwargs["context"] = otel_context
            with tracer.start_as_current_span("llm.stream_completion", **span_kwargs):
                async for event in _iterate():
                    yield event
        else:
            async for event in _iterate():
                yield event

        response_payload = _completion_response_payload(
            CompletionEnvelope(
                completion_id=completion_id,
                created=created,
                model=model_id,
                text="".join(completion_text_parts).strip(),
                prompt_tokens=max(1, prompt_tokens) if prompt_tokens <= 0 else prompt_tokens,
                completion_tokens=max(1, completion_tokens) if completion_tokens <= 0 else completion_tokens,
                finish_reason=finish_reason,
            )
        )
        if cache is not None:
            await cache.set(request_id, response_payload)

        elapsed = time.perf_counter() - started
        metrics.observe_request(backend=backend_name, status="ok", duration_seconds=elapsed)
        metrics.observe_tokens(int(response_payload["usage"]["completion_tokens"]))
        container.last_successful_inference = _utc_now()
    except asyncio.CancelledError:
        elapsed = time.perf_counter() - started
        metrics.observe_request(backend=backend_name, status="cancelled", duration_seconds=elapsed)
        await adapter.cancel(request_id)
        return
    except PersonaPlexInvalidRequestError as exc:
        elapsed = time.perf_counter() - started
        metrics.observe_request(backend=backend_name, status="invalid", duration_seconds=elapsed)
        yield _sse_data(_error_payload(message=str(exc), error_type="invalid_request_error", code="invalid_parameters"))
    except PersonaPlexTimeoutError as exc:
        elapsed = time.perf_counter() - started
        metrics.observe_request(backend=backend_name, status="timeout", duration_seconds=elapsed)
        yield _sse_data(_error_payload(message=str(exc), error_type="timeout_error", code="generation_timeout"))
    except PersonaPlexModelUnavailableError as exc:
        elapsed = time.perf_counter() - started
        metrics.observe_request(backend=backend_name, status="unavailable", duration_seconds=elapsed)
        yield _sse_data(_error_payload(message=str(exc), error_type="model_unavailable", code="backend_unavailable"))
    except Exception as exc:
        elapsed = time.perf_counter() - started
        metrics.observe_request(backend=backend_name, status="error", duration_seconds=elapsed)
        LOGGER.exception("stream_completion_failed")
        yield _sse_data(_error_payload(message=f"Internal server error: {exc}", error_type="internal_error", code="internal_error"))

def create_app(settings: LLMSettings | None = None) -> FastAPI:
    resolved = settings or LLMSettings()
    _configure_logging(resolved.log_level)

    state = AppState(settings=resolved, metrics=MetricsRegistry(), started_at=_utc_now())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state.cache = ResponseCache(redis_url=resolved.redis_url, prefix=resolved.response_cache_prefix, ttl_seconds=resolved.response_cache_ttl_seconds)
        state.rate_limiter = TokenBucketRateLimiter(redis_url=resolved.redis_url, prefix=resolved.rate_limit_prefix, requests_per_second=resolved.rate_limit_rps)
        await state.cache.connect()
        await state.rate_limiter.connect()

        async def _startup_model() -> None:
            state.adapter = await _create_adapter(resolved)

        state.startup_task = asyncio.create_task(_startup_model(), name="voiceforge-llm-startup")
        try:
            yield
        finally:
            if state.startup_task is not None:
                try:
                    await state.startup_task
                except Exception:
                    pass
            if state.adapter is not None:
                await state.adapter.close()
                state.adapter = None
            if state.cache is not None:
                await state.cache.close()
            if state.rate_limiter is not None:
                await state.rate_limiter.close()

    app = FastAPI(
        title="VoiceForge Model LLM",
        version="0.2.0",
        description="PersonaPlex vLLM OpenAI-compatible chat service with SSE streaming",
        lifespan=lifespan,
    )
    app.state.container = state

    cors_origins = _as_list(resolved.cors_allow_origins)
    if not cors_origins:
        cors_origins = ["*"]
    app.add_middleware(CORSMiddleware, allow_origins=cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        started = time.perf_counter()
        payload_preview: dict[str, Any] | None = None
        if request.method.upper() == "POST" and request.url.path == "/v1/chat/completions":
            try:
                raw_body = await request.body()
                if raw_body:
                    parsed = json.loads(raw_body.decode("utf-8"))
                    if isinstance(parsed, dict):
                        payload_preview = _chat_payload_log_preview(parsed)
            except Exception:
                payload_preview = None

        response = await call_next(request)
        elapsed = time.perf_counter() - started
        if payload_preview is not None:
            LOGGER.info(
                "request method=%s path=%s status=%s duration=%.4f payload=%s",
                request.method,
                request.url.path,
                response.status_code,
                elapsed,
                json.dumps(payload_preview, ensure_ascii=True),
            )
        else:
            LOGGER.info(
                "request method=%s path=%s status=%s duration=%.4f",
                request.method,
                request.url.path,
                response.status_code,
                elapsed,
            )
        return response

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready(request: Request) -> dict[str, Any]:
        container: AppState = request.app.state.container
        startup_task = container.startup_task
        if startup_task is not None and not startup_task.done():
            return {"status": "loading", "backend": container.settings.backend, "model_loaded": False, "queue_depth": 0}

        if startup_task is not None and startup_task.done() and startup_task.exception() is not None:
            return {
                "status": "error",
                "backend": container.settings.backend,
                "model_loaded": False,
                "queue_depth": 0,
                "error": str(startup_task.exception()),
            }

        adapter = container.adapter
        if adapter is None:
            return {"status": "loading", "backend": container.settings.backend, "model_loaded": False, "queue_depth": 0}

        details = await adapter.health()
        details["backend"] = getattr(adapter, "backend_name", container.settings.backend)
        details["last_successful_inference"] = (
            container.last_successful_inference.isoformat() if container.last_successful_inference else None
        )
        details["uptime_seconds"] = int((_utc_now() - container.started_at).total_seconds())
        return details

    @app.get("/metrics", response_class=PlainTextResponse)
    async def metrics(request: Request) -> str:
        container: AppState = request.app.state.container
        adapter = container.adapter
        if adapter is not None:
            try:
                adapter_metrics = adapter.get_metrics()
                container.metrics.set_gpu_memory(int(adapter_metrics.get("gpu_memory_used_bytes", 0) or 0))
            except Exception:
                pass
        return container.metrics.render_prometheus()

    @app.get("/v1/models")
    async def list_models(request: Request) -> dict[str, Any]:
        container: AppState = request.app.state.container
        return {"object": "list", "data": [{"id": container.settings.model_id, "object": "model", "owned_by": "voiceforge"}]}

    @app.get("/admin/queue")
    async def admin_queue(request: Request, x_admin_token: str | None = Header(default=None, alias="X-Admin-Token")) -> dict[str, Any]:
        _require_admin(request, x_admin_token=x_admin_token)
        container: AppState = request.app.state.container
        adapter = container.adapter
        queue_depth = adapter.queue_depth() if adapter is not None else 0
        return {"backend": container.settings.backend, "queue_depth": queue_depth, "loading": bool(container.startup_task and not container.startup_task.done())}

    @app.post("/admin/reload_model")
    async def admin_reload_model(request: Request, x_admin_token: str | None = Header(default=None, alias="X-Admin-Token")) -> dict[str, Any]:
        _require_admin(request, x_admin_token=x_admin_token)
        container: AppState = request.app.state.container
        if container.adapter is not None:
            await container.adapter.close()
            container.adapter = None
        container.startup_task = asyncio.create_task(_create_adapter(container.settings), name="voiceforge-llm-reload")
        container.adapter = await container.startup_task
        return {"ok": True, "backend": container.settings.backend, "model": container.settings.model_id}

    @app.post("/v1/chat/completions")
    async def chat_completions(
        payload: ChatCompletionRequest,
        request: Request,
        x_priority: str | None = Header(default=None, alias="X-Priority"),
        x_request_id: str | None = Header(default=None, alias="X-Request-Id"),
    ):
        container: AppState = request.app.state.container
        startup_task = container.startup_task

        if startup_task is not None and not startup_task.done():
            return _openai_error_response(status_code=503, message="Model is still loading", error_type="model_unavailable", code="loading")

        if startup_task is not None and startup_task.done() and startup_task.exception() is not None:
            return _openai_error_response(status_code=503, message=f"Model failed to load: {startup_task.exception()}", error_type="model_unavailable", code="startup_failed")

        adapter = container.adapter
        if adapter is None:
            return _openai_error_response(status_code=503, message="Model backend is unavailable", error_type="model_unavailable", code="backend_unavailable")

        requested_model = (payload.model or container.settings.model_id).strip()
        if requested_model != container.settings.model_id:
            return _openai_error_response(status_code=400, message=f"Model '{requested_model}' is not served by this service", error_type="invalid_request_error", code="model_mismatch")

        if container.rate_limiter is not None:
            identity = _build_rate_limit_identity(request)
            allowed, retry_after = await container.rate_limiter.allow(identity)
            if not allowed:
                return _openai_error_response(
                    status_code=429,
                    message="Rate limit exceeded",
                    error_type="rate_limit_error",
                    code="rate_limited",
                    headers={"Retry-After": f"{retry_after:.2f}"},
                )

        priority = _priority_from_header(x_priority)
        request_id = payload.request_id.strip() if payload.request_id and payload.request_id.strip() else (x_request_id.strip() if x_request_id and x_request_id.strip() else str(uuid.uuid4()))

        if container.cache is not None:
            cached = await container.cache.get(request_id)
            if cached is not None:
                if payload.stream:
                    return StreamingResponse(_stream_cached_completion(cached_payload=cached, model=container.settings.model_id), media_type="text/event-stream")
                return JSONResponse(status_code=200, content=cached)

        completion_id = f"chatcmpl-{uuid.uuid4().hex}"
        created = int(time.time())
        started = time.perf_counter()
        tracer = trace.get_tracer(__name__) if trace is not None else None
        otel_context = _extract_trace_context(request.headers)

        if payload.stream:
            return StreamingResponse(
                _stream_live_completion(
                    adapter=adapter,
                    request=request,
                    request_id=request_id,
                    completion_id=completion_id,
                    created=created,
                    payload=payload,
                    model_id=container.settings.model_id,
                    priority=priority,
                    cache=container.cache,
                    metrics=container.metrics,
                    backend_name=getattr(adapter, "backend_name", container.settings.backend),
                    container=container,
                    tracer=tracer,
                    otel_context=otel_context,
                ),
                media_type="text/event-stream",
            )

        try:
            if tracer is not None:
                span_kwargs: dict[str, Any] = {}
                if otel_context is not None:
                    span_kwargs["context"] = otel_context
                with tracer.start_as_current_span("llm.chat_completion", **span_kwargs):
                    result = await adapter.generate(
                        messages=[item.model_dump() for item in payload.messages],
                        request_id=request_id,
                        temperature=payload.temperature,
                        top_p=payload.top_p,
                        top_k=payload.top_k,
                        max_tokens=payload.max_tokens,
                        presence_penalty=payload.presence_penalty,
                        frequency_penalty=payload.frequency_penalty,
                        stop=payload.stop,
                        priority=priority,
                        timeout_seconds=container.settings.timeout_seconds,
                    )
            else:
                result = await adapter.generate(
                    messages=[item.model_dump() for item in payload.messages],
                    request_id=request_id,
                    temperature=payload.temperature,
                    top_p=payload.top_p,
                    top_k=payload.top_k,
                    max_tokens=payload.max_tokens,
                    presence_penalty=payload.presence_penalty,
                    frequency_penalty=payload.frequency_penalty,
                    stop=payload.stop,
                    priority=priority,
                    timeout_seconds=container.settings.timeout_seconds,
                )

            response_payload = _completion_response_payload(
                CompletionEnvelope(
                    completion_id=completion_id,
                    created=created,
                    model=container.settings.model_id,
                    text=result.text,
                    prompt_tokens=int(result.prompt_tokens),
                    completion_tokens=int(result.completion_tokens),
                    finish_reason=str(result.finish_reason or "stop"),
                )
            )
            if container.cache is not None:
                await container.cache.set(request_id, response_payload)

            elapsed = time.perf_counter() - started
            backend_name = getattr(adapter, "backend_name", container.settings.backend)
            container.metrics.observe_request(backend=backend_name, status="ok", duration_seconds=elapsed)
            container.metrics.observe_tokens(int(response_payload["usage"]["completion_tokens"]))
            container.last_successful_inference = _utc_now()
            return JSONResponse(status_code=200, content=response_payload)
        except PersonaPlexInvalidRequestError as exc:
            elapsed = time.perf_counter() - started
            container.metrics.observe_request(backend=getattr(adapter, "backend_name", container.settings.backend), status="invalid", duration_seconds=elapsed)
            return _openai_error_response(status_code=400, message=str(exc), error_type="invalid_request_error", code="invalid_parameters")
        except PersonaPlexTimeoutError as exc:
            elapsed = time.perf_counter() - started
            container.metrics.observe_request(backend=getattr(adapter, "backend_name", container.settings.backend), status="timeout", duration_seconds=elapsed)
            return _openai_error_response(status_code=503, message=str(exc), error_type="timeout_error", code="generation_timeout")
        except PersonaPlexModelUnavailableError as exc:
            elapsed = time.perf_counter() - started
            container.metrics.observe_request(backend=getattr(adapter, "backend_name", container.settings.backend), status="unavailable", duration_seconds=elapsed)
            return _openai_error_response(status_code=503, message=str(exc), error_type="model_unavailable", code="backend_unavailable")
        except PersonaPlexAdapterError as exc:
            elapsed = time.perf_counter() - started
            container.metrics.observe_request(backend=getattr(adapter, "backend_name", container.settings.backend), status="error", duration_seconds=elapsed)
            return _openai_error_response(status_code=500, message=str(exc), error_type="internal_error", code="generation_failed")
        except Exception as exc:
            LOGGER.exception("chat_completion_failed")
            elapsed = time.perf_counter() - started
            container.metrics.observe_request(backend=getattr(adapter, "backend_name", container.settings.backend), status="error", duration_seconds=elapsed)
            return _openai_error_response(status_code=500, message=f"Internal server error: {exc}", error_type="internal_error", code="internal_error")

    return app


app = create_app()
