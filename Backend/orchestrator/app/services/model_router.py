from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Literal

try:
    import psycopg
except Exception:  # pragma: no cover - runtime dependency optional
    psycopg = None


SwitchingStrategy = Literal["immediate", "gradual", "next_turn", "ab_test"]


SUPPORTED_MODELS: dict[str, list[str]] = {
    "conversation": [
        "personaplex-7b-v1",
        "personaplex-7b-lite",
        "personaplex-7b-fallback",
    ],
    "asr": [
        "qwen3-asr-1.7b",
        "qwen3-asr-fallback",
        "personaplex-7b-v1",
    ],
    "tts": [
        "voxtral-mini-realtime",
        "voxtral-fallback",
        "personaplex-7b-v1",
    ],
}


@dataclass(slots=True)
class ModelSelection:
    conversation: str
    asr: str
    tts: str
    switching_strategy: SwitchingStrategy

    def as_dict(self) -> dict[str, str]:
        return {
            "conversation": self.conversation,
            "asr": self.asr,
            "tts": self.tts,
        }


@dataclass(slots=True)
class _HealthSample:
    successes: int = 0
    failures: int = 0
    latency_total_ms: int = 0
    latency_samples: int = 0
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def average_latency_ms(self) -> float:
        if self.latency_samples <= 0:
            return 0.0
        return self.latency_total_ms / self.latency_samples

    @property
    def failure_rate(self) -> float:
        total = self.successes + self.failures
        if total <= 0:
            return 0.0
        return self.failures / total


class ModelRouter:
    def __init__(
        self,
        default_models: dict[str, str],
        *,
        conversation_candidates: list[str] | None = None,
        model_prices: dict[str, float] | None = None,
        cost_aware_enabled: bool = False,
        ab_test_split: float = 0.1,
        failover_latency_threshold_ms: int = 2000,
        failover_min_samples: int = 3,
        database_url: str = "",
    ) -> None:
        self.default_models = default_models
        self._conversation_candidates = [
            item
            for item in (conversation_candidates or [default_models.get("conversation", "")])
            if item
        ]
        self._model_prices = model_prices or {}
        self._cost_aware_enabled = cost_aware_enabled
        self._ab_test_split = max(0.0, min(ab_test_split, 1.0))
        self._failover_latency_threshold_ms = max(100, failover_latency_threshold_ms)
        self._failover_min_samples = max(1, failover_min_samples)
        self._database_url = database_url.strip()

        self._health: dict[str, _HealthSample] = {}
        self._health_lock = Lock()

        self._memory_preferences: dict[tuple[str, str], str] = {}
        self._prefs_lock = Lock()

        self._postgres_connection = None
        self._sqlite_connection: sqlite3.Connection | None = None
        self._storage_backend = "memory"

    @property
    def storage_backend(self) -> str:
        return self._storage_backend

    def connect(self) -> None:
        if not self._database_url:
            return

        normalized_url = self._database_url
        if normalized_url.startswith("postgresql+psycopg://"):
            normalized_url = normalized_url.replace("postgresql+psycopg://", "postgresql://", 1)

        if normalized_url.startswith("postgresql://") or normalized_url.startswith("postgres://"):
            if psycopg is None:
                return
            connection = psycopg.connect(normalized_url)
            connection.autocommit = True
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS user_model_preferences (
                        user_id TEXT NOT NULL,
                        workload TEXT NOT NULL,
                        model_id TEXT NOT NULL,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (user_id, workload)
                    )
                    """
                )
            self._postgres_connection = connection
            self._storage_backend = "postgres"
            return

        sqlite_path = normalized_url
        if normalized_url.startswith("sqlite:///"):
            sqlite_path = normalized_url.replace("sqlite:///", "", 1)
        connection = sqlite3.connect(sqlite_path, check_same_thread=False)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS user_model_preferences (
                user_id TEXT NOT NULL,
                workload TEXT NOT NULL,
                model_id TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, workload)
            )
            """
        )
        connection.commit()
        self._sqlite_connection = connection
        self._storage_backend = "sqlite"

    def close(self) -> None:
        if self._postgres_connection is not None:
            self._postgres_connection.close()
            self._postgres_connection = None
        if self._sqlite_connection is not None:
            self._sqlite_connection.close()
            self._sqlite_connection = None
        self._storage_backend = "memory"

    def set_user_preference(self, *, user_id: str, workload: str, model_id: str) -> None:
        normalized_user_id = user_id.strip().lower()
        normalized_workload = workload.strip().lower()
        normalized_model_id = model_id.strip()
        if not normalized_user_id or not normalized_workload or not normalized_model_id:
            return

        if normalized_model_id not in SUPPORTED_MODELS.get(normalized_workload, []):
            return

        if self._postgres_connection is not None:
            with self._postgres_connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO user_model_preferences (user_id, workload, model_id, updated_at)
                    VALUES (%s, %s, %s, NOW())
                    ON CONFLICT (user_id, workload)
                    DO UPDATE SET model_id = EXCLUDED.model_id, updated_at = NOW()
                    """,
                    (normalized_user_id, normalized_workload, normalized_model_id),
                )
            return

        if self._sqlite_connection is not None:
            self._sqlite_connection.execute(
                """
                INSERT OR REPLACE INTO user_model_preferences (user_id, workload, model_id, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (normalized_user_id, normalized_workload, normalized_model_id, datetime.now(UTC).isoformat()),
            )
            self._sqlite_connection.commit()
            return

        with self._prefs_lock:
            self._memory_preferences[(normalized_user_id, normalized_workload)] = normalized_model_id

    def get_user_preference(self, *, user_id: str, workload: str) -> str | None:
        normalized_user_id = user_id.strip().lower()
        normalized_workload = workload.strip().lower()
        if not normalized_user_id or not normalized_workload:
            return None

        if self._postgres_connection is not None:
            with self._postgres_connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT model_id
                    FROM user_model_preferences
                    WHERE user_id = %s AND workload = %s
                    """,
                    (normalized_user_id, normalized_workload),
                )
                row = cursor.fetchone()
            if row is None:
                return None
            model_id = str(row[0]).strip()
            return model_id or None

        if self._sqlite_connection is not None:
            row = self._sqlite_connection.execute(
                """
                SELECT model_id
                FROM user_model_preferences
                WHERE user_id = ? AND workload = ?
                """,
                (normalized_user_id, normalized_workload),
            ).fetchone()
            if row is None:
                return None
            model_id = str(row[0]).strip()
            return model_id or None

        with self._prefs_lock:
            return self._memory_preferences.get((normalized_user_id, normalized_workload))

    def record_inference_result(
        self,
        *,
        workload: str,
        model_id: str,
        latency_ms: int,
        success: bool,
    ) -> None:
        key = f"{workload}:{model_id}"
        with self._health_lock:
            sample = self._health.get(key)
            if sample is None:
                sample = _HealthSample()
                self._health[key] = sample
            if success:
                sample.successes += 1
                sample.latency_total_ms += max(0, latency_ms)
                sample.latency_samples += 1
            else:
                sample.failures += 1
            sample.updated_at = datetime.now(UTC)

    def select_models(
        self,
        preferred_models: dict[str, str] | None = None,
        switching_strategy: SwitchingStrategy = "gradual",
        *,
        user_id: str | None = None,
    ) -> ModelSelection:
        preferred_models = preferred_models or {}

        conversation_model = self._resolve_conversation_model(
            preferred_models=preferred_models,
            switching_strategy=switching_strategy,
            user_id=user_id,
        )

        asr_model = self._resolve_workload_model(
            workload="asr",
            preferred_models=preferred_models,
            user_id=user_id,
        )
        tts_model = self._resolve_workload_model(
            workload="tts",
            preferred_models=preferred_models,
            user_id=user_id,
        )

        return ModelSelection(
            conversation=conversation_model,
            asr=asr_model,
            tts=tts_model,
            switching_strategy=switching_strategy,
        )

    def _resolve_workload_model(
        self,
        *,
        workload: str,
        preferred_models: dict[str, str],
        user_id: str | None,
    ) -> str:
        supported = SUPPORTED_MODELS[workload]
        explicit = preferred_models.get(workload)
        if explicit and explicit in supported:
            return explicit

        if user_id:
            preferred = self.get_user_preference(user_id=user_id, workload=workload)
            if preferred and preferred in supported:
                return preferred

        default = self.default_models.get(workload, supported[0])
        return default if default in supported else supported[0]

    def _resolve_conversation_model(
        self,
        *,
        preferred_models: dict[str, str],
        switching_strategy: SwitchingStrategy,
        user_id: str | None,
    ) -> str:
        supported = SUPPORTED_MODELS["conversation"]
        default = self.default_models.get("conversation", supported[0])
        default = default if default in supported else supported[0]

        explicit = preferred_models.get("conversation")
        if explicit and explicit in supported:
            return self._apply_failover_if_needed(explicit, candidates=supported)

        if user_id:
            preferred = self.get_user_preference(user_id=user_id, workload="conversation")
            if preferred and preferred in supported:
                return self._apply_failover_if_needed(preferred, candidates=supported)

        candidates = [model for model in self._conversation_candidates if model in supported]
        if not candidates:
            candidates = [default]
        if default not in candidates:
            candidates.insert(0, default)

        if switching_strategy == "ab_test" and len(candidates) > 1:
            route_key = user_id or datetime.now(UTC).isoformat()
            hashed = hashlib.sha256(route_key.encode("utf-8")).hexdigest()
            bucket = int(hashed[:8], 16) / 0xFFFFFFFF
            selected = candidates[1] if bucket < self._ab_test_split else candidates[0]
            return self._apply_failover_if_needed(selected, candidates=candidates)

        if self._cost_aware_enabled:
            healthy = [model for model in candidates if self._is_model_healthy("conversation", model)]
            if not healthy:
                healthy = candidates
            selected = min(
                healthy,
                key=lambda model: (
                    self._model_cost(model),
                    self._model_latency("conversation", model),
                ),
            )
            return self._apply_failover_if_needed(selected, candidates=candidates)

        return self._apply_failover_if_needed(default, candidates=candidates)

    def _apply_failover_if_needed(self, selected: str, *, candidates: list[str]) -> str:
        if self._is_model_healthy("conversation", selected):
            return selected

        ordered = sorted(
            candidates,
            key=lambda model: (
                0 if self._is_model_healthy("conversation", model) else 1,
                self._model_latency("conversation", model),
                self._model_cost(model),
            ),
        )
        return ordered[0] if ordered else selected

    def _model_cost(self, model_id: str) -> float:
        return float(self._model_prices.get(model_id, 1.0))

    def _model_latency(self, workload: str, model_id: str) -> float:
        key = f"{workload}:{model_id}"
        with self._health_lock:
            sample = self._health.get(key)
            if sample is None or sample.latency_samples <= 0:
                return 0.0
            return sample.average_latency_ms

    def _is_model_healthy(self, workload: str, model_id: str) -> bool:
        key = f"{workload}:{model_id}"
        with self._health_lock:
            sample = self._health.get(key)
            if sample is None:
                return True
            if sample.failures >= 3 and sample.failure_rate >= 0.5:
                return False
            if sample.latency_samples >= self._failover_min_samples:
                if sample.average_latency_ms >= self._failover_latency_threshold_ms:
                    return False
            return True
