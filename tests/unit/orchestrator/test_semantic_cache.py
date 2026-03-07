import asyncio

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.semantic_cache import SemanticCache


def _build_cache(*, threshold: float = 0.9) -> SemanticCache:
    return SemanticCache(
        enabled=True,
        redis_url="redis://localhost:6379/0",
        redis_prefix="voiceforge:test-semantic-cache",
        ttl_seconds=600,
        similarity_threshold=threshold,
        max_entries_per_scope=32,
        use_sentence_transformers=False,
        embedding_model_name="all-MiniLM-L6-v2",
        embedding_dimensions=384,
        default_latency_saved_ms=200,
    )


def test_semantic_cache_returns_hit_for_matching_prompt_and_context() -> None:
    async def _run() -> None:
        cache = _build_cache(threshold=0.85)
        await cache.connect()
        try:
            scope = cache.build_scope(org_id="org-a", owner="user-a@example.com")
            fingerprint = cache.build_context_fingerprint(turns=[], model_name="personaplex-7b-v1")
            await cache.store(
                query_text="How do I rotate API keys?",
                response_text="Open admin > keys, then rotate and revoke old keys.",
                scope=scope,
                model_name="personaplex-7b-v1",
                context_fingerprint=fingerprint,
            )
            hit = await cache.lookup(
                query_text="How do I rotate API keys?",
                scope=scope,
                model_name="personaplex-7b-v1",
                context_fingerprint=fingerprint,
            )
        finally:
            await cache.close()

        assert hit is not None
        assert hit.response_text.startswith("Open admin")
        assert hit.similarity >= 0.85

    asyncio.run(_run())


def test_semantic_cache_invalidates_entries_when_context_changes() -> None:
    async def _run() -> None:
        cache = _build_cache(threshold=0.8)
        await cache.connect()
        try:
            scope = cache.build_scope(org_id="org-a", owner="user-a@example.com")
            fingerprint_v1 = cache.build_context_fingerprint(turns=[], model_name="personaplex-7b-v1")
            fingerprint_v2 = cache.build_context_fingerprint(
                turns=[{"role": "assistant", "text": "Earlier state"}],
                model_name="personaplex-7b-v1",
            )
            await cache.store(
                query_text="summarize meeting",
                response_text="v1 answer",
                scope=scope,
                model_name="personaplex-7b-v1",
                context_fingerprint=fingerprint_v1,
            )
            await cache.store(
                query_text="summarize meeting",
                response_text="v2 answer",
                scope=scope,
                model_name="personaplex-7b-v1",
                context_fingerprint=fingerprint_v2,
            )
            stale = await cache.lookup(
                query_text="summarize meeting",
                scope=scope,
                model_name="personaplex-7b-v1",
                context_fingerprint=fingerprint_v1,
            )
            fresh = await cache.lookup(
                query_text="summarize meeting",
                scope=scope,
                model_name="personaplex-7b-v1",
                context_fingerprint=fingerprint_v2,
            )
        finally:
            await cache.close()

        assert stale is None
        assert fresh is not None
        assert fresh.response_text == "v2 answer"

    asyncio.run(_run())


def test_conversation_turn_uses_semantic_cache_when_enabled() -> None:
    app = create_app(
        settings=Settings(
            semantic_cache_enabled=True,
            semantic_cache_similarity_threshold=0.85,
        )
    )
    with TestClient(app) as client:
        calls = {"count": 0}

        async def fake_generate_reply(
            *,
            user_message: str,
            model_name: str,
            conversation_id: str,
            traceparent: str | None = None,
            request_id: str | None = None,
        ) -> str:
            calls["count"] += 1
            return f"inference[{calls['count']}]: {user_message} ({model_name}/{conversation_id})"

        client.app.state.conversation_inference.generate_reply = fake_generate_reply

        first = client.post(
            "/v1/conversations/turn",
            json={
                "conversation_id": "semantic-cache-a",
                "message": "Need help with billing tier limits",
            },
        )
        second = client.post(
            "/v1/conversations/turn",
            json={
                "conversation_id": "semantic-cache-b",
                "message": "Need help with billing tier limits",
            },
        )

        assert first.status_code == 200
        assert second.status_code == 200
        assert calls["count"] == 1
        assert second.json()["response_text"] == first.json()["response_text"]


def test_orchestrator_metrics_exposes_semantic_cache_metrics() -> None:
    app = create_app(settings=Settings(semantic_cache_enabled=True))
    with TestClient(app) as client:
        response = client.get("/metrics")
    assert response.status_code == 200
    assert "voiceforge_semantic_cache_lookups_total" in response.text
