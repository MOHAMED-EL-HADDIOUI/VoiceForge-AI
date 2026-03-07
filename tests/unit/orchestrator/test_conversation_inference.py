import asyncio
import json

import httpx
import pytest

from app.services.conversation_inference import (
    ConversationInferenceError,
    ConversationInferenceService,
)


def _build_service(
    *,
    mode: str,
    fallback_to_mock: bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[ConversationInferenceService, httpx.AsyncClient | None]:
    client: httpx.AsyncClient | None = None
    if transport is not None:
        client = httpx.AsyncClient(transport=transport, timeout=10)
    service = ConversationInferenceService(
        mode=mode,
        base_url="http://inference.local",
        chat_path="/v1/chat/completions",
        health_path="/v1/models",
        api_key="model-secret",
        timeout_seconds=10,
        temperature=0.1,
        max_output_tokens=256,
        fallback_to_mock=fallback_to_mock,
        http_client=client,
    )
    return service, client


def test_mock_mode_returns_stub_response() -> None:
    async def _run() -> None:
        service, _ = _build_service(mode="mock")
        try:
            response = await service.generate_reply(
                user_message="hello inference",
                model_name="personaplex-7b-v1",
                conversation_id="conv-1",
            )
            ready, status = await service.readiness()
        finally:
            await service.close()

        assert response == "[personaplex-7b-v1] Processed message: hello inference"
        assert ready is True
        assert status == "mock"

    asyncio.run(_run())


def test_openai_compatible_mode_uses_http_backend() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == httpx.URL("http://inference.local/v1/chat/completions")
        assert request.headers["Authorization"] == "Bearer model-secret"
        payload = json.loads(request.content.decode("utf-8"))
        assert payload["model"] == "personaplex-7b-v1"
        assert payload["messages"][0]["content"] == "hello real model"
        return httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "real model answer"}}]},
        )

    async def _run() -> None:
        service, client = _build_service(
            mode="openai_compatible",
            transport=httpx.MockTransport(handler),
        )
        try:
            response = await service.generate_reply(
                user_message="hello real model",
                model_name="personaplex-7b-v1",
                conversation_id="conv-2",
            )
        finally:
            if client is not None:
                await client.aclose()
            await service.close()

        assert response == "real model answer"

    asyncio.run(_run())


def test_openai_compatible_forwards_traceparent_and_request_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("traceparent") == "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        assert request.headers.get("X-Request-Id") == "req-trace-1"
        payload = json.loads(request.content.decode("utf-8"))
        assert payload["request_id"] == "req-trace-1"
        return httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": "traced response"}}]},
        )

    async def _run() -> None:
        service, client = _build_service(
            mode="openai_compatible",
            transport=httpx.MockTransport(handler),
        )
        try:
            response = await service.generate_reply(
                user_message="trace this",
                model_name="personaplex-7b-v1",
                conversation_id="conv-trace",
                traceparent="00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
                request_id="req-trace-1",
            )
        finally:
            if client is not None:
                await client.aclose()
            await service.close()

        assert response == "traced response"

    asyncio.run(_run())


def test_openai_compatible_readiness_uses_health_endpoint() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url == httpx.URL("http://inference.local/v1/models"):
            return httpx.Response(status_code=200, json={"data": []})
        return httpx.Response(status_code=404)

    async def _run() -> None:
        service, client = _build_service(
            mode="openai_compatible",
            transport=httpx.MockTransport(handler),
        )
        try:
            ready, status = await service.readiness()
        finally:
            if client is not None:
                await client.aclose()
            await service.close()

        assert ready is True
        assert status == "up"

    asyncio.run(_run())


def test_openai_compatible_falls_back_to_mock_when_enabled() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=503, json={"error": "unavailable"})

    async def _run() -> None:
        service, client = _build_service(
            mode="openai_compatible",
            fallback_to_mock=True,
            transport=httpx.MockTransport(handler),
        )
        try:
            response = await service.generate_reply(
                user_message="fallback message",
                model_name="personaplex-7b-v1",
                conversation_id="conv-3",
            )
        finally:
            if client is not None:
                await client.aclose()
            await service.close()

        assert response == "[personaplex-7b-v1] Processed message: fallback message"

    asyncio.run(_run())


def test_openai_compatible_raises_when_fallback_disabled() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=500, json={"error": "failure"})

    async def _run() -> None:
        service, client = _build_service(
            mode="openai_compatible",
            fallback_to_mock=False,
            transport=httpx.MockTransport(handler),
        )
        try:
            with pytest.raises(ConversationInferenceError):
                await service.generate_reply(
                    user_message="no fallback",
                    model_name="personaplex-7b-v1",
                    conversation_id="conv-4",
                )
        finally:
            if client is not None:
                await client.aclose()
            await service.close()

    asyncio.run(_run())
