from app.services.model_router import ModelRouter


def test_router_uses_defaults_for_unknown_preference() -> None:
    router = ModelRouter(
        default_models={
            "conversation": "personaplex-7b-v1",
            "asr": "personaplex-7b-v1",
            "tts": "personaplex-7b-v1",
        }
    )

    selection = router.select_models(
        preferred_models={"tts": "not-supported"},
        switching_strategy="immediate",
    )

    assert selection.conversation == "personaplex-7b-v1"
    assert selection.asr == "personaplex-7b-v1"
    assert selection.tts == "personaplex-7b-v1"
    assert selection.switching_strategy == "immediate"


def test_router_honors_supported_preference() -> None:
    router = ModelRouter(
        default_models={
            "conversation": "personaplex-7b-v1",
            "asr": "personaplex-7b-v1",
            "tts": "personaplex-7b-v1",
        }
    )

    selection = router.select_models(preferred_models={"tts": "personaplex-7b-v1"})

    assert selection.tts == "personaplex-7b-v1"
