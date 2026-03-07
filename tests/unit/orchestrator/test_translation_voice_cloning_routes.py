from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_translation_and_voice_cloning_routes_are_feature_gated() -> None:
    app = create_app(settings=Settings())
    with TestClient(app) as client:
        translation = client.get("/v1/translation/languages")
        assert translation.status_code == 404

        voice_list = client.get("/v1/voice-cloning/voices")
        assert voice_list.status_code == 404


def test_translation_routes_enforce_org_scope_and_proxy_calls() -> None:
    app = create_app(
        settings=Settings(
            translation_enabled=True,
            translation_base_url="http://translation.test",
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records=(
                "kid-owner:owner-key=read|write,"
                "kid-other:other-key=read|write"
            ),
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}
    other_headers = {"x-api-key": "other-key", "x-api-key-id": "kid-other"}

    with TestClient(app) as client:
        org = client.post("/v1/organizations", json={"name": "Lang Org"}, headers=owner_headers)
        assert org.status_code == 200
        org_id = org.json()["org_id"]

        async def fake_list_languages() -> dict[str, str]:
            return {"en": "English", "fr": "French"}

        async def fake_detect_language(*, text: str) -> dict[str, object]:
            assert text == "Bonjour"
            return {"language": "fr", "confidence": 0.91}

        async def fake_translate(
            *,
            text: str,
            source_lang: str,
            target_lang: str,
            preserve_formatting: bool = True,
        ) -> dict[str, object]:
            assert text == "Bonjour"
            assert source_lang == "fr"
            assert target_lang == "en"
            assert preserve_formatting is True
            return {
                "translated_text": "Hello",
                "source_lang": "fr",
                "target_lang": "en",
                "cached": False,
            }

        client.app.state.translation_client.list_languages = fake_list_languages
        client.app.state.translation_client.detect_language = fake_detect_language
        client.app.state.translation_client.translate = fake_translate

        missing_org = client.get("/v1/translation/languages", headers=owner_headers)
        assert missing_org.status_code == 400

        allowed = client.get(
            "/v1/translation/languages",
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert allowed.status_code == 200
        assert allowed.json()["count"] == 2

        denied = client.get(
            "/v1/translation/languages",
            headers={**other_headers, "x-org-id": org_id},
        )
        assert denied.status_code == 403

        detected = client.post(
            "/v1/translation/detect",
            json={"text": "Bonjour"},
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert detected.status_code == 200
        assert detected.json()["language"] == "fr"

        translated = client.post(
            "/v1/translation/translate",
            json={"text": "Bonjour", "source_lang": "fr", "target_lang": "en"},
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert translated.status_code == 200
        assert translated.json()["translated_text"] == "Hello"


def test_voice_cloning_routes_proxy_with_org_scoping() -> None:
    app = create_app(
        settings=Settings(
            voice_cloning_enabled=True,
            voice_cloning_base_url="http://voice-cloning.test",
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records=(
                "kid-owner:owner-key=read|write,"
                "kid-other:other-key=read|write"
            ),
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}
    other_headers = {"x-api-key": "other-key", "x-api-key-id": "kid-other"}
    sample_audio = "UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA="

    with TestClient(app) as client:
        org = client.post("/v1/organizations", json={"name": "Voice Org"}, headers=owner_headers)
        assert org.status_code == 200
        org_id = org.json()["org_id"]

        voices: dict[str, dict[str, object]] = {}

        async def fake_clone_voice(
            *,
            voice_id: str,
            owner: str,
            display_name: str,
            audio_base64: str,
            language: str,
            metadata: dict[str, object],
        ) -> dict[str, object]:
            assert owner == "api:kid-owner"
            assert metadata["org_id"] == org_id
            assert audio_base64 == sample_audio
            record = {
                "voice_id": voice_id,
                "owner": owner,
                "display_name": display_name,
                "language": language,
                "embedding_dim": 512,
                "model_id": "cloned-1234",
                "created_at": "2026-01-01T00:00:00Z",
                "metadata": metadata,
            }
            voices[voice_id] = record
            return record

        async def fake_list_voices(*, owner: str) -> list[dict[str, object]]:
            return [voice for voice in voices.values() if voice.get("owner") == owner]

        async def fake_get_voice(*, voice_id: str) -> dict[str, object] | None:
            return voices.get(voice_id)

        async def fake_delete_voice(*, voice_id: str, owner: str) -> bool:
            voice = voices.get(voice_id)
            if not voice or voice.get("owner") != owner:
                return False
            voices.pop(voice_id, None)
            return True

        async def fake_synthesize_voice(
            *,
            voice_id: str,
            text: str,
            speed: float,
            pitch: float,
        ) -> bytes:
            assert voice_id in voices
            assert text == "Speak now"
            assert speed == 1.0
            assert pitch == 1.0
            return b"\x01\x02\x03\x04"

        client.app.state.voice_cloning_client.clone_voice = fake_clone_voice
        client.app.state.voice_cloning_client.list_voices = fake_list_voices
        client.app.state.voice_cloning_client.get_voice = fake_get_voice
        client.app.state.voice_cloning_client.delete_voice = fake_delete_voice
        client.app.state.voice_cloning_client.synthesize_voice = fake_synthesize_voice

        cloned = client.post(
            "/v1/voice-cloning/voices/clone",
            json={
                "display_name": "Owner Voice",
                "audio_base64": sample_audio,
                "language": "en",
            },
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert cloned.status_code == 200
        voice_id = cloned.json()["voice_id"]

        listed = client.get(
            "/v1/voice-cloning/voices",
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert listed.status_code == 200
        assert listed.json()["count"] == 1

        denied = client.get(
            f"/v1/voice-cloning/voices/{voice_id}",
            headers={**other_headers, "x-org-id": org_id},
        )
        assert denied.status_code == 403

        synthesized = client.post(
            f"/v1/voice-cloning/voices/{voice_id}/synthesize",
            json={"text": "Speak now"},
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert synthesized.status_code == 200
        assert synthesized.json()["audio_b64"] == "AQIDBA=="

        deleted = client.delete(
            f"/v1/voice-cloning/voices/{voice_id}",
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert deleted.status_code == 200
        assert deleted.json()["ok"] is True
