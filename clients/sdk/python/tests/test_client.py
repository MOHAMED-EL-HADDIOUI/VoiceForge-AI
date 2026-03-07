from __future__ import annotations

import asyncio
import json

import httpx

from voiceforge_sdk import AsyncVoiceForgeClient
from voiceforge_sdk.types import TokenSnapshot


def test_login_persists_token_and_list_conversations_uses_auth_header() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST" and request.url.path == "/v1/auth/login":
                return httpx.Response(
                    200,
                    json={
                        "access_token": "token-1",
                        "token_type": "Bearer",
                        "expires_at": "2030-01-01T00:00:00Z",
                        "refresh_expires_at": "2030-02-01T00:00:00Z",
                        "user": {"email": "dev@voiceforge.ai"},
                    },
                )

            if request.method == "GET" and request.url.path == "/v1/conversations":
                assert request.headers.get("authorization") == "Bearer token-1"
                return httpx.Response(200, json={"conversations": []})

            return httpx.Response(404, json={"detail": "not found"})

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url="http://voiceforge.test", transport=transport) as http_client:
            client = AsyncVoiceForgeClient(base_url="http://voiceforge.test", http_client=http_client)
            await client.login("dev@voiceforge.ai", "password123")
            result = await client.list_conversations()

            assert result.conversations == []
            assert client.get_token_snapshot() is not None

    asyncio.run(scenario())


def test_401_triggers_refresh_once() -> None:
    async def scenario() -> None:
        calls = {"conversations": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST" and request.url.path == "/v1/auth/refresh":
                return httpx.Response(
                    200,
                    json={
                        "access_token": "fresh-token",
                        "token_type": "Bearer",
                        "expires_at": "2030-01-01T00:00:00Z",
                        "refresh_expires_at": "2030-02-01T00:00:00Z",
                        "user": {"email": "dev@voiceforge.ai"},
                    },
                )

            if request.method == "GET" and request.url.path == "/v1/conversations":
                calls["conversations"] += 1
                if request.headers.get("authorization") == "Bearer expired-token":
                    return httpx.Response(401, json={"detail": "unauthorized"})
                return httpx.Response(
                    200,
                    json={
                        "conversations": [
                            {
                                "conversation_id": "c1",
                                "title": "hi",
                                "updated_at": "2026-01-01T00:00:00Z",
                            }
                        ]
                    },
                )

            return httpx.Response(404, json={"detail": "not found"})

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url="http://voiceforge.test", transport=transport) as http_client:
            client = AsyncVoiceForgeClient(base_url="http://voiceforge.test", http_client=http_client, max_retries=0)
            client.set_token_snapshot(TokenSnapshot(access_token="expired-token"))

            result = await client.list_conversations()
            assert calls["conversations"] == 2
            assert result.conversations[0].conversation_id == "c1"
            assert client.get_token_snapshot() is not None
            assert client.get_token_snapshot().access_token == "fresh-token"

    asyncio.run(scenario())


def test_translation_methods_use_org_header() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.headers.get("x-org-id") != "org-sdk-1":
                return httpx.Response(400, json={"detail": "missing org header"})

            if request.method == "GET" and request.url.path == "/v1/translation/languages":
                return httpx.Response(
                    200,
                    json={
                        "languages": {"en": "English", "fr": "French"},
                        "count": 2,
                    },
                )

            if request.method == "POST" and request.url.path == "/v1/translation/detect":
                body = json.loads(request.content.decode("utf-8"))
                assert body["text"] == "Bonjour"
                assert body["conversation_id"] == "conv-detect-1"
                return httpx.Response(
                    200,
                    json={
                        "language": "fr",
                        "confidence": 0.92,
                        "latency_ms": 4,
                        "conversation_id": "conv-detect-1",
                    },
                )

            if request.method == "POST" and request.url.path == "/v1/translation/translate":
                body = json.loads(request.content.decode("utf-8"))
                assert body["source_lang"] == "fr"
                assert body["target_lang"] == "en"
                assert body["preserve_formatting"] is False
                return httpx.Response(
                    200,
                    json={
                        "translated_text": "Hello",
                        "source_lang": "fr",
                        "target_lang": "en",
                        "cached": False,
                        "fallback": False,
                        "latency_ms": 8,
                        "conversation_id": "conv-translate-1",
                    },
                )

            return httpx.Response(404, json={"detail": "not found"})

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url="http://voiceforge.test", transport=transport) as http_client:
            client = AsyncVoiceForgeClient(
                base_url="http://voiceforge.test",
                org_id="org-sdk-1",
                http_client=http_client,
            )

            languages = await client.list_translation_languages()
            detected = await client.detect_language(text="Bonjour", conversation_id="conv-detect-1")
            translated = await client.translate_text(
                text="Bonjour",
                source_lang="fr",
                target_lang="en",
                preserve_formatting=False,
            )

            assert languages.count == 2
            assert languages.languages["fr"] == "French"
            assert detected.language == "fr"
            assert translated.translated_text == "Hello"

    asyncio.run(scenario())


def test_voice_cloning_methods_return_typed_models() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.headers.get("x-org-id") != "org-sdk-2":
                return httpx.Response(400, json={"detail": "missing org header"})

            if request.method == "POST" and request.url.path == "/v1/voice-cloning/voices/clone":
                body = json.loads(request.content.decode("utf-8"))
                assert body["display_name"] == "SDK Voice"
                return httpx.Response(
                    200,
                    json={
                        "voice_id": "voice-sdk-1",
                        "display_name": "SDK Voice",
                        "language": "en",
                        "model_id": "cloned-1234",
                        "embedding_dim": 512,
                        "created_at": "2026-01-01T00:00:00Z",
                        "fallback": False,
                        "latency_ms": 21,
                    },
                )

            if request.method == "GET" and request.url.path == "/v1/voice-cloning/voices":
                return httpx.Response(
                    200,
                    json={
                        "count": 1,
                        "items": [
                            {
                                "voice_id": "voice-sdk-1",
                                "owner": "api:kid-owner",
                                "display_name": "SDK Voice",
                                "language": "en",
                                "created_at": "2026-01-01T00:00:00Z",
                                "metadata": {"org_id": "org-sdk-2"},
                            }
                        ],
                    },
                )

            if request.method == "GET" and request.url.path == "/v1/voice-cloning/voices/voice-sdk-1":
                return httpx.Response(
                    200,
                    json={
                        "voice_id": "voice-sdk-1",
                        "owner": "api:kid-owner",
                        "display_name": "SDK Voice",
                        "language": "en",
                        "created_at": "2026-01-01T00:00:00Z",
                        "metadata": {"org_id": "org-sdk-2"},
                        "embedding_dim": 512,
                    },
                )

            if (
                request.method == "POST"
                and request.url.path == "/v1/voice-cloning/voices/voice-sdk-1/synthesize"
            ):
                body = json.loads(request.content.decode("utf-8"))
                assert body["text"] == "Speak now"
                assert body["speed"] == 1.1
                return httpx.Response(
                    200,
                    json={
                        "voice_id": "voice-sdk-1",
                        "audio_b64": "AQID",
                        "audio_format": "wav",
                        "latency_ms": 17,
                        "conversation_id": "voice-conv-1",
                    },
                )

            if request.method == "DELETE" and request.url.path == "/v1/voice-cloning/voices/voice-sdk-1":
                return httpx.Response(200, json={"ok": True, "voice_id": "voice-sdk-1"})

            return httpx.Response(404, json={"detail": "not found"})

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url="http://voiceforge.test", transport=transport) as http_client:
            client = AsyncVoiceForgeClient(
                base_url="http://voiceforge.test",
                org_id="org-sdk-2",
                http_client=http_client,
            )

            cloned = await client.clone_voice(
                {
                    "display_name": "SDK Voice",
                    "audio_base64": "UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA=",
                    "language": "en",
                }
            )
            voices = await client.list_cloned_voices()
            voice = await client.get_cloned_voice("voice-sdk-1")
            synthesized = await client.synthesize_with_cloned_voice(
                voice_id="voice-sdk-1",
                text="Speak now",
                speed=1.1,
                pitch=1.0,
            )
            deleted = await client.delete_cloned_voice("voice-sdk-1")

            assert cloned.voice_id == "voice-sdk-1"
            assert voices.count == 1
            assert voice.voice_id == "voice-sdk-1"
            assert synthesized.audio_format == "wav"
            assert deleted.ok is True

    asyncio.run(scenario())
