import asyncio
import json
import sys
from types import SimpleNamespace

import pytest

import httpx
import voiceforge_sdk.client as sdk_client
from voiceforge_sdk import (
    APIRequestError,
    AsyncVoiceForgeClient,
    StreamingNotAvailableError,
    VoiceForgeClient,
    to_websocket_base_url,
)


def test_to_websocket_base_url() -> None:
    assert to_websocket_base_url("http://localhost:8000") == "ws://localhost:8000"
    assert to_websocket_base_url("https://api.example.com") == "wss://api.example.com"


def test_send_conversation_turn_sync() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/conversations/turn"
        assert request.headers.get("x-api-key") == "sdk-secret"
        assert request.headers.get("x-api-key-id") == "kid-sync-1"
        return httpx.Response(
            status_code=200,
            json={
                "conversation_id": "abc-123",
                "selected_models": {
                    "conversation": "personaplex-7b-v1",
                    "asr": "qwen3-asr-1.7b",
                    "tts": "voxtral-mini-realtime",
                    "switching_strategy": "gradual",
                },
                "response_text": "ok",
                "latency_ms": 120,
                "trace_id": "trace-1",
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(
            base_url="http://localhost:8000",
            api_key="sdk-secret",
            api_key_id="kid-sync-1",
            http_client=http_client,
        )
        response = sdk.send_conversation_turn({"message": "hello"})
        assert response["conversation_id"] == "abc-123"
        assert response["selected_models"]["conversation"] == "personaplex-7b-v1"


def test_send_conversation_turn_sync_trims_request_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        assert payload["request_id"] == "req-sync-1"
        return httpx.Response(
            status_code=200,
            json={
                "conversation_id": "abc-123",
                "selected_models": {
                    "conversation": "personaplex-7b-v1",
                    "asr": "qwen3-asr-1.7b",
                    "tts": "voxtral-mini-realtime",
                    "switching_strategy": "gradual",
                },
                "response_text": "ok",
                "latency_ms": 120,
                "trace_id": "trace-1",
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(
            base_url="http://localhost:8000",
            http_client=http_client,
        )
        response = sdk.send_conversation_turn({"message": "hello", "request_id": "  req-sync-1  "})
        assert response["conversation_id"] == "abc-123"


def test_sync_http_error_maps_to_sdk_error() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=500, json={"detail": "server error"})

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(base_url="http://localhost:8000", http_client=http_client)
        with pytest.raises(APIRequestError) as error:
            sdk.send_conversation_turn({"message": "hello"})
        assert error.value.status_code == 500
        assert "server error" in str(error.value)


def test_sync_http_error_uses_plain_text_body_when_no_json_detail() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=503,
            text="service unavailable",
            headers={"content-type": "text/plain"},
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(base_url="http://localhost:8000", http_client=http_client)
        with pytest.raises(APIRequestError) as error:
            sdk.send_conversation_turn({"message": "hello"})
        assert error.value.status_code == 503
        assert "service unavailable" in str(error.value)


def test_async_get_conversation() -> None:
    async def run_test() -> None:
        async def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.path == "/v1/conversations/conv-9"
            assert request.headers.get("x-api-key") == "async-secret"
            assert request.headers.get("x-api-key-id") == "kid-async-1"
            return httpx.Response(
                status_code=200,
                json={
                    "conversation_id": "conv-9",
                    "active_models": {
                        "conversation": "personaplex-7b-v1",
                        "asr": "qwen3-asr-1.7b",
                        "tts": "voxtral-mini-realtime",
                    },
                    "turns": [],
                },
            )

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url="http://localhost:8000", transport=transport) as http_client:
            sdk = AsyncVoiceForgeClient(
                base_url="http://localhost:8000",
                api_key="async-secret",
                api_key_id="kid-async-1",
                http_client=http_client,
            )
            response = await sdk.get_conversation("conv-9")
            assert response["conversation_id"] == "conv-9"

    asyncio.run(run_test())


def test_async_send_message_trims_request_id() -> None:
    async def run_test() -> None:
        async def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content.decode("utf-8"))
            assert payload["request_id"] == "req-async-1"
            return httpx.Response(
                status_code=200,
                json={
                    "conversation_id": "conv-1",
                    "selected_models": {
                        "conversation": "personaplex-7b-v1",
                        "asr": "qwen3-asr-1.7b",
                        "tts": "voxtral-mini-realtime",
                        "switching_strategy": "gradual",
                    },
                    "response_text": "ok",
                    "latency_ms": 20,
                    "trace_id": "trace-async-1",
                },
            )

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url="http://localhost:8000", transport=transport) as http_client:
            sdk = AsyncVoiceForgeClient(
                base_url="http://localhost:8000",
                http_client=http_client,
            )
            response = await sdk.send_message("hello", request_id="  req-async-1  ")
            assert response["conversation_id"] == "conv-1"

    asyncio.run(run_test())


def test_admin_key_methods_sync() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("x-api-key") == "admin-secret"
        assert request.headers.get("x-api-key-id") == "kid-admin-1"
        payload = json.loads(request.content.decode("utf-8"))

        if request.method == "POST" and request.url.path == "/v1/admin/keys/revoke":
            assert payload["key_id"] == "kid-user-1"
            return httpx.Response(
                status_code=200,
                json={
                    "identifier": "kid:kid-user-1",
                    "revoked": True,
                    "updated_at": "2026-02-13T10:00:00Z",
                },
            )

        if request.method == "POST" and request.url.path == "/v1/admin/keys/expire":
            assert payload["key_id"] == "kid-user-1"
            assert payload["expires_at"] == "2026-12-31T00:00:00Z"
            return httpx.Response(
                status_code=200,
                json={
                    "identifier": "kid:kid-user-1",
                    "expires_at": "2026-12-31T00:00:00Z",
                    "updated_at": "2026-02-13T10:00:00Z",
                },
            )

        if request.method == "DELETE" and request.url.path == "/v1/admin/keys/expire":
            assert payload["key_id"] == "kid-user-1"
            return httpx.Response(
                status_code=200,
                json={
                    "identifier": "kid:kid-user-1",
                    "expires_at": None,
                    "updated_at": "2026-02-13T10:00:00Z",
                },
            )

        raise AssertionError(f"Unexpected route: {request.method} {request.url.path}")

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(
            base_url="http://localhost:8000",
            api_key="admin-secret",
            api_key_id="kid-admin-1",
            http_client=http_client,
        )
        revoke = sdk.revoke_key({"key_id": "  kid-user-1  "})
        assert revoke["revoked"] is True

        expire = sdk.expire_key({"key_id": "  kid-user-1  ", "expires_at": " 2026-12-31T00:00:00Z "})
        assert expire["expires_at"] == "2026-12-31T00:00:00Z"

        clear = sdk.clear_key_expiration({"key_id": "  kid-user-1  "})
        assert clear["expires_at"] is None


def test_admin_key_methods_async() -> None:
    async def run_test() -> None:
        async def handler(request: httpx.Request) -> httpx.Response:
            assert request.headers.get("x-api-key") == "admin-secret"
            assert request.headers.get("x-api-key-id") == "kid-admin-2"
            if request.method == "POST" and request.url.path == "/v1/admin/keys/restore":
                return httpx.Response(
                    status_code=200,
                    json={
                        "identifier": "kid:kid-user-2",
                        "revoked": False,
                        "updated_at": "2026-02-13T10:00:00Z",
                    },
                )
            raise AssertionError(f"Unexpected route: {request.method} {request.url.path}")

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url="http://localhost:8000", transport=transport) as http_client:
            sdk = AsyncVoiceForgeClient(
                base_url="http://localhost:8000",
                api_key="admin-secret",
                api_key_id="kid-admin-2",
                http_client=http_client,
            )
            restore = await sdk.restore_key({"key_id": "  kid-user-2  "})
            assert restore["revoked"] is False

    asyncio.run(run_test())


def test_admin_key_state_sync() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/v1/admin/keys/state":
            return httpx.Response(
                status_code=200,
                json={
                    "identifier": "kid:kid-user-1",
                    "revoked": False,
                    "expired": False,
                    "updated_at": "2026-02-13T10:00:00Z",
                },
            )
        raise AssertionError(f"Unexpected route: {request.method} {request.url.path}")

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(base_url="http://localhost:8000", http_client=http_client)
        state = sdk.get_key_state({"key_id": "  kid-user-1  "})
        assert state["identifier"] == "kid:kid-user-1"
        assert state["revoked"] is False


def test_admin_selector_validation_happens_before_network_calls() -> None:
    fetch_called = False

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal fetch_called
        fetch_called = True
        return httpx.Response(status_code=200, json={})

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(base_url="http://localhost:8000", http_client=http_client)
        with pytest.raises(ValueError, match="Either api_key or key_id must be provided"):
            sdk.revoke_key({})
        with pytest.raises(ValueError, match="expires_at must be provided"):
            sdk.expire_key({"key_id": "kid-user-1", "expires_at": "   "})

    assert fetch_called is False


def test_sync_organization_usage_method() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/organizations/org-usage-1/usage"
        assert request.url.params.get("period") == "week"
        assert request.headers.get("x-org-id") == "org-usage-1"
        return httpx.Response(
            status_code=200,
            json={
                "org_id": "org-usage-1",
                "generated_at": "2026-02-22T00:00:00Z",
                "period": {
                    "name": "week",
                    "window_days": 7,
                    "start": "2026-02-15T00:00:00Z",
                    "end": "2026-02-22T00:00:00Z",
                },
                "totals": {
                    "calls_period": 4,
                    "tokens_in_period": 12,
                    "tokens_out_period": 16,
                    "tokens_period": 28,
                    "cost_usd_period": 0.00008,
                    "conversations_period": 2,
                    "calls_today": 1,
                    "tokens_today": 7,
                    "conversations_total": 3,
                },
                "members": {
                    "api:kid-owner": {
                        "role": "owner",
                        "calls_period": 4,
                        "tokens_in_period": 12,
                        "tokens_out_period": 16,
                        "tokens_period": 28,
                        "cost_usd_period": 0.00008,
                        "conversations_period": 2,
                        "calls_today": 1,
                        "tokens_today": 7,
                        "conversations_total": 3,
                        "last_activity_at": "2026-02-22T00:00:00Z",
                    }
                },
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(
            base_url="http://localhost:8000",
            api_key="owner-secret",
            api_key_id="kid-owner",
            org_id="org-usage-1",
            http_client=http_client,
        )
        usage = sdk.get_organization_usage("org-usage-1", period="week")
        assert usage["period"]["name"] == "week"
        assert usage["totals"]["tokens_period"] == 28
        assert usage["members"]["api:kid-owner"]["role"] == "owner"


def test_async_organization_usage_method() -> None:
    async def run_test() -> None:
        async def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.path == "/v1/organizations/org-usage-2/usage"
            assert request.url.params.get("period") == "month"
            assert request.headers.get("x-org-id") == "org-usage-2"
            return httpx.Response(
                status_code=200,
                json={
                    "org_id": "org-usage-2",
                    "generated_at": "2026-02-22T00:00:00Z",
                    "period": {
                        "name": "month",
                        "window_days": 30,
                        "start": "2026-01-23T00:00:00Z",
                        "end": "2026-02-22T00:00:00Z",
                    },
                    "totals": {
                        "calls_period": 8,
                        "tokens_in_period": 24,
                        "tokens_out_period": 40,
                        "tokens_period": 64,
                        "cost_usd_period": 0.00016,
                        "conversations_period": 5,
                        "calls_today": 2,
                        "tokens_today": 12,
                        "conversations_total": 6,
                    },
                    "members": {
                        "member@example.com": {
                            "role": "member",
                            "calls_period": 5,
                            "tokens_in_period": 14,
                            "tokens_out_period": 25,
                            "tokens_period": 39,
                            "cost_usd_period": 0.0001,
                            "conversations_period": 3,
                            "calls_today": 1,
                            "tokens_today": 8,
                            "conversations_total": 4,
                            "last_activity_at": "2026-02-22T00:00:00Z",
                        }
                    },
                },
            )

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url="http://localhost:8000", transport=transport) as http_client:
            sdk = AsyncVoiceForgeClient(
                base_url="http://localhost:8000",
                api_key="owner-secret",
                api_key_id="kid-owner",
                org_id="org-usage-2",
                http_client=http_client,
            )
            usage = await sdk.get_organization_usage("org-usage-2", period="month")
            assert usage["period"]["name"] == "month"
            assert usage["totals"]["conversations_period"] == 5
            assert usage["members"]["member@example.com"]["role"] == "member"

    asyncio.run(run_test())


def test_sync_organization_usage_supports_custom_date_range_query() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/organizations/org-usage-custom/usage"
        assert request.url.params.get("period") == "day"
        assert request.url.params.get("start") == "2026-02-01"
        assert request.url.params.get("end") == "2026-02-07"
        return httpx.Response(
            status_code=200,
            json={
                "org_id": "org-usage-custom",
                "generated_at": "2026-02-22T00:00:00Z",
                "period": {
                    "name": "custom",
                    "window_days": 7,
                    "start": "2026-02-01T00:00:00Z",
                    "end": "2026-02-07T23:59:59.999999Z",
                },
                "totals": {
                    "calls_period": 5,
                    "tokens_in_period": 17,
                    "tokens_out_period": 21,
                    "tokens_period": 38,
                    "cost_usd_period": 0.0001,
                    "conversations_period": 3,
                    "calls_today": 1,
                    "tokens_today": 7,
                    "conversations_total": 4,
                },
                "members": {
                    "api:kid-owner": {
                        "role": "owner",
                        "calls_period": 5,
                        "tokens_in_period": 17,
                        "tokens_out_period": 21,
                        "tokens_period": 38,
                        "cost_usd_period": 0.0001,
                        "conversations_period": 3,
                        "calls_today": 1,
                        "tokens_today": 7,
                        "conversations_total": 4,
                        "last_activity_at": "2026-02-22T00:00:00Z",
                    }
                },
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(base_url="http://localhost:8000", http_client=http_client)
        usage = sdk.get_organization_usage(
            "org-usage-custom",
            start="2026-02-01",
            end="2026-02-07",
        )
        assert usage["period"]["name"] == "custom"
        assert usage["period"]["window_days"] == 7


def test_organization_usage_period_validation_happens_before_network_calls() -> None:
    fetch_called = False

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal fetch_called
        fetch_called = True
        return httpx.Response(status_code=200, json={})

    transport = httpx.MockTransport(handler)
    with httpx.Client(base_url="http://localhost:8000", transport=transport) as http_client:
        sdk = VoiceForgeClient(base_url="http://localhost:8000", http_client=http_client)
        with pytest.raises(ValueError, match="period must be one of: day, week, month"):
            sdk.get_organization_usage("org-1", period="year")
        with pytest.raises(ValueError, match="start and end must be provided together"):
            sdk.get_organization_usage("org-1", start="2026-02-01")
        with pytest.raises(ValueError, match="end must be on or after start"):
            sdk.get_organization_usage("org-1", start="2026-02-10", end="2026-02-01")
        with pytest.raises(ValueError, match="start must use YYYY-MM-DD format"):
            sdk.get_organization_usage("org-1", start="2026/02/01", end="2026-02-10")

    assert fetch_called is False


def test_sync_stream_conversation_sends_trimmed_request_id(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeSocket:
        def __init__(self) -> None:
            self.sent_payloads: list[str] = []
            self.closed = False
            self._responses = iter(
                [
                    json.dumps(
                        {
                            "event": "start",
                            "conversation_id": "conv-1",
                            "selected_models": {
                                "conversation": "personaplex-7b-v1",
                                "asr": "qwen3-asr-1.7b",
                                "tts": "voxtral-mini-realtime",
                            },
                            "request_id": "req-1",
                        }
                    ),
                    json.dumps({"event": "end", "conversation_id": "conv-1", "request_id": "req-1"}),
                ]
            )

        def send(self, payload: str) -> None:
            self.sent_payloads.append(payload)

        def recv(self) -> str | None:
            return next(self._responses, None)

        def close(self) -> None:
            self.closed = True

    fake_socket = FakeSocket()

    def create_connection(url: str, header: list[str]) -> FakeSocket:
        assert url == "ws://localhost:8000/v1/stream/conv-1"
        assert "x-api-key: stream-secret" in header
        assert "x-api-key-id: kid-stream-1" in header
        return fake_socket

    monkeypatch.setitem(sys.modules, "websocket", SimpleNamespace(create_connection=create_connection))

    sdk = VoiceForgeClient(
        base_url="http://localhost:8000",
        api_key="stream-secret",
        api_key_id="kid-stream-1",
    )
    events = list(
        sdk.stream_conversation(
            conversation_id="conv-1",
            message="hello stream",
            request_id=" req-1 ",
        )
    )

    sent_payload = json.loads(fake_socket.sent_payloads[0])
    assert sent_payload["request_id"] == "req-1"
    assert events[0]["event"] == "start"
    assert events[0]["request_id"] == "req-1"
    assert events[1]["event"] == "end"
    assert fake_socket.closed is True


def test_sync_stream_conversation_requires_streaming_dependency(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import_module = sdk_client.importlib.import_module

    def fake_import_module(name: str):
        if name == "websocket":
            raise ImportError("missing websocket")
        return real_import_module(name)

    monkeypatch.setattr(sdk_client.importlib, "import_module", fake_import_module)

    sdk = VoiceForgeClient(base_url="http://localhost:8000")
    with pytest.raises(StreamingNotAvailableError, match="Install streaming extras"):
        list(
            sdk.stream_conversation(
                conversation_id="conv-1",
                message="hello stream",
            )
        )


def test_async_stream_conversation_falls_back_to_extra_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeAsyncSocket:
        def __init__(self) -> None:
            self.sent_payloads: list[str] = []
            self.closed = False
            self._responses = [
                json.dumps(
                    {
                        "event": "start",
                        "conversation_id": "conv-1",
                        "selected_models": {
                            "conversation": "personaplex-7b-v1",
                            "asr": "qwen3-asr-1.7b",
                            "tts": "voxtral-mini-realtime",
                        },
                        "request_id": "req-1",
                    }
                ),
                json.dumps({"event": "end", "conversation_id": "conv-1", "request_id": "req-1"}),
            ]

        async def send(self, payload: str) -> None:
            self.sent_payloads.append(payload)

        def __aiter__(self):
            return self

        async def __anext__(self) -> str:
            if not self._responses:
                raise StopAsyncIteration
            return self._responses.pop(0)

    class FakeAsyncContext:
        def __init__(self, socket: FakeAsyncSocket) -> None:
            self.socket = socket

        async def __aenter__(self) -> FakeAsyncSocket:
            return self.socket

        async def __aexit__(self, exc_type, exc, tb) -> None:
            self.socket.closed = True

    fake_socket = FakeAsyncSocket()
    connect_calls: list[tuple[str, dict[str, object]]] = []

    def connect(url: str, **kwargs) -> FakeAsyncContext:
        connect_calls.append((url, kwargs))
        if "additional_headers" in kwargs:
            raise TypeError("unexpected keyword argument 'additional_headers'")
        assert kwargs.get("extra_headers") == {
            "x-api-key": "stream-secret",
            "x-api-key-id": "kid-stream-1",
        }
        return FakeAsyncContext(fake_socket)

    monkeypatch.setitem(sys.modules, "websockets", SimpleNamespace(connect=connect))

    async def run_test() -> None:
        sdk = AsyncVoiceForgeClient(
            base_url="http://localhost:8000",
            api_key="stream-secret",
            api_key_id="kid-stream-1",
        )
        try:
            events: list[dict[str, object]] = []
            async for event in sdk.stream_conversation(
                conversation_id="conv-1",
                message="hello stream",
                request_id=" req-1 ",
            ):
                events.append(event)

            assert len(connect_calls) == 2
            assert connect_calls[0][0] == "ws://localhost:8000/v1/stream/conv-1"
            assert connect_calls[0][1] == {
                "additional_headers": {
                    "x-api-key": "stream-secret",
                    "x-api-key-id": "kid-stream-1",
                }
            }
            assert connect_calls[1][0] == "ws://localhost:8000/v1/stream/conv-1"
            assert connect_calls[1][1] == {
                "extra_headers": {
                    "x-api-key": "stream-secret",
                    "x-api-key-id": "kid-stream-1",
                }
            }

            sent_payload = json.loads(fake_socket.sent_payloads[0])
            assert sent_payload["request_id"] == "req-1"
            assert events[0]["event"] == "start"
            assert events[1]["event"] == "end"
            assert fake_socket.closed is True
        finally:
            await sdk.aclose()

    asyncio.run(run_test())


def test_async_stream_conversation_requires_streaming_dependency(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import_module = sdk_client.importlib.import_module

    def fake_import_module(name: str):
        if name == "websockets":
            raise ImportError("missing websockets")
        return real_import_module(name)

    monkeypatch.setattr(sdk_client.importlib, "import_module", fake_import_module)

    async def run_test() -> None:
        sdk = AsyncVoiceForgeClient(base_url="http://localhost:8000")
        try:
            with pytest.raises(StreamingNotAvailableError, match="Install streaming extras"):
                async for _event in sdk.stream_conversation(
                    conversation_id="conv-1",
                    message="hello stream",
                ):
                    pass
        finally:
            await sdk.aclose()

    asyncio.run(run_test())
