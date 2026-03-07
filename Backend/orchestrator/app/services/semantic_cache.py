from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import re
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Any, Iterable, Protocol

from redis.asyncio import Redis


LOGGER = logging.getLogger("voiceforge.semantic_cache")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _normalize_query_text(value: str) -> str:
    collapsed = re.sub(r"\s+", " ", value.strip().lower())
    return collapsed


def _tokenize(value: str) -> list[str]:
    return [token for token in re.findall(r"[a-z0-9]+", value.lower()) if token]


def _normalize_vector(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(item * item for item in values))
    if norm <= 1e-12:
        return values
    return [item / norm for item in values]


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right:
        return 0.0
    length = min(len(left), len(right))
    if length <= 0:
        return 0.0
    score = 0.0
    for index in range(length):
        score += left[index] * right[index]
    return float(score)


def _hash_embedding(text: str, *, dimensions: int) -> list[float]:
    vector = [0.0 for _ in range(max(16, dimensions))]
    tokens = _tokenize(text)
    if not tokens:
        vector[0] = 1.0
        return vector

    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        for index in range(0, len(digest), 2):
            bucket = int.from_bytes(digest[index:index + 2], "big") % len(vector)
            sign = 1.0 if digest[index] % 2 == 0 else -1.0
            vector[bucket] += sign
    return _normalize_vector(vector)


class EmbeddingProvider(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


class HashEmbeddingProvider:
    def __init__(self, *, dimensions: int) -> None:
        self._dimensions = max(16, dimensions)
        self.name = f"hash:{self._dimensions}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [_hash_embedding(text, dimensions=self._dimensions) for text in texts]


class SentenceTransformerEmbeddingProvider:
    def __init__(self, *, model_name: str, fallback_dimensions: int) -> None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]
        except Exception as exc:  # pragma: no cover - runtime dependency
            raise RuntimeError(f"unable to import sentence-transformers: {exc}") from exc

        self._model = SentenceTransformer(model_name)
        self._fallback_dimensions = max(16, fallback_dimensions)
        self.name = f"sentence-transformers:{model_name}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        vectors = self._model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        raw = vectors.tolist() if hasattr(vectors, "tolist") else list(vectors)
        output: list[list[float]] = []
        for index, row in enumerate(raw):
            try:
                casted = [float(value) for value in row]
            except Exception:
                casted = _hash_embedding(texts[index], dimensions=self._fallback_dimensions)
            output.append(_normalize_vector(casted))
        return output


@dataclass(slots=True)
class SemanticCacheEntry:
    query_text: str
    response_text: str
    model_name: str
    context_fingerprint: str
    embedding: list[float]
    created_at: str
    last_accessed_at: str
    hit_count: int = 0
    metadata: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "query_text": self.query_text,
            "response_text": self.response_text,
            "model_name": self.model_name,
            "context_fingerprint": self.context_fingerprint,
            "embedding": self.embedding,
            "created_at": self.created_at,
            "last_accessed_at": self.last_accessed_at,
            "hit_count": self.hit_count,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> SemanticCacheEntry | None:
        try:
            query_text = str(payload["query_text"]).strip()
            response_text = str(payload["response_text"])
            model_name = str(payload["model_name"]).strip()
            context_fingerprint = str(payload["context_fingerprint"]).strip()
            embedding = [float(value) for value in payload["embedding"]]
            created_at = str(payload["created_at"])
            last_accessed_at = str(payload.get("last_accessed_at") or created_at)
            hit_count = int(payload.get("hit_count", 0))
            metadata_raw = payload.get("metadata", {})
            metadata = metadata_raw if isinstance(metadata_raw, dict) else {}
        except Exception:
            return None
        if not query_text or not model_name or not context_fingerprint or not embedding:
            return None
        return cls(
            query_text=query_text,
            response_text=response_text,
            model_name=model_name,
            context_fingerprint=context_fingerprint,
            embedding=embedding,
            created_at=created_at,
            last_accessed_at=last_accessed_at,
            hit_count=max(0, hit_count),
            metadata={str(key): str(value) for key, value in metadata.items()},
        )


@dataclass(frozen=True, slots=True)
class CacheLookupResult:
    response_text: str
    similarity: float
    scope: str
    context_fingerprint: str
    model_name: str


class SemanticCacheMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._lookups_total = 0
        self._hits_total = 0
        self._misses_total = 0
        self._writes_total = 0
        self._invalidations_total = 0
        self._warm_queries_total = 0
        self._lookup_latency_seconds_sum = 0.0
        self._lookup_latency_seconds_count = 0
        self._similarity_sum = 0.0
        self._latency_saved_ms_total = 0

    def observe_lookup(
        self,
        *,
        hit: bool,
        latency_seconds: float,
        similarity: float,
        latency_saved_ms: int = 0,
    ) -> None:
        with self._lock:
            self._lookups_total += 1
            if hit:
                self._hits_total += 1
            else:
                self._misses_total += 1
            self._lookup_latency_seconds_sum += max(0.0, latency_seconds)
            self._lookup_latency_seconds_count += 1
            self._similarity_sum += max(0.0, similarity)
            self._latency_saved_ms_total += max(0, latency_saved_ms)

    def observe_write(self, *, invalidated_entries: int) -> None:
        with self._lock:
            self._writes_total += 1
            self._invalidations_total += max(0, invalidated_entries)

    def observe_warm(self, *, count: int) -> None:
        with self._lock:
            self._warm_queries_total += max(0, count)

    def render_prometheus(
        self,
        *,
        enabled: bool,
        storage_backend: str,
        embedding_backend: str,
    ) -> str:
        with self._lock:
            lookups_total = self._lookups_total
            hits_total = self._hits_total
            misses_total = self._misses_total
            writes_total = self._writes_total
            invalidations_total = self._invalidations_total
            warm_queries_total = self._warm_queries_total
            lookup_latency_sum = self._lookup_latency_seconds_sum
            lookup_latency_count = self._lookup_latency_seconds_count
            similarity_sum = self._similarity_sum
            latency_saved_ms_total = self._latency_saved_ms_total

        enabled_flag = 1 if enabled else 0
        redis_flag = 1 if storage_backend == "redis" else 0
        lookups_nonzero = lookups_total if lookups_total > 0 else 1
        hit_rate = hits_total / lookups_nonzero
        average_similarity = similarity_sum / lookups_nonzero
        average_lookup_latency = lookup_latency_sum / (lookup_latency_count or 1)

        lines = [
            "# HELP voiceforge_semantic_cache_enabled 1 if semantic cache is enabled.",
            "# TYPE voiceforge_semantic_cache_enabled gauge",
            f"voiceforge_semantic_cache_enabled {enabled_flag}",
            "# HELP voiceforge_semantic_cache_storage_redis 1 if redis storage is active.",
            "# TYPE voiceforge_semantic_cache_storage_redis gauge",
            f"voiceforge_semantic_cache_storage_redis {redis_flag}",
            "# HELP voiceforge_semantic_cache_lookups_total Total semantic cache lookups.",
            "# TYPE voiceforge_semantic_cache_lookups_total counter",
            f"voiceforge_semantic_cache_lookups_total {lookups_total}",
            "# HELP voiceforge_semantic_cache_hits_total Total semantic cache hits.",
            "# TYPE voiceforge_semantic_cache_hits_total counter",
            f"voiceforge_semantic_cache_hits_total {hits_total}",
            "# HELP voiceforge_semantic_cache_misses_total Total semantic cache misses.",
            "# TYPE voiceforge_semantic_cache_misses_total counter",
            f"voiceforge_semantic_cache_misses_total {misses_total}",
            "# HELP voiceforge_semantic_cache_writes_total Total semantic cache writes.",
            "# TYPE voiceforge_semantic_cache_writes_total counter",
            f"voiceforge_semantic_cache_writes_total {writes_total}",
            "# HELP voiceforge_semantic_cache_invalidations_total Total cache entries invalidated for coherence.",
            "# TYPE voiceforge_semantic_cache_invalidations_total counter",
            f"voiceforge_semantic_cache_invalidations_total {invalidations_total}",
            "# HELP voiceforge_semantic_cache_warm_queries_total Total warmed semantic cache queries.",
            "# TYPE voiceforge_semantic_cache_warm_queries_total counter",
            f"voiceforge_semantic_cache_warm_queries_total {warm_queries_total}",
            "# HELP voiceforge_semantic_cache_lookup_latency_seconds_sum Sum of semantic lookup latency.",
            "# TYPE voiceforge_semantic_cache_lookup_latency_seconds_sum counter",
            f"voiceforge_semantic_cache_lookup_latency_seconds_sum {lookup_latency_sum:.9f}",
            "# HELP voiceforge_semantic_cache_lookup_latency_seconds_count Semantic lookup latency observations.",
            "# TYPE voiceforge_semantic_cache_lookup_latency_seconds_count counter",
            f"voiceforge_semantic_cache_lookup_latency_seconds_count {lookup_latency_count}",
            "# HELP voiceforge_semantic_cache_hit_rate Lookup hit rate.",
            "# TYPE voiceforge_semantic_cache_hit_rate gauge",
            f"voiceforge_semantic_cache_hit_rate {hit_rate:.9f}",
            "# HELP voiceforge_semantic_cache_average_similarity Average lookup similarity score.",
            "# TYPE voiceforge_semantic_cache_average_similarity gauge",
            f"voiceforge_semantic_cache_average_similarity {average_similarity:.9f}",
            "# HELP voiceforge_semantic_cache_average_lookup_latency_seconds Average lookup latency.",
            "# TYPE voiceforge_semantic_cache_average_lookup_latency_seconds gauge",
            f"voiceforge_semantic_cache_average_lookup_latency_seconds {average_lookup_latency:.9f}",
            "# HELP voiceforge_semantic_cache_latency_saved_ms_total Estimated latency saved by cache hits.",
            "# TYPE voiceforge_semantic_cache_latency_saved_ms_total counter",
            f"voiceforge_semantic_cache_latency_saved_ms_total {latency_saved_ms_total}",
            "# HELP voiceforge_semantic_cache_embedding_backend_info Semantic embedding backend metadata.",
            "# TYPE voiceforge_semantic_cache_embedding_backend_info gauge",
            f"voiceforge_semantic_cache_embedding_backend_info{{backend=\"{embedding_backend}\"}} 1",
        ]
        return "\n".join(lines) + "\n"


class SemanticCache:
    def __init__(
        self,
        *,
        enabled: bool,
        redis_url: str,
        redis_prefix: str,
        ttl_seconds: int,
        similarity_threshold: float,
        max_entries_per_scope: int,
        use_sentence_transformers: bool,
        embedding_model_name: str,
        embedding_dimensions: int,
        default_latency_saved_ms: int,
    ) -> None:
        self._enabled = enabled
        self._redis_url = redis_url
        self._redis_prefix = redis_prefix.strip() or "voiceforge:semantic-cache"
        self._ttl_seconds = max(30, ttl_seconds)
        self._similarity_threshold = max(0.0, min(similarity_threshold, 1.0))
        self._max_entries_per_scope = max(1, max_entries_per_scope)
        self._default_latency_saved_ms = max(0, default_latency_saved_ms)
        self._use_sentence_transformers = use_sentence_transformers
        self._embedding_dimensions = max(16, embedding_dimensions)

        self._redis: Redis | None = None
        self._memory: dict[str, list[dict[str, Any]]] = {}
        self._memory_lock = asyncio.Lock()

        self._embedding_cache: dict[str, list[float]] = {}
        self._embedding_cache_lock = Lock()
        self._embedding_cache_max_entries = 4096

        self._metrics = SemanticCacheMetrics()
        self._embedding_provider = self._resolve_embedding_provider(
            model_name=embedding_model_name,
            dimensions=self._embedding_dimensions,
        )
        self._embedding_backend = self._embedding_provider.name

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def storage_backend(self) -> str:
        if self._redis is not None:
            return "redis"
        return "memory"

    @property
    def embedding_backend(self) -> str:
        return self._embedding_backend

    async def connect(self) -> None:
        if not self._enabled:
            return
        try:
            redis = Redis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=0.25,
                socket_timeout=0.25,
            )
            await asyncio.wait_for(redis.ping(), timeout=0.25)
            self._redis = redis
        except Exception as exc:
            self._redis = None
            LOGGER.warning("semantic_cache_redis_disabled reason=%s", exc)

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.close()
            self._redis = None

    async def readiness(self) -> tuple[bool, str]:
        if not self._enabled:
            return True, "disabled"
        if self._redis is None:
            return True, "memory_mode"
        try:
            await asyncio.wait_for(self._redis.ping(), timeout=0.25)
            return True, "redis_ready"
        except Exception:
            return False, "redis_unreachable"

    async def warm_queries(self, queries: Iterable[str]) -> int:
        warmed = 0
        for query in queries:
            normalized = _normalize_query_text(query)
            if not normalized:
                continue
            await self._embed_text(normalized)
            warmed += 1
        if warmed:
            self._metrics.observe_warm(count=warmed)
        return warmed

    async def lookup(
        self,
        *,
        query_text: str,
        scope: str,
        model_name: str,
        context_fingerprint: str,
        estimated_latency_saved_ms: int | None = None,
    ) -> CacheLookupResult | None:
        if not self._enabled:
            return None

        normalized_query = _normalize_query_text(query_text)
        normalized_scope = scope.strip().lower()
        normalized_model = model_name.strip()
        normalized_fingerprint = context_fingerprint.strip()
        if not normalized_query or not normalized_scope or not normalized_model or not normalized_fingerprint:
            return None

        started = time.perf_counter()
        query_embedding = await self._embed_text(normalized_query)
        entries = await self._load_scope_entries(scope=normalized_scope)

        best_index = -1
        best_similarity = -1.0
        for index, candidate in enumerate(entries):
            if candidate.model_name != normalized_model:
                continue
            if candidate.context_fingerprint != normalized_fingerprint:
                continue
            similarity = _cosine_similarity(query_embedding, candidate.embedding)
            if similarity > best_similarity:
                best_similarity = similarity
                best_index = index

        if best_index >= 0 and best_similarity >= self._similarity_threshold:
            selected = entries[best_index]
            selected.last_accessed_at = _utc_now_iso()
            selected.hit_count += 1
            await self._store_scope_entries(scope=normalized_scope, entries=entries)
            latency_saved = (
                self._default_latency_saved_ms
                if estimated_latency_saved_ms is None
                else max(0, estimated_latency_saved_ms)
            )
            self._metrics.observe_lookup(
                hit=True,
                latency_seconds=time.perf_counter() - started,
                similarity=best_similarity,
                latency_saved_ms=latency_saved,
            )
            return CacheLookupResult(
                response_text=selected.response_text,
                similarity=best_similarity,
                scope=normalized_scope,
                context_fingerprint=normalized_fingerprint,
                model_name=normalized_model,
            )

        self._metrics.observe_lookup(
            hit=False,
            latency_seconds=time.perf_counter() - started,
            similarity=max(0.0, best_similarity),
            latency_saved_ms=0,
        )
        return None

    async def store(
        self,
        *,
        query_text: str,
        response_text: str,
        scope: str,
        model_name: str,
        context_fingerprint: str,
        metadata: dict[str, str] | None = None,
    ) -> None:
        if not self._enabled:
            return

        normalized_query = _normalize_query_text(query_text)
        normalized_scope = scope.strip().lower()
        normalized_model = model_name.strip()
        normalized_fingerprint = context_fingerprint.strip()
        cleaned_response = response_text.strip()
        if (
            not normalized_query
            or not normalized_scope
            or not normalized_model
            or not normalized_fingerprint
            or not cleaned_response
        ):
            return

        query_embedding = await self._embed_text(normalized_query)
        now = _utc_now_iso()
        entry = SemanticCacheEntry(
            query_text=normalized_query,
            response_text=cleaned_response,
            model_name=normalized_model,
            context_fingerprint=normalized_fingerprint,
            embedding=query_embedding,
            created_at=now,
            last_accessed_at=now,
            hit_count=0,
            metadata=metadata or {},
        )

        existing = await self._load_scope_entries(scope=normalized_scope)
        next_entries: list[SemanticCacheEntry] = [entry]
        invalidated_entries = 0
        for candidate in existing:
            if candidate.model_name == normalized_model and candidate.context_fingerprint != normalized_fingerprint:
                invalidated_entries += 1
                continue
            if (
                candidate.model_name == normalized_model
                and candidate.context_fingerprint == normalized_fingerprint
                and candidate.query_text == normalized_query
            ):
                continue
            next_entries.append(candidate)

        next_entries = next_entries[: self._max_entries_per_scope]
        await self._store_scope_entries(scope=normalized_scope, entries=next_entries)
        self._metrics.observe_write(invalidated_entries=invalidated_entries)

    def render_prometheus_metrics(self) -> str:
        return self._metrics.render_prometheus(
            enabled=self._enabled,
            storage_backend=self.storage_backend,
            embedding_backend=self._embedding_backend,
        )

    @staticmethod
    def build_scope(*, org_id: str | None, owner: str | None) -> str:
        normalized_org = (org_id or "public").strip().lower() or "public"
        normalized_owner = (owner or "anonymous").strip().lower() or "anonymous"
        return f"{normalized_org}:{normalized_owner}"

    @staticmethod
    def build_context_fingerprint(
        *,
        turns: list[dict[str, Any]],
        model_name: str,
        window_turns: int = 6,
    ) -> str:
        clipped: list[str] = [f"model:{model_name.strip()}"]
        for turn in turns[-max(1, window_turns):]:
            role = str(turn.get("role", "")).strip().lower()
            text = str(turn.get("text", "")).strip()
            clipped.append(f"{role}:{text[:400]}")
        payload = "\n".join(clipped)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _resolve_embedding_provider(self, *, model_name: str, dimensions: int) -> EmbeddingProvider:
        if not self._enabled or not self._use_sentence_transformers:
            return HashEmbeddingProvider(dimensions=dimensions)

        try:
            provider = SentenceTransformerEmbeddingProvider(
                model_name=model_name,
                fallback_dimensions=dimensions,
            )
            return provider
        except Exception as exc:
            LOGGER.warning("semantic_cache_embedding_fallback reason=%s", exc)
            return HashEmbeddingProvider(dimensions=dimensions)

    async def _embed_text(self, text: str) -> list[float]:
        with self._embedding_cache_lock:
            cached = self._embedding_cache.get(text)
            if cached is not None:
                return list(cached)

        try:
            embedded = await asyncio.to_thread(self._embedding_provider.embed, [text])
        except Exception:
            embedded = [[value for value in _hash_embedding(text, dimensions=self._embedding_dimensions)]]
        vector = embedded[0] if embedded else _hash_embedding(text, dimensions=self._embedding_dimensions)
        normalized = _normalize_vector([float(value) for value in vector])

        with self._embedding_cache_lock:
            self._embedding_cache[text] = normalized
            if len(self._embedding_cache) > self._embedding_cache_max_entries:
                first_key = next(iter(self._embedding_cache))
                self._embedding_cache.pop(first_key, None)
        return list(normalized)

    def _redis_key(self, scope: str) -> str:
        return f"{self._redis_prefix}:{scope}"

    async def _load_scope_entries(self, *, scope: str) -> list[SemanticCacheEntry]:
        key = self._redis_key(scope)
        if self._redis is not None:
            try:
                raw = await self._redis.get(key)
                if raw:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        output: list[SemanticCacheEntry] = []
                        for item in parsed:
                            if not isinstance(item, dict):
                                continue
                            entry = SemanticCacheEntry.from_dict(item)
                            if entry is not None:
                                output.append(entry)
                        if output:
                            return output[: self._max_entries_per_scope]
            except Exception:
                pass

        async with self._memory_lock:
            snapshot = self._memory.get(key, [])
            output: list[SemanticCacheEntry] = []
            for item in snapshot:
                entry = SemanticCacheEntry.from_dict(item)
                if entry is not None:
                    output.append(entry)
            return output[: self._max_entries_per_scope]

    async def _store_scope_entries(self, *, scope: str, entries: list[SemanticCacheEntry]) -> None:
        key = self._redis_key(scope)
        payload = [entry.as_dict() for entry in entries[: self._max_entries_per_scope]]

        if self._redis is not None:
            try:
                await self._redis.set(
                    key,
                    json.dumps(payload),
                    ex=self._ttl_seconds,
                )
            except Exception:
                pass

        async with self._memory_lock:
            self._memory[key] = json.loads(json.dumps(payload))
