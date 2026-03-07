from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache

import redis  # noqa: F401 - compatibility for legacy test patch targets
from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


@dataclass(frozen=True, slots=True)
class APIKeyPolicy:
    scopes: frozenset[str]
    kid: str | None = None
    expires_at: datetime | None = None
    revoked: bool = False


class Settings(BaseSettings):
    app_name: str = "VoiceForge Orchestrator"
    environment: str = "development"
    log_level: str = "INFO"
    api_prefix: str = "/v1"

    redis_url: str = "redis://localhost:6379/0"
    redis_host: str = "localhost"
    redis_port: int = Field(default=6379, ge=1, le=65535)
    redis_tls_enabled: bool = False
    redis_tls_cert_path: str | None = None
    redis_tls_key_path: str | None = None
    redis_tls_ca_cert_path: str | None = None
    redis_use_ssl: bool = Field(
        default=False,
        description="Use TLS/SSL for Redis connections. Set to True when using Redis with TLS (e.g., rediss://host:6379)",
    )
    redis_ca_cert: str = Field(
        default="", description="Path to CA certificate file for Redis TLS verification"
    )
    postgres_dsn: str = (
        "postgresql+psycopg://voiceforge:voiceforge@localhost:5432/voiceforge"
    )
    qdrant_url: str = "http://localhost:6333"
    minio_endpoint: str = "http://localhost:9000"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("VOICEFORGE_DATABASE_URL", "DATABASE_URL"),
    )

    default_conversation_model: str = "personaplex-7b-v1"
    default_asr_model: str = "personaplex-7b-v1"
    default_tts_model: str = "personaplex-7b-v1"
    model_router_conversation_candidates: str = (
        "personaplex-7b-v1,personaplex-7b-lite,personaplex-7b-fallback"
    )
    model_router_prices: str = "personaplex-7b-v1=0.002,personaplex-7b-lite=0.0012,personaplex-7b-fallback=0.0008"
    model_router_cost_aware_enabled: bool = False
    model_router_ab_test_split: float = Field(default=0.1, ge=0.0, le=1.0)
    model_router_failover_latency_threshold_ms: int = Field(
        default=1800, ge=100, le=30000
    )
    model_router_failover_min_samples: int = Field(default=3, ge=1, le=1000)
    model_router_database_url: str = ""
    conversation_inference_mode: str = "mock"
    conversation_inference_base_url: str = ""
    conversation_inference_chat_path: str = "/v1/chat/completions"
    conversation_inference_health_path: str = "/v1/models"
    conversation_inference_api_key: str = ""
    conversation_inference_timeout_seconds: float = Field(
        default=30.0, ge=1.0, le=300.0
    )
    conversation_inference_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    conversation_inference_max_output_tokens: int = Field(default=512, ge=1, le=8192)
    conversation_inference_fallback_to_mock: bool = True
    personaplex_model_server_url: str = Field(
        default="",
        validation_alias=AliasChoices(
            "VOICEFORGE_PERSONAPLEX_MODEL_SERVER_URL",
            "PERSONAPLEX_MODEL_SERVER_URL",
        ),
    )
    personaplex_timeout: float = Field(
        default=30.0,
        ge=1.0,
        le=300.0,
        validation_alias=AliasChoices(
            "VOICEFORGE_PERSONAPLEX_TIMEOUT",
            "PERSONAPLEX_TIMEOUT",
        ),
    )
    personaplex_retry_attempts: int = Field(
        default=3,
        ge=0,
        le=10,
        validation_alias=AliasChoices(
            "VOICEFORGE_PERSONAPLEX_RETRY_ATTEMPTS",
            "PERSONAPLEX_RETRY_ATTEMPTS",
        ),
    )
    personaplex_enable_caching: bool = Field(
        default=False,
        validation_alias=AliasChoices(
            "VOICEFORGE_PERSONAPLEX_ENABLE_CACHING",
            "PERSONAPLEX_ENABLE_CACHING",
        ),
    )
    personaplex_backup_model_server_url: str = Field(
        default="",
        validation_alias=AliasChoices(
            "VOICEFORGE_PERSONAPLEX_BACKUP_MODEL_SERVER_URL",
            "PERSONAPLEX_BACKUP_MODEL_SERVER_URL",
        ),
    )
    personaplex_hedge_delay_seconds: float = Field(
        default=5.0,
        ge=0.0,
        le=60.0,
        validation_alias=AliasChoices(
            "VOICEFORGE_PERSONAPLEX_HEDGE_DELAY_SECONDS",
            "PERSONAPLEX_HEDGE_DELAY_SECONDS",
        ),
    )
    semantic_cache_enabled: bool = False
    semantic_cache_similarity_threshold: float = Field(default=0.9, ge=0.0, le=1.0)
    semantic_cache_ttl_seconds: int = Field(default=1800, ge=30, le=86400)
    semantic_cache_max_entries_per_scope: int = Field(default=256, ge=1, le=5000)
    semantic_cache_use_sentence_transformers: bool = False
    semantic_cache_embedding_model_name: str = "all-MiniLM-L6-v2"
    semantic_cache_embedding_dimensions: int = Field(default=384, ge=16, le=4096)
    semantic_cache_redis_prefix: str = "voiceforge:semantic-cache"
    semantic_cache_default_latency_saved_ms: int = Field(default=250, ge=0, le=60000)
    semantic_cache_warm_queries: str = ""

    # ─── TTS (Text-to-Speech) ───
    tts_enabled: bool = True
    tts_mode: str = "mock"  # "mock" | "api" | "local"
    tts_api_base_url: str = ""
    tts_api_key: str = ""
    tts_api_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    tts_default_sample_rate: int = Field(default=44100, ge=8000, le=192000)
    tts_max_text_length: int = Field(default=5000, ge=100, le=50000)

    session_ttl_seconds: int = Field(default=3600, ge=60)
    session_manager_enabled: bool = False
    session_manager_base_url: str = ""
    session_manager_timeout_seconds: float = Field(default=1.5, ge=0.1, le=30.0)
    session_manager_fail_open: bool = True
    session_manager_ttl_seconds: int = Field(default=86400, ge=60, le=7 * 24 * 3600)
    cors_allow_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    )
    api_keys: str = ""
    api_key_scopes: str = ""
    api_key_records: str = ""
    api_key_revoked: str = ""
    api_key_expires: str = ""
    auth_cache_ttl_seconds: int = Field(default=15, ge=1, le=3600)
    auth_redis_prefix: str = "voiceforge:auth"
    user_auth_enabled: bool = False
    user_auth_users: str = ""
    user_auth_token_ttl_seconds: int = Field(default=86400, ge=300, le=2592000)
    user_auth_refresh_token_ttl_seconds: int = Field(
        default=2592000, ge=300, le=7776000
    )
    user_auth_secret: str = "voiceforge-dev-user-auth-secret"
    user_auth_db_path: str = "artifacts/user-auth.db"
    user_auth_refresh_cookie_name: str = "voiceforge_refresh_token"
    user_auth_cookie_secure: bool = False
    rate_limit_enabled: bool = False
    rate_limit_requests: int = Field(default=120, ge=1, le=10000)
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_backend: str = "memory"
    rate_limit_redis_prefix: str = "voiceforge:rate-limit"
    rate_limit_per_api_key: bool = True
    analytics_enabled: bool = False
    analytics_base_url: str = ""
    analytics_timeout_seconds: float = Field(default=1.5, ge=0.1, le=10.0)
    analytics_fail_open: bool = True
    billing_enabled: bool = False
    billing_base_url: str = ""
    billing_timeout_seconds: float = Field(default=1.5, ge=0.1, le=15.0)
    billing_fail_open: bool = True
    translation_enabled: bool = False
    translation_base_url: str = ""
    translation_timeout_seconds: float = Field(default=2.0, ge=0.1, le=30.0)
    translation_fail_open: bool = True
    voice_cloning_enabled: bool = False
    voice_cloning_base_url: str = ""
    voice_cloning_timeout_seconds: float = Field(default=3.0, ge=0.1, le=60.0)
    voice_cloning_fail_open: bool = True
    organizations_enabled: bool = False
    organizations_db_url: str = ""
    sso_enabled: bool = False
    sso_oauth_issuer_url: str = ""
    sso_oauth_client_id: str = ""
    sso_oauth_client_secret: str = ""
    voice_enrollment_enabled: bool = False
    voice_profiles_enabled: bool = False
    voice_assets_backend: str = "sqlite"
    voice_assets_db_path: str = "artifacts/voice-assets.db"
    voice_assets_mongodb_url: str = "mongodb://localhost:27017"
    voice_assets_mongodb_database: str = "voiceforge"

    model_config = SettingsConfigDict(
        env_prefix="VOICEFORGE_",
        env_file=".env",
        extra="ignore",
        protected_namespaces=(),
    )

    @model_validator(mode="after")
    def validate_redis_tls_settings(self) -> "Settings":
        if self.redis_tls_enabled:
            if not self.redis_tls_cert_path or not self.redis_tls_key_path:
                raise ValueError(
                    "redis_tls_cert_path and redis_tls_key_path are required when redis_tls_enabled is true"
                )
            self.redis_use_ssl = True
            if self.redis_tls_ca_cert_path and not self.redis_ca_cert:
                self.redis_ca_cert = self.redis_tls_ca_cert_path
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


def parse_cors_origins(origins: str) -> list[str]:
    return [origin.strip() for origin in origins.split(",") if origin.strip()]


def parse_user_auth_users(user_auth_users: str) -> dict[str, str]:
    users: dict[str, str] = {}
    for item in user_auth_users.split(","):
        raw_item = item.strip()
        if not raw_item or ":" not in raw_item:
            continue

        email, password = raw_item.split(":", maxsplit=1)
        normalized_email = email.strip().lower()
        normalized_password = password.strip()
        if not normalized_email or not normalized_password:
            continue
        users[normalized_email] = normalized_password
    return users


def parse_api_keys(api_keys: str) -> set[str]:
    return {api_key.strip() for api_key in api_keys.split(",") if api_key.strip()}


def parse_csv_values(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_semantic_cache_warm_queries(value: str) -> list[str]:
    if not value.strip():
        return []
    normalized = value.replace("\n", ",").replace("|", ",")
    return [item.strip() for item in normalized.split(",") if item.strip()]


def parse_model_prices(raw_prices: str) -> dict[str, float]:
    prices: dict[str, float] = {}
    for item in raw_prices.split(","):
        raw_item = item.strip()
        if not raw_item or "=" not in raw_item:
            continue
        model_id, raw_price = raw_item.split("=", maxsplit=1)
        normalized_model_id = model_id.strip()
        normalized_price = raw_price.strip()
        if not normalized_model_id or not normalized_price:
            continue
        try:
            parsed_price = float(normalized_price)
        except ValueError:
            continue
        if parsed_price < 0:
            continue
        prices[normalized_model_id] = parsed_price
    return prices


def parse_api_key_scopes(api_key_scopes: str) -> dict[str, set[str]]:
    permissions: dict[str, set[str]] = {}
    for item in api_key_scopes.split(","):
        raw_item = item.strip()
        if not raw_item or "=" not in raw_item:
            continue

        api_key, raw_scopes = raw_item.split("=", maxsplit=1)
        key = api_key.strip()
        scopes = {
            scope.strip().lower() for scope in raw_scopes.split("|") if scope.strip()
        }
        if key and scopes:
            permissions[key] = scopes
    return permissions


def parse_api_key_records(api_key_records: str) -> dict[str, APIKeyPolicy]:
    policies: dict[str, APIKeyPolicy] = {}
    for item in api_key_records.split(","):
        raw_item = item.strip()
        if not raw_item:
            continue

        key_identifier, has_scopes, raw_scopes = raw_item.partition("=")
        scopes = (
            frozenset(
                scope.strip().lower()
                for scope in raw_scopes.split("|")
                if scope.strip()
            )
            if has_scopes
            else frozenset({"*"})
        )
        if not scopes:
            continue

        identifier = key_identifier.strip()
        kid: str | None = None
        api_key = identifier

        if ":" in identifier:
            parsed_kid, parsed_key = identifier.split(":", maxsplit=1)
            if parsed_kid.strip() and parsed_key.strip():
                kid = parsed_kid.strip()
                api_key = parsed_key.strip()

        if not api_key:
            continue

        policies[api_key] = APIKeyPolicy(scopes=scopes, kid=kid)

    return policies


def parse_api_key_revoked(api_key_revoked: str) -> set[str]:
    return {item.strip() for item in api_key_revoked.split(",") if item.strip()}


def parse_api_key_expires(api_key_expires: str) -> dict[str, datetime]:
    expirations: dict[str, datetime] = {}
    for item in api_key_expires.split(","):
        raw_item = item.strip()
        if not raw_item or "=" not in raw_item:
            continue

        identifier, raw_timestamp = raw_item.split("=", maxsplit=1)
        key = identifier.strip()
        timestamp_text = raw_timestamp.strip()
        if not key or not timestamp_text:
            continue

        normalized = timestamp_text.replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(normalized)
        except ValueError:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        else:
            parsed = parsed.astimezone(UTC)
        expirations[key] = parsed
    return expirations


def build_api_key_registry(
    api_keys: str,
    api_key_scopes: str,
    api_key_records: str,
    api_key_revoked: str,
    api_key_expires: str,
) -> dict[str, APIKeyPolicy]:
    policies = parse_api_key_records(api_key_records)
    scoped_policies = parse_api_key_scopes(api_key_scopes)
    revoked_entries = parse_api_key_revoked(api_key_revoked)
    expirations = parse_api_key_expires(api_key_expires)

    for api_key, scopes in scoped_policies.items():
        policies.setdefault(api_key, APIKeyPolicy(scopes=frozenset(scopes)))

    for api_key in parse_api_keys(api_keys):
        policies.setdefault(api_key, APIKeyPolicy(scopes=frozenset({"*"})))

    merged: dict[str, APIKeyPolicy] = {}
    for api_key, policy in policies.items():
        expiration = expirations.get(api_key)
        if policy.kid:
            expiration = expirations.get(policy.kid, expiration)

        is_revoked = api_key in revoked_entries
        if policy.kid:
            is_revoked = is_revoked or policy.kid in revoked_entries

        merged[api_key] = APIKeyPolicy(
            scopes=policy.scopes,
            kid=policy.kid,
            expires_at=expiration,
            revoked=is_revoked,
        )

    return merged


def build_api_key_permissions(
    api_keys: str, api_key_scopes: str
) -> dict[str, set[str]]:
    permissions: dict[str, set[str]] = {}
    for api_key, policy in build_api_key_registry(
        api_keys, api_key_scopes, "", "", ""
    ).items():
        permissions[api_key] = set(policy.scopes)
    return permissions


def create_redis_client(
    redis_url: str,
    use_ssl: bool = False,
    ca_cert: str = "",
) -> "Redis":
    """Create a Redis client with optional TLS support.

    Args:
        redis_url: Redis connection URL (use rediss:// for TLS)
        use_ssl: Enable TLS/SSL (overrides URL scheme detection)
        ca_cert: Path to CA certificate file for verification

    Returns:
        Configured Redis client
    """
    from redis.asyncio import Redis

    import ssl

    ssl_context = None

    if use_ssl or redis_url.startswith("rediss://"):
        ssl_context = ssl.create_default_context()
        if ca_cert:
            ssl_context.load_verify_locations(ca_cert)
        else:
            ssl_context.check_hostname = True
            ssl_context.verify_mode = ssl.CERT_REQUIRED

    kwargs: dict = {}
    if ssl_context is not None:
        kwargs["ssl"] = ssl_context

    return Redis.from_url(redis_url, **kwargs)
