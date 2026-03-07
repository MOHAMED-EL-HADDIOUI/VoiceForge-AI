from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.middleware.correlation_id import CorrelationIdFilter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - [%(correlation_id)s] - %(message)s",
)
for handler in logging.root.handlers:
    handler.addFilter(CorrelationIdFilter())

from app.api.routes import (
    advanced_analytics,
    admin,
    analytics,
    conversations,
    health,
    invitations,
    streaming,
    translation,
    user_auth,
    voice_cloning,
    voice_enrollment,
    voice_profiles,
    webhooks,
)
from app.core.rate_limit import RateLimitMiddleware
from app.middleware.correlation_id import CorrelationIdMiddleware
from app.middleware.quota import QuotaMiddleware
from app.core.config import (
    Settings,
    build_api_key_registry,
    get_settings,
    parse_csv_values,
    parse_model_prices,
    parse_cors_origins,
    parse_semantic_cache_warm_queries,
    parse_user_auth_users,
)
from app.services.api_key_registry import APIKeyRegistry
from app.services.analytics_reporter import AnalyticsReporter
from app.services.advanced_analytics import AdvancedAnalyticsService
from app.services.billing_client import BillingClient
from app.services.conversation_inference import ConversationInferenceService
from app.services.model_router import ModelRouter
from app.services.organization_service import OrganizationService
from app.services.semantic_cache import SemanticCache
from app.services.session_manager_client import SessionManagerClient
from app.services.sso import SSOService
from app.services.translation_client import TranslationClient
from app.services.session_store import SessionStore
from app.services.user_auth import UserAuthService
from app.services.tts_service import TTSConfig, TTSService
from app.services.voice_cloning_client import VoiceCloningClient
from app.services.voice_assets import VoiceAssetStore
from app.services.voice_assets_mongo import MongoVoiceAssetStore
from app.services.webhook_manager import WebhookManager


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    cors_origins = parse_cors_origins(settings.cors_allow_origins)
    if (
        settings.environment.lower() in {"production", "staging"}
        and "*" in cors_origins
    ):
        raise ValueError("Wildcard CORS origin is not allowed outside development")
    if (
        settings.user_auth_enabled
        and settings.environment.lower() != "development"
        and settings.user_auth_secret == "voiceforge-dev-user-auth-secret"
    ):
        raise ValueError(
            "Set VOICEFORGE_USER_AUTH_SECRET for non-development environments"
        )
    if (
        settings.session_manager_enabled
        and not settings.session_manager_base_url.strip()
    ):
        raise ValueError(
            "Set VOICEFORGE_SESSION_MANAGER_BASE_URL when VOICEFORGE_SESSION_MANAGER_ENABLED=true"
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.model_router = ModelRouter(
            default_models={
                "conversation": settings.default_conversation_model,
                "asr": settings.default_conversation_model,
                "tts": settings.default_conversation_model,
            },
            conversation_candidates=parse_csv_values(
                settings.model_router_conversation_candidates
            ),
            model_prices=parse_model_prices(settings.model_router_prices),
            cost_aware_enabled=settings.model_router_cost_aware_enabled,
            ab_test_split=settings.model_router_ab_test_split,
            failover_latency_threshold_ms=settings.model_router_failover_latency_threshold_ms,
            failover_min_samples=settings.model_router_failover_min_samples,
            database_url=settings.model_router_database_url or settings.database_url,
        )
        app.state.conversation_inference = ConversationInferenceService(
            mode=settings.conversation_inference_mode,
            base_url=settings.conversation_inference_base_url,
            chat_path=settings.conversation_inference_chat_path,
            health_path=settings.conversation_inference_health_path,
            api_key=settings.conversation_inference_api_key,
            timeout_seconds=settings.conversation_inference_timeout_seconds,
            temperature=settings.conversation_inference_temperature,
            max_output_tokens=settings.conversation_inference_max_output_tokens,
            fallback_to_mock=settings.conversation_inference_fallback_to_mock,
            personaplex_model_server_url=settings.personaplex_model_server_url,
            personaplex_timeout=settings.personaplex_timeout,
            personaplex_retry_attempts=settings.personaplex_retry_attempts,
            personaplex_enable_caching=settings.personaplex_enable_caching,
            personaplex_backup_model_server_url=settings.personaplex_backup_model_server_url,
            personaplex_hedge_delay_seconds=settings.personaplex_hedge_delay_seconds,
            redis_url=settings.redis_url,
        )
        app.state.local_session_store = SessionStore(
            redis_url=settings.redis_url,
            ttl_seconds=settings.session_ttl_seconds,
        )
        if settings.session_manager_enabled:
            app.state.session_store = SessionManagerClient(
                base_url=settings.session_manager_base_url,
                timeout_seconds=settings.session_manager_timeout_seconds,
                fail_open=settings.session_manager_fail_open,
                fallback_store=(
                    app.state.local_session_store
                    if settings.session_manager_fail_open
                    else None
                ),
            )
        else:
            app.state.session_store = app.state.local_session_store
        app.state.semantic_cache = SemanticCache(
            enabled=settings.semantic_cache_enabled,
            redis_url=settings.redis_url,
            redis_prefix=settings.semantic_cache_redis_prefix,
            ttl_seconds=settings.semantic_cache_ttl_seconds,
            similarity_threshold=settings.semantic_cache_similarity_threshold,
            max_entries_per_scope=settings.semantic_cache_max_entries_per_scope,
            use_sentence_transformers=settings.semantic_cache_use_sentence_transformers,
            embedding_model_name=settings.semantic_cache_embedding_model_name,
            embedding_dimensions=settings.semantic_cache_embedding_dimensions,
            default_latency_saved_ms=settings.semantic_cache_default_latency_saved_ms,
        )
        app.state.api_key_registry = APIKeyRegistry(
            policies=build_api_key_registry(
                settings.api_keys,
                settings.api_key_scopes,
                settings.api_key_records,
                settings.api_key_revoked,
                settings.api_key_expires,
            ),
            redis_url=settings.redis_url,
            cache_ttl_seconds=settings.auth_cache_ttl_seconds,
            redis_prefix=settings.auth_redis_prefix,
        )
        app.state.api_key_permissions = app.state.api_key_registry.policies
        app.state.user_auth_enabled = settings.user_auth_enabled
        app.state.user_auth_service = UserAuthService(
            users=parse_user_auth_users(settings.user_auth_users),
            secret=settings.user_auth_secret,
            access_token_ttl_seconds=settings.user_auth_token_ttl_seconds,
            refresh_token_ttl_seconds=settings.user_auth_refresh_token_ttl_seconds,
            db_path=(settings.database_url or settings.user_auth_db_path),
        )
        app.state.tts_service = TTSService(
            config=TTSConfig(
                mode=settings.tts_mode,
                api_base_url=settings.tts_api_base_url,
                api_key=settings.tts_api_key,
                api_timeout_seconds=settings.tts_api_timeout_seconds,
                default_sample_rate=settings.tts_default_sample_rate,
                max_text_length=settings.tts_max_text_length,
            )
        )
        app.state.user_auth_refresh_cookie_name = settings.user_auth_refresh_cookie_name
        app.state.user_auth_cookie_secure = settings.user_auth_cookie_secure
        app.state.analytics_reporter = AnalyticsReporter(
            enabled=settings.analytics_enabled,
            base_url=settings.analytics_base_url,
            timeout_seconds=settings.analytics_timeout_seconds,
            fail_open=settings.analytics_fail_open,
        )
        app.state.advanced_analytics = AdvancedAnalyticsService(
            analytics_base_url=settings.analytics_base_url,
            timeout_seconds=settings.analytics_timeout_seconds,
            fail_open=settings.analytics_fail_open,
        )
        app.state.billing_client = BillingClient(
            enabled=settings.billing_enabled,
            base_url=settings.billing_base_url,
            timeout_seconds=settings.billing_timeout_seconds,
            fail_open=settings.billing_fail_open,
        )
        app.state.translation_client = TranslationClient(
            enabled=settings.translation_enabled,
            base_url=settings.translation_base_url,
            timeout_seconds=settings.translation_timeout_seconds,
            fail_open=settings.translation_fail_open,
        )
        app.state.voice_cloning_client = VoiceCloningClient(
            enabled=settings.voice_cloning_enabled,
            base_url=settings.voice_cloning_base_url,
            timeout_seconds=settings.voice_cloning_timeout_seconds,
            fail_open=settings.voice_cloning_fail_open,
        )
        app.state.webhook_manager = WebhookManager()
        app.state.organizations_enabled = settings.organizations_enabled
        app.state.organization_service = OrganizationService(
            enabled=settings.organizations_enabled,
            database_url=settings.organizations_db_url
            or settings.database_url
            or settings.user_auth_db_path,
        )
        app.state.sso_service = SSOService(
            enabled=settings.sso_enabled,
            issuer_url=settings.sso_oauth_issuer_url,
            client_id=settings.sso_oauth_client_id,
            client_secret=settings.sso_oauth_client_secret,
        )
        app.state.voice_enrollment_enabled = settings.voice_enrollment_enabled
        app.state.voice_profiles_enabled = settings.voice_profiles_enabled
        voice_assets_backend = settings.voice_assets_backend.strip().lower()
        if voice_assets_backend == "sqlite":
            app.state.voice_asset_store = VoiceAssetStore(
                db_path=settings.voice_assets_db_path
            )
        elif voice_assets_backend == "mongodb":
            app.state.voice_asset_store = MongoVoiceAssetStore(
                mongo_url=settings.voice_assets_mongodb_url,
                database_name=settings.voice_assets_mongodb_database,
            )
        else:
            raise ValueError(
                "Unsupported VOICEFORGE_VOICE_ASSETS_BACKEND. Use 'sqlite' or 'mongodb'."
            )

        await app.state.session_store.connect()
        await app.state.semantic_cache.connect()
        await app.state.conversation_inference.connect()
        await app.state.api_key_registry.connect()
        app.state.model_router.connect()
        await app.state.analytics_reporter.connect()
        await app.state.advanced_analytics.connect()
        await app.state.billing_client.connect()
        await app.state.translation_client.connect()
        await app.state.voice_cloning_client.connect()
        await app.state.webhook_manager.connect()
        app.state.organization_service.connect()
        app.state.voice_asset_store.connect()
        await app.state.tts_service.connect()
        await app.state.semantic_cache.warm_queries(
            parse_semantic_cache_warm_queries(settings.semantic_cache_warm_queries)
        )
        if app.state.user_auth_enabled:
            app.state.user_auth_service.connect()
        try:
            yield
        finally:
            await app.state.session_store.close()
            await app.state.semantic_cache.close()
            await app.state.conversation_inference.close()
            await app.state.api_key_registry.close()
            app.state.model_router.close()
            await app.state.analytics_reporter.close()
            await app.state.advanced_analytics.close()
            await app.state.billing_client.close()
            await app.state.translation_client.close()
            await app.state.voice_cloning_client.close()
            await app.state.webhook_manager.close()
            app.state.organization_service.close()
            app.state.voice_asset_store.close()
            if app.state.user_auth_enabled:
                app.state.user_auth_service.close()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="VoiceForge multi-model orchestration service",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(CorrelationIdMiddleware)
    if settings.rate_limit_enabled:
        app.add_middleware(
            RateLimitMiddleware,
            requests=settings.rate_limit_requests,
            window_seconds=settings.rate_limit_window_seconds,
            backend=settings.rate_limit_backend,
            redis_url=settings.redis_url,
            redis_prefix=settings.rate_limit_redis_prefix,
            per_api_key=settings.rate_limit_per_api_key,
        )
    if settings.billing_enabled:
        app.add_middleware(
            QuotaMiddleware,
            enforce_paths=(f"{settings.api_prefix}/conversations/turn",),
        )

    app.include_router(health.router)
    app.include_router(conversations.router, prefix=settings.api_prefix)
    app.include_router(streaming.router, prefix=settings.api_prefix)
    app.include_router(admin.router, prefix=settings.api_prefix)
    app.include_router(user_auth.router, prefix=settings.api_prefix)
    app.include_router(invitations.router, prefix=settings.api_prefix)
    app.include_router(voice_enrollment.router, prefix=settings.api_prefix)
    app.include_router(voice_profiles.router, prefix=settings.api_prefix)
    app.include_router(analytics.router, prefix=settings.api_prefix)
    app.include_router(advanced_analytics.router, prefix=settings.api_prefix)
    app.include_router(translation.router, prefix=settings.api_prefix)
    app.include_router(voice_cloning.router, prefix=settings.api_prefix)
    app.include_router(webhooks.router, prefix=settings.api_prefix)
    return app


app = create_app()
