from __future__ import annotations

from app.services.model_router import ModelRouter


def _router(**kwargs) -> ModelRouter:
    return ModelRouter(
        default_models={
            "conversation": "personaplex-7b-v1",
            "asr": "qwen3-asr-1.7b",
            "tts": "voxtral-mini-realtime",
        },
        conversation_candidates=[
            "personaplex-7b-v1",
            "personaplex-7b-lite",
            "personaplex-7b-fallback",
        ],
        model_prices={
            "personaplex-7b-v1": 0.004,
            "personaplex-7b-lite": 0.002,
            "personaplex-7b-fallback": 0.001,
        },
        **kwargs,
    )


def test_router_ab_test_can_route_to_secondary_candidate() -> None:
    router = _router(ab_test_split=1.0)
    selection = router.select_models(switching_strategy="ab_test", user_id="ab-user@example.com")
    assert selection.conversation == "personaplex-7b-lite"


def test_router_cost_aware_prefers_cheapest_healthy_candidate() -> None:
    router = _router(cost_aware_enabled=True)
    selection = router.select_models(switching_strategy="gradual")
    assert selection.conversation == "personaplex-7b-fallback"


def test_router_failover_avoids_unhealthy_model() -> None:
    router = _router(failover_min_samples=1, failover_latency_threshold_ms=50)
    router.record_inference_result(
        workload="conversation",
        model_id="personaplex-7b-v1",
        latency_ms=250,
        success=True,
    )
    router.record_inference_result(
        workload="conversation",
        model_id="personaplex-7b-fallback",
        latency_ms=500,
        success=True,
    )
    router.record_inference_result(
        workload="conversation",
        model_id="personaplex-7b-lite",
        latency_ms=40,
        success=True,
    )
    selection = router.select_models(switching_strategy="gradual")
    assert selection.conversation == "personaplex-7b-lite"


def test_router_honors_user_preferences() -> None:
    router = _router()
    router.set_user_preference(
        user_id="operator@voiceforge.ai",
        workload="conversation",
        model_id="personaplex-7b-v1",
    )
    selection = router.select_models(user_id="operator@voiceforge.ai")
    assert selection.conversation == "personaplex-7b-v1"
