import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.main import app, create_app
from app.services.conversation_inference import ConversationInferenceError


def _collect_stream_events_until_end(websocket: Any, max_events: int = 50) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for _ in range(max_events):
        event = websocket.receive_json()
        events.append(event)
        if event.get("event") == "end":
            break
    return events


def test_live_probe() -> None:
    with TestClient(app) as client:
        response = client.get("/health/live")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_conversation_turn() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={
                "message": "Hello VoiceForge",
                "preferred_models": {"tts": "personaplex-7b-v1"},
                "switching_strategy": "gradual",
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["conversation_id"]
        assert body["selected_models"]["conversation"] == "personaplex-7b-v1"
        assert body["selected_models"]["asr"] == "personaplex-7b-v1"
        assert body["selected_models"]["tts"] == "personaplex-7b-v1"
        assert "Processed message" in body["response_text"]


def test_conversation_turn_uses_inference_service_output() -> None:
    inference_app = create_app()
    with TestClient(inference_app) as client:
        async def fake_generate_reply(
            *,
            user_message: str,
            model_name: str,
            conversation_id: str,
            traceparent: str | None = None,
            request_id: str | None = None,
        ) -> str:
            assert user_message == "Hello VoiceForge"
            assert model_name == "personaplex-7b-v1"
            assert conversation_id
            return "real inference output"

        client.app.state.conversation_inference.generate_reply = fake_generate_reply

        response = client.post(
            "/v1/conversations/turn",
            json={"message": "Hello VoiceForge"},
        )
        assert response.status_code == 200
        assert response.json()["response_text"] == "real inference output"


def test_conversation_turn_forwards_trace_context_to_inference() -> None:
    inference_app = create_app()
    with TestClient(inference_app) as client:
        captured: dict[str, str | None] = {"traceparent": None, "request_id": None}

        async def fake_generate_reply(
            *,
            user_message: str,
            model_name: str,
            conversation_id: str,
            traceparent: str | None = None,
            request_id: str | None = None,
        ) -> str:
            captured["traceparent"] = traceparent
            captured["request_id"] = request_id
            return "trace-aware output"

        client.app.state.conversation_inference.generate_reply = fake_generate_reply

        response = client.post(
            "/v1/conversations/turn",
            json={"message": "trace this"},
            headers={
                "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
                "x-request-id": "req-route-trace-1",
            },
        )
        assert response.status_code == 200
        assert response.json()["response_text"] == "trace-aware output"
        assert captured["traceparent"] == "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
        assert captured["request_id"] == "req-route-trace-1"


def test_conversation_turn_payload_request_id_takes_precedence_over_header() -> None:
    inference_app = create_app()
    with TestClient(inference_app) as client:
        captured: dict[str, str | None] = {"request_id": None}

        async def fake_generate_reply(
            *,
            user_message: str,
            model_name: str,
            conversation_id: str,
            traceparent: str | None = None,
            request_id: str | None = None,
        ) -> str:
            captured["request_id"] = request_id
            return "payload request id output"

        client.app.state.conversation_inference.generate_reply = fake_generate_reply

        response = client.post(
            "/v1/conversations/turn",
            json={"message": "request id precedence", "request_id": "req-payload-1"},
            headers={"x-request-id": "req-header-1"},
        )
        assert response.status_code == 200
        assert captured["request_id"] == "req-payload-1"


def test_conversation_turn_request_id_replay_is_idempotent() -> None:
    with TestClient(app) as client:
        payload = {"message": "rest replay message", "request_id": "req-rest-replay-1"}

        first = client.post("/v1/conversations/turn", json=payload)
        assert first.status_code == 200
        first_body = first.json()

        second = client.post("/v1/conversations/turn", json=payload)
        assert second.status_code == 200
        second_body = second.json()

        assert second_body["conversation_id"] == first_body["conversation_id"]
        assert second_body["response_text"] == first_body["response_text"]

        conversation = client.get(f"/v1/conversations/{first_body['conversation_id']}")
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert [turn["role"] for turn in turns] == ["user", "assistant"]


def test_conversation_turn_request_id_reuse_with_different_message_returns_409() -> None:
    with TestClient(app) as client:
        first = client.post(
            "/v1/conversations/turn",
            json={"message": "first rest message", "request_id": "req-rest-reuse-1"},
        )
        assert first.status_code == 200

        second = client.post(
            "/v1/conversations/turn",
            json={"message": "second rest message", "request_id": "req-rest-reuse-1"},
        )
        assert second.status_code == 409
        assert second.json()["detail"] == "request_id already used with a different message"


def test_conversation_turn_persists_assistant_model_metadata() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={"message": "persist metadata"},
        )
        assert response.status_code == 200
        conversation_id = response.json()["conversation_id"]

        conversation = client.get(f"/v1/conversations/{conversation_id}")
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert len(turns) >= 2

        assistant_turn = turns[-1]
        assert assistant_turn["role"] == "assistant"
        assert assistant_turn["model_id"] == "personaplex-7b-v1"
        assert assistant_turn["model_version"] == "v1"
        generation_config = assistant_turn["generation_config"]
        assert generation_config["temperature"] >= 0.0
        assert generation_config["max_tokens"] >= 1
        assert generation_config["mode"] in {"mock", "openai_compatible"}
        metadata = assistant_turn["metadata"]
        assert metadata["source"] in {"rest", "rest_cache"}
        assert isinstance(metadata["request_id"], str)
        assert metadata["request_id"]


def test_conversation_turn_returns_502_when_inference_fails() -> None:
    inference_app = create_app()
    with TestClient(inference_app) as client:
        async def broken_generate_reply(
            *,
            user_message: str,
            model_name: str,
            conversation_id: str,
            traceparent: str | None = None,
            request_id: str | None = None,
        ) -> str:
            raise ConversationInferenceError("inference unavailable")

        client.app.state.conversation_inference.generate_reply = broken_generate_reply

        response = client.post(
            "/v1/conversations/turn",
            json={"message": "Hello VoiceForge"},
        )
        assert response.status_code == 502


def test_cors_allows_local_frontend_origin() -> None:
    with TestClient(app) as client:
        response = client.get("/health/live", headers={"Origin": "http://localhost:5173"})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_conversation_turn_requires_api_key_when_configured() -> None:
    secured_app = create_app(settings=Settings(api_keys="dev-secret"))
    with TestClient(secured_app) as client:
        unauthorized = client.post("/v1/conversations/turn", json={"message": "hello"})
        assert unauthorized.status_code == 401

        authorized = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "dev-secret"},
        )
        assert authorized.status_code == 200


def test_conversation_turn_allows_bearer_token() -> None:
    secured_app = create_app(settings=Settings(api_keys="bearer-secret"))
    with TestClient(secured_app) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"Authorization": "Bearer bearer-secret"},
        )
        assert response.status_code == 200


def test_stream_requires_api_key_when_configured() -> None:
    secured_app = create_app(settings=Settings(api_keys="stream-secret"))
    with TestClient(secured_app) as client:
        with client.websocket_connect("/v1/stream/conv-auth") as websocket:
            with pytest.raises(WebSocketDisconnect) as error:
                websocket.receive_json()
        assert error.value.code == 4401


def test_stream_allows_query_api_key_for_browser_clients() -> None:
    secured_app = create_app(settings=Settings(api_keys="stream-secret"))
    with TestClient(secured_app) as client:
        with client.websocket_connect("/v1/stream/conv-auth?api_key=stream-secret") as websocket:
            websocket.send_text(
                json.dumps(
                    {
                        "message": "stream hello",
                        "preferred_models": {"tts": "personaplex-7b-v1"},
                        "switching_strategy": "gradual",
                    }
                )
            )
            start_event = websocket.receive_json()
            assert start_event["event"] == "start"


def test_stream_invalid_json_emits_error_and_keeps_socket_open() -> None:
    with TestClient(app) as client:
        with client.websocket_connect("/v1/stream/conv-invalid-json") as websocket:
            websocket.send_text("{invalid")
            error_event = websocket.receive_json()
            assert error_event["event"] == "error"
            assert error_event["detail"] == "Invalid payload"

            websocket.send_text(
                json.dumps(
                    {
                        "message": "recover after invalid json",
                        "preferred_models": {"tts": "personaplex-7b-v1"},
                    }
                )
            )
            start_event = websocket.receive_json()
            assert start_event["event"] == "start"
            assert start_event["conversation_id"] == "conv-invalid-json"


def test_stream_non_text_frame_emits_error_and_keeps_socket_open() -> None:
    with TestClient(app) as client:
        with client.websocket_connect("/v1/stream/conv-binary-frame") as websocket:
            websocket.send_bytes(b"binary-frame")
            error_event = websocket.receive_json()
            assert error_event["event"] == "error"
            assert error_event["detail"] == "Invalid payload: expected text frame"

            websocket.send_text(json.dumps({"message": "recover after binary frame"}))
            start_event = websocket.receive_json()
            assert start_event["event"] == "start"
            assert start_event["conversation_id"] == "conv-binary-frame"


def test_stream_internal_processing_error_emits_error_and_closes() -> None:
    stream_app = create_app()
    with TestClient(stream_app) as client:
        async def broken_set_models(conversation_id: str, models: dict[str, str]) -> None:
            raise RuntimeError("forced stream failure")

        client.app.state.session_store.set_models = broken_set_models

        with client.websocket_connect("/v1/stream/conv-internal-error") as websocket:
            websocket.send_text(json.dumps({"message": "trigger failure"}))
            error_event = websocket.receive_json()
            assert error_event["event"] == "error"
            assert error_event["detail"] == "Internal stream error"

            with pytest.raises(WebSocketDisconnect) as disconnect:
                websocket.receive_json()
        assert disconnect.value.code == 1011


def test_stream_request_id_replay_avoids_duplicate_turns_after_disconnect() -> None:
    with TestClient(app) as client:
        payload = {"message": "resume this stream", "request_id": "req-retry-1"}

        with client.websocket_connect("/v1/stream/conv-retry") as websocket:
            websocket.send_text(json.dumps(payload))
            start_event = websocket.receive_json()
            assert start_event["event"] == "start"
            assert start_event["request_id"] == "req-retry-1"
            assert start_event["replayed"] is False

            first_chunk = websocket.receive_json()
            assert first_chunk["event"] == "chunk"
            assert first_chunk["request_id"] == "req-retry-1"
            assert first_chunk["index"] == 1
            websocket.close()

        with client.websocket_connect("/v1/stream/conv-retry") as websocket:
            websocket.send_text(json.dumps(payload))
            replayed_events = _collect_stream_events_until_end(websocket)

        assert replayed_events[0]["event"] == "start"
        assert replayed_events[0]["request_id"] == "req-retry-1"
        assert replayed_events[0]["replayed"] is True
        assert replayed_events[-1]["event"] == "end"
        assert replayed_events[-1]["replayed"] is True

        conversation = client.get("/v1/conversations/conv-retry")
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert [turn["role"] for turn in turns] == ["user", "assistant"]


def test_stream_persists_assistant_model_metadata() -> None:
    with TestClient(app) as client:
        with client.websocket_connect("/v1/stream/conv-stream-metadata") as websocket:
            websocket.send_text(json.dumps({"message": "stream metadata", "request_id": "req-stream-meta-1"}))
            _collect_stream_events_until_end(websocket)

        conversation = client.get("/v1/conversations/conv-stream-metadata")
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert len(turns) >= 2

        assistant_turn = turns[-1]
        assert assistant_turn["role"] == "assistant"
        assert assistant_turn["model_id"] == "personaplex-7b-v1"
        assert assistant_turn["model_version"] == "v1"
        generation_config = assistant_turn["generation_config"]
        assert generation_config["temperature"] >= 0.0
        assert generation_config["max_tokens"] >= 1
        assert generation_config["mode"] in {"mock", "openai_compatible"}
        metadata = assistant_turn["metadata"]
        assert metadata["source"] in {"stream", "stream_replay"}
        assert metadata["request_id"]


def test_stream_request_id_reuse_with_different_message_emits_error() -> None:
    with TestClient(app) as client:
        with client.websocket_connect("/v1/stream/conv-reuse") as websocket:
            websocket.send_text(json.dumps({"message": "first", "request_id": "req-dup"}))
            _collect_stream_events_until_end(websocket)

            websocket.send_text(json.dumps({"message": "second", "request_id": "req-dup"}))
            error_event = websocket.receive_json()
            assert error_event["event"] == "error"
            assert error_event["detail"] == "request_id already used with a different message"
            assert error_event["request_id"] == "req-dup"

        conversation = client.get("/v1/conversations/conv-reuse")
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert len(turns) == 2


def test_stream_completed_request_replay_does_not_append_extra_turns() -> None:
    with TestClient(app) as client:
        with client.websocket_connect("/v1/stream/conv-no-dup") as websocket:
            websocket.send_text(json.dumps({"message": "first", "request_id": "req-1"}))
            _collect_stream_events_until_end(websocket)

            websocket.send_text(json.dumps({"message": "second", "request_id": "req-2"}))
            _collect_stream_events_until_end(websocket)

            websocket.send_text(json.dumps({"message": "first", "request_id": "req-1"}))
            replayed_events = _collect_stream_events_until_end(websocket)
            assert replayed_events[0]["replayed"] is True

        conversation = client.get("/v1/conversations/conv-no-dup")
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert [turn["role"] for turn in turns] == ["user", "assistant", "user", "assistant"]


def test_scoped_key_forbidden_on_missing_write_scope() -> None:
    scoped_app = create_app(settings=Settings(api_key_scopes="read-only=read"))
    with TestClient(scoped_app) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "read-only"},
        )
        assert response.status_code == 403


def test_scoped_key_allows_read_endpoint() -> None:
    scoped_app = create_app(settings=Settings(api_key_scopes="reader=read,writer=write"))
    with TestClient(scoped_app) as client:
        turn_response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "writer"},
        )
        assert turn_response.status_code == 200
        conversation_id = turn_response.json()["conversation_id"]

        read_response = client.get(
            f"/v1/conversations/{conversation_id}",
            headers={"x-api-key": "reader"},
        )
        assert read_response.status_code == 200


def test_websocket_forbidden_without_stream_scope() -> None:
    scoped_app = create_app(settings=Settings(api_key_scopes="read-only=read"))
    with TestClient(scoped_app) as client:
        with client.websocket_connect("/v1/stream/conv-auth?api_key=read-only") as websocket:
            with pytest.raises(WebSocketDisconnect) as error:
                websocket.receive_json()
        assert error.value.code == 4403


def test_kid_record_allows_matching_key_id() -> None:
    app_with_kid = create_app(settings=Settings(api_key_records="kid-v1:rot-key-1=write"))
    with TestClient(app_with_kid) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "rot-key-1", "x-api-key-id": "kid-v1"},
        )
        assert response.status_code == 200


def test_kid_record_rejects_mismatched_key_id() -> None:
    app_with_kid = create_app(settings=Settings(api_key_records="kid-v1:rot-key-1=write"))
    with TestClient(app_with_kid) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "rot-key-1", "x-api-key-id": "kid-v2"},
        )
        assert response.status_code == 401


def test_rotated_keys_can_coexist() -> None:
    app_with_rotation = create_app(
        settings=Settings(
            api_key_records="kid-v1:rot-key-1=write,kid-v2:rot-key-2=write",
        )
    )
    with TestClient(app_with_rotation) as client:
        old_key = client.post(
            "/v1/conversations/turn",
            json={"message": "hello old"},
            headers={"x-api-key": "rot-key-1", "x-api-key-id": "kid-v1"},
        )
        new_key = client.post(
            "/v1/conversations/turn",
            json={"message": "hello new"},
            headers={"x-api-key": "rot-key-2", "x-api-key-id": "kid-v2"},
        )
        assert old_key.status_code == 200
        assert new_key.status_code == 200


def test_auth_audit_log_emitted_on_denied_request(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO", logger="voiceforge.auth")
    secured_app = create_app(settings=Settings(api_keys="dev-secret"))
    with TestClient(secured_app) as client:
        response = client.post("/v1/conversations/turn", json={"message": "hello"})
        assert response.status_code == 401

    assert any("auth_http outcome=deny" in record.message for record in caplog.records)


def test_revoked_key_denied_when_configured() -> None:
    revoked_app = create_app(settings=Settings(api_keys="rev-key", api_key_revoked="rev-key"))
    with TestClient(revoked_app) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "rev-key"},
        )
        assert response.status_code == 401


def test_expired_key_denied_when_configured() -> None:
    expired_app = create_app(
        settings=Settings(
            api_keys="exp-key",
            api_key_expires="exp-key=2020-01-01T00:00:00Z",
        )
    )
    with TestClient(expired_app) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "exp-key"},
        )
        assert response.status_code == 401


def test_admin_scope_required_for_runtime_key_updates() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin,kid-writer:writer-key=write",
        )
    )
    with TestClient(app_with_roles) as client:
        forbidden = client.post(
            "/v1/admin/keys/revoke",
            json={"key_id": "kid-writer"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert forbidden.status_code == 403


def test_admin_routes_require_explicit_api_key_configuration() -> None:
    admin_open_app = create_app(
        settings=Settings(
            api_keys="",
            api_key_scopes="",
            api_key_records="",
            api_key_revoked="",
            api_key_expires="",
            user_auth_enabled=False,
        )
    )
    with TestClient(admin_open_app) as client:
        response = client.post(
            "/v1/admin/keys/state",
            json={"key_id": "kid-any"},
        )
        assert response.status_code == 401


def test_admin_selector_rejects_blank_identifier() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin,kid-writer:writer-key=write",
        )
    )
    with TestClient(app_with_roles) as client:
        response = client.post(
            "/v1/admin/keys/state",
            json={"key_id": "   "},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert response.status_code == 422


def test_admin_can_revoke_and_restore_key_at_runtime() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin,kid-writer:writer-key=write",
        )
    )
    with TestClient(app_with_roles) as client:
        baseline = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert baseline.status_code == 200

        revoke = client.post(
            "/v1/admin/keys/revoke",
            json={"key_id": "kid-writer"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert revoke.status_code == 200
        assert revoke.json()["revoked"] is True

        denied = client.post(
            "/v1/conversations/turn",
            json={"message": "hello after revoke"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert denied.status_code == 401

        restore = client.post(
            "/v1/admin/keys/restore",
            json={"key_id": "kid-writer"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert restore.status_code == 200
        assert restore.json()["revoked"] is False

        allowed_again = client.post(
            "/v1/conversations/turn",
            json={"message": "hello after restore"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert allowed_again.status_code == 200


def test_admin_revoke_and_restore_with_api_key_selector_targets_rotated_kid_identity() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin,kid-writer:writer-key=write",
        )
    )
    with TestClient(app_with_roles) as client:
        baseline = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert baseline.status_code == 200

        revoke = client.post(
            "/v1/admin/keys/revoke",
            json={"api_key": "writer-key"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert revoke.status_code == 200
        assert revoke.json()["identifier"] == "kid:kid-writer"
        assert revoke.json()["revoked"] is True

        denied = client.post(
            "/v1/conversations/turn",
            json={"message": "hello after revoke"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert denied.status_code == 401

        restore = client.post(
            "/v1/admin/keys/restore",
            json={"api_key": "writer-key"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert restore.status_code == 200
        assert restore.json()["identifier"] == "kid:kid-writer"
        assert restore.json()["revoked"] is False

        allowed_again = client.post(
            "/v1/conversations/turn",
            json={"message": "hello after restore"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert allowed_again.status_code == 200


def test_admin_can_set_and_clear_expiration_runtime() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin,kid-writer:writer-key=write",
        )
    )
    with TestClient(app_with_roles) as client:
        expire = client.post(
            "/v1/admin/keys/expire",
            json={"key_id": "kid-writer", "expires_at": "2020-01-01T00:00:00Z"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert expire.status_code == 200

        denied = client.post(
            "/v1/conversations/turn",
            json={"message": "hello expired"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert denied.status_code == 401

        clear = client.request(
            "DELETE",
            "/v1/admin/keys/expire",
            json={"key_id": "kid-writer"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert clear.status_code == 200

        allowed = client.post(
            "/v1/conversations/turn",
            json={"message": "hello unexpired"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert allowed.status_code == 200


def test_admin_expire_and_clear_with_api_key_selector_targets_rotated_kid_identity() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin,kid-writer:writer-key=write",
        )
    )
    with TestClient(app_with_roles) as client:
        baseline = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert baseline.status_code == 200

        expire = client.post(
            "/v1/admin/keys/expire",
            json={"api_key": "writer-key", "expires_at": "2020-01-01T00:00:00Z"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert expire.status_code == 200
        assert expire.json()["identifier"] == "kid:kid-writer"

        denied = client.post(
            "/v1/conversations/turn",
            json={"message": "hello expired"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert denied.status_code == 401

        clear = client.request(
            "DELETE",
            "/v1/admin/keys/expire",
            json={"api_key": "writer-key"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert clear.status_code == 200
        assert clear.json()["identifier"] == "kid:kid-writer"

        allowed = client.post(
            "/v1/conversations/turn",
            json={"message": "hello restored"},
            headers={"x-api-key": "writer-key", "x-api-key-id": "kid-writer"},
        )
        assert allowed.status_code == 200


def test_admin_state_endpoint_reports_runtime_flags() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin,kid-writer:writer-key=write",
        )
    )
    with TestClient(app_with_roles) as client:
        baseline = client.post(
            "/v1/admin/keys/state",
            json={"key_id": "kid-writer"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert baseline.status_code == 200
        assert baseline.json()["revoked"] is False
        assert baseline.json()["expired"] is False

        revoke = client.post(
            "/v1/admin/keys/revoke",
            json={"key_id": "kid-writer"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert revoke.status_code == 200

        after_revoke = client.post(
            "/v1/admin/keys/state",
            json={"key_id": "kid-writer"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert after_revoke.status_code == 200
        assert after_revoke.json()["revoked"] is True


def test_admin_state_uses_key_id_policy_when_payload_identifiers_conflict() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records=(
                "kid-admin:admin-key=admin,"
                "kid-writer:writer-key=write,"
                "kid-reader:reader-key=write"
            ),
            api_key_revoked="kid-reader",
        )
    )
    with TestClient(app_with_roles) as client:
        response = client.post(
            "/v1/admin/keys/state",
            json={"api_key": "writer-key", "key_id": "kid-reader"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert response.status_code == 200
        assert response.json()["identifier"] == "kid:kid-reader"
        assert response.json()["revoked"] is True


def test_admin_audit_log_emitted_on_key_revoke(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO", logger="voiceforge.admin.audit")
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin,kid-writer:writer-key=write",
        )
    )
    with TestClient(app_with_roles) as client:
        response = client.post(
            "/v1/admin/keys/revoke",
            json={"key_id": "kid-writer"},
            headers={"x-api-key": "admin-key", "x-api-key-id": "kid-admin"},
        )
        assert response.status_code == 200

    assert any("admin_audit action=keys.revoke" in record.message for record in caplog.records)


def test_admin_can_create_runtime_key_and_list_it() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin",
        )
    )
    admin_headers = {"x-api-key": "admin-key", "x-api-key-id": "kid-admin"}

    with TestClient(app_with_roles) as client:
        created = client.post(
            "/v1/admin/keys/create",
            json={"key_id": "kid-runtime-1", "scopes": ["write", "read"]},
            headers=admin_headers,
        )
        assert created.status_code == 201
        created_payload = created.json()
        assert created_payload["key_id"] == "kid-runtime-1"
        assert "write" in created_payload["scopes"]
        runtime_api_key = created_payload["api_key"]
        assert isinstance(runtime_api_key, str) and runtime_api_key.startswith("vfk_")

        runtime_turn = client.post(
            "/v1/conversations/turn",
            json={"message": "runtime key write"},
            headers={"x-api-key": runtime_api_key, "x-api-key-id": "kid-runtime-1"},
        )
        assert runtime_turn.status_code == 200

        listed = client.get("/v1/admin/keys", headers=admin_headers)
        assert listed.status_code == 200
        items = listed.json()["items"]
        runtime_item = next(item for item in items if item["identifier"] == "kid:kid-runtime-1")
        assert runtime_item["revoked"] is False
        assert "write" in runtime_item["scopes"]


def test_admin_create_key_rejects_duplicate_key_id() -> None:
    app_with_roles = create_app(
        settings=Settings(
            api_key_records="kid-admin:admin-key=admin",
        )
    )
    admin_headers = {"x-api-key": "admin-key", "x-api-key-id": "kid-admin"}

    with TestClient(app_with_roles) as client:
        first = client.post(
            "/v1/admin/keys/create",
            json={"key_id": "kid-runtime-dup", "scopes": ["read"]},
            headers=admin_headers,
        )
        assert first.status_code == 201

        second = client.post(
            "/v1/admin/keys/create",
            json={"key_id": "kid-runtime-dup", "scopes": ["write"]},
            headers=admin_headers,
        )
        assert second.status_code == 409
        assert "already exists" in second.json()["detail"]


def test_user_auth_login_and_http_access() -> None:
    user_auth_app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="demo@voiceforge.ai:demo-pass",
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(user_auth_app) as client:
        unauthorized = client.post("/v1/conversations/turn", json={"message": "hello"})
        assert unauthorized.status_code == 401

        login = client.post(
            "/v1/auth/login",
            json={"email": "demo@voiceforge.ai", "password": "demo-pass"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]

        me = client.get(
            "/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me.status_code == 200
        assert me.json()["email"] == "demo@voiceforge.ai"

        authorized = client.post(
            "/v1/conversations/turn",
            json={"message": "hello"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert authorized.status_code == 200


def test_user_auth_websocket_requires_and_accepts_token() -> None:
    user_auth_app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="demo@voiceforge.ai:demo-pass",
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(user_auth_app) as client:
        with client.websocket_connect("/v1/stream/conv-user-auth") as websocket:
            with pytest.raises(WebSocketDisconnect) as error:
                websocket.receive_json()
        assert error.value.code == 4401

        login = client.post(
            "/v1/auth/login",
            json={"email": "demo@voiceforge.ai", "password": "demo-pass"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]

        with client.websocket_connect(f"/v1/stream/conv-user-auth?access_token={token}") as websocket:
            websocket.send_text(json.dumps({"message": "stream hello"}))
            start_event = websocket.receive_json()
            assert start_event["event"] == "start"


def test_user_auth_conversation_isolation_by_owner() -> None:
    user_auth_app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="user1@voiceforge.ai:pass-1,user2@voiceforge.ai:pass-2",
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(user_auth_app) as client:
        login_1 = client.post(
            "/v1/auth/login",
            json={"email": "user1@voiceforge.ai", "password": "pass-1"},
        )
        login_2 = client.post(
            "/v1/auth/login",
            json={"email": "user2@voiceforge.ai", "password": "pass-2"},
        )
        assert login_1.status_code == 200
        assert login_2.status_code == 200
        token_1 = login_1.json()["access_token"]
        token_2 = login_2.json()["access_token"]

        create = client.post(
            "/v1/conversations/turn",
            json={"message": "owner one"},
            headers={"Authorization": f"Bearer {token_1}"},
        )
        assert create.status_code == 200
        conversation_id = create.json()["conversation_id"]

        forbidden_read = client.get(
            f"/v1/conversations/{conversation_id}",
            headers={"Authorization": f"Bearer {token_2}"},
        )
        assert forbidden_read.status_code == 404


def test_user_auth_refresh_and_logout_flow() -> None:
    user_auth_app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="demo@voiceforge.ai:demo-pass",
            user_auth_token_ttl_seconds=300,
            user_auth_refresh_token_ttl_seconds=3600,
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(user_auth_app) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "demo@voiceforge.ai", "password": "demo-pass"},
        )
        assert login.status_code == 200
        assert "voiceforge_refresh_token" in login.cookies

        refreshed = client.post("/v1/auth/refresh")
        assert refreshed.status_code == 200
        new_access = refreshed.json()["access_token"]
        assert isinstance(new_access, str) and new_access

        me = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {new_access}"})
        assert me.status_code == 200
        assert me.json()["email"] == "demo@voiceforge.ai"

        logout = client.post("/v1/auth/logout")
        assert logout.status_code == 200

        refresh_after_logout = client.post("/v1/auth/refresh")
        assert refresh_after_logout.status_code == 401


def test_user_auth_register_creates_session_and_rejects_duplicate_email() -> None:
    user_auth_app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="",
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(user_auth_app) as client:
        register = client.post(
            "/v1/auth/register",
            json={"email": "new@voiceforge.ai", "password": "password123"},
        )
        assert register.status_code == 201
        payload = register.json()
        assert payload["user"]["email"] == "new@voiceforge.ai"
        assert isinstance(payload["access_token"], str) and payload["access_token"]
        assert "voiceforge_refresh_token" in register.cookies

        me = client.get(
            "/v1/auth/me",
            headers={"Authorization": f"Bearer {payload['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["email"] == "new@voiceforge.ai"

        duplicate = client.post(
            "/v1/auth/register",
            json={"email": "new@voiceforge.ai", "password": "password123"},
        )
        assert duplicate.status_code == 409


def test_list_conversations_returns_owner_scoped_recent_items() -> None:
    user_auth_app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="demo@voiceforge.ai:demo-pass",
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(user_auth_app) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "demo@voiceforge.ai", "password": "demo-pass"},
        )
        assert login.status_code == 200
        access_token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        first = client.post("/v1/conversations/turn", json={"message": "first chat"}, headers=headers)
        second = client.post("/v1/conversations/turn", json={"message": "second chat"}, headers=headers)
        assert first.status_code == 200
        assert second.status_code == 200

        listed = client.get("/v1/conversations?limit=5", headers=headers)
        assert listed.status_code == 200
        conversations = listed.json()["conversations"]
        assert len(conversations) >= 2
        assert conversations[0]["title"] in {"second chat", "first chat"}


def test_delete_conversation_enforces_owner_and_removes_record() -> None:
    user_auth_app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="user1@voiceforge.ai:pass-1,user2@voiceforge.ai:pass-2",
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(user_auth_app) as client:
        login_1 = client.post(
            "/v1/auth/login",
            json={"email": "user1@voiceforge.ai", "password": "pass-1"},
        )
        login_2 = client.post(
            "/v1/auth/login",
            json={"email": "user2@voiceforge.ai", "password": "pass-2"},
        )
        assert login_1.status_code == 200
        assert login_2.status_code == 200
        token_1 = login_1.json()["access_token"]
        token_2 = login_2.json()["access_token"]
        headers_1 = {"Authorization": f"Bearer {token_1}"}
        headers_2 = {"Authorization": f"Bearer {token_2}"}

        created = client.post(
            "/v1/conversations/turn",
            json={"message": "delete me"},
            headers=headers_1,
        )
        assert created.status_code == 200
        conversation_id = created.json()["conversation_id"]

        forbidden = client.delete(f"/v1/conversations/{conversation_id}", headers=headers_2)
        assert forbidden.status_code == 404

        deleted = client.delete(f"/v1/conversations/{conversation_id}", headers=headers_1)
        assert deleted.status_code == 200
        assert deleted.json() == {"ok": True, "conversation_id": conversation_id}

        missing = client.get(f"/v1/conversations/{conversation_id}", headers=headers_1)
        assert missing.status_code == 404


def test_delete_conversation_in_open_mode_without_auth() -> None:
    open_app = create_app(
        settings=Settings(
            user_auth_enabled=False,
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(open_app) as client:
        created = client.post(
            "/v1/conversations/turn",
            json={"message": "open delete"},
        )
        assert created.status_code == 200
        conversation_id = created.json()["conversation_id"]

        deleted = client.delete(f"/v1/conversations/{conversation_id}")
        assert deleted.status_code == 200
        assert deleted.json() == {"ok": True, "conversation_id": conversation_id}

        missing = client.get(f"/v1/conversations/{conversation_id}")
        assert missing.status_code == 404


def test_rate_limit_returns_429_when_threshold_exceeded() -> None:
    limited_app = create_app(
        settings=Settings(
            rate_limit_enabled=True,
            rate_limit_requests=2,
            rate_limit_window_seconds=60,
        )
    )
    with TestClient(limited_app) as client:
        first = client.get("/health/live")
        second = client.get("/health/live")
        third = client.get("/health/live")
        assert first.status_code == 200
        assert second.status_code == 200
        assert third.status_code == 200

        # Use a non-health route to verify limiter enforcement.
        a = client.post("/v1/conversations/turn", json={"message": "one"})
        b = client.post("/v1/conversations/turn", json={"message": "two"})
        c = client.post("/v1/conversations/turn", json={"message": "three"})
        assert a.status_code == 200
        assert b.status_code == 200
        assert c.status_code == 429


def test_rate_limit_tracks_api_keys_independently() -> None:
    keyed_limiter_app = create_app(
        settings=Settings(
            rate_limit_enabled=True,
            rate_limit_requests=1,
            rate_limit_window_seconds=60,
            rate_limit_per_api_key=True,
        )
    )
    with TestClient(keyed_limiter_app) as client:
        first_a = client.post(
            "/v1/conversations/turn",
            json={"message": "from key A"},
            headers={"x-api-key": "key-a"},
        )
        first_b = client.post(
            "/v1/conversations/turn",
            json={"message": "from key B"},
            headers={"x-api-key": "key-b"},
        )
        second_a = client.post(
            "/v1/conversations/turn",
            json={"message": "from key A second"},
            headers={"x-api-key": "key-a"},
        )
        assert first_a.status_code == 200
        assert first_b.status_code == 200
        assert second_a.status_code == 429


def test_conversation_turn_sanitizes_control_chars_and_html() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/v1/conversations/turn",
            json={"message": "hello <script>alert('x')</script>\u0000"},
        )
        assert response.status_code == 200
        conversation_id = response.json()["conversation_id"]

        conversation = client.get(f"/v1/conversations/{conversation_id}")
        assert conversation.status_code == 200
        user_turn = conversation.json()["turns"][0]
        assert user_turn["role"] == "user"
        assert "\u0000" not in user_turn["text"]
        assert "<script>" not in user_turn["text"]
        assert "&lt;script&gt;" in user_turn["text"]


def test_user_auth_export_and_delete_data_flow() -> None:
    user_auth_app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="demo@voiceforge.ai:demo-pass",
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(user_auth_app) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "demo@voiceforge.ai", "password": "demo-pass"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        create = client.post("/v1/conversations/turn", json={"message": "gdpr seed"}, headers=headers)
        assert create.status_code == 200

        export = client.get("/v1/auth/export-data", headers=headers)
        assert export.status_code == 200
        payload = export.json()
        assert payload["user"]["email"] == "demo@voiceforge.ai"
        assert len(payload["conversations"]) >= 1

        delete_response = client.delete("/v1/auth/delete-data", headers=headers)
        assert delete_response.status_code == 200
        assert delete_response.json()["deleted_user"] is True
        assert delete_response.json()["deleted_conversations"] >= 1

        me = client.get("/v1/auth/me", headers=headers)
        assert me.status_code == 401
