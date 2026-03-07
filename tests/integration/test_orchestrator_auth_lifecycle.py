import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.main import create_app


def _headers(api_key: str, key_id: str) -> dict[str, str]:
    return {
        "x-api-key": api_key,
        "x-api-key-id": key_id,
    }


def _stream_once(client: TestClient, url: str, message: str) -> list[str]:
    events: list[str] = []
    with client.websocket_connect(url) as websocket:
        websocket.send_text(json.dumps({"message": message}))
        for _ in range(20):
            event = websocket.receive_json()
            event_name = event["event"]
            events.append(event_name)
            if event_name == "end":
                break
    return events


def test_admin_revocation_blocks_and_restore_recovers_stream_access() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-admin:admin-key=admin,"
                "kid-writer:writer-key=write,"
                "kid-reader:reader-key=read,"
                "kid-stream:stream-key=stream"
            ),
        )
    )

    admin_headers = _headers("admin-key", "kid-admin")
    writer_headers = _headers("writer-key", "kid-writer")
    reader_headers = _headers("reader-key", "kid-reader")
    stream_url = "/v1/stream/conv-auth-lifecycle?api_key=stream-key&api_key_id=kid-stream"

    with TestClient(app) as client:
        turn = client.post(
            "/v1/conversations/turn",
            json={"message": "initial message"},
            headers=writer_headers,
        )
        assert turn.status_code == 200
        conversation_id = turn.json()["conversation_id"]

        initial_session = client.get(
            f"/v1/conversations/{conversation_id}",
            headers=reader_headers,
        )
        assert initial_session.status_code == 200
        assert len(initial_session.json()["turns"]) == 2

        events = _stream_once(
            client,
            f"/v1/stream/{conversation_id}?api_key=stream-key&api_key_id=kid-stream",
            "stream before revoke",
        )
        assert events[0] == "start"
        assert "chunk" in events
        assert events[-1] == "end"

        post_stream_session = client.get(
            f"/v1/conversations/{conversation_id}",
            headers=reader_headers,
        )
        assert post_stream_session.status_code == 200
        assert len(post_stream_session.json()["turns"]) >= 4

        revoke = client.post(
            "/v1/admin/keys/revoke",
            json={"key_id": "kid-stream"},
            headers=admin_headers,
        )
        assert revoke.status_code == 200
        assert revoke.json()["revoked"] is True

        revoked_state = client.post(
            "/v1/admin/keys/state",
            json={"key_id": "kid-stream"},
            headers=admin_headers,
        )
        assert revoked_state.status_code == 200
        assert revoked_state.json()["revoked"] is True

        with client.websocket_connect(stream_url) as websocket:
            with pytest.raises(WebSocketDisconnect) as disconnect:
                websocket.receive_json()
        assert disconnect.value.code == 4401

        restore = client.post(
            "/v1/admin/keys/restore",
            json={"key_id": "kid-stream"},
            headers=admin_headers,
        )
        assert restore.status_code == 200
        assert restore.json()["revoked"] is False

        restored_state = client.post(
            "/v1/admin/keys/state",
            json={"key_id": "kid-stream"},
            headers=admin_headers,
        )
        assert restored_state.status_code == 200
        assert restored_state.json()["revoked"] is False

        events_after_restore = _stream_once(client, stream_url, "stream after restore")
        assert events_after_restore[0] == "start"
        assert "chunk" in events_after_restore
        assert events_after_restore[-1] == "end"


def test_admin_expiration_blocks_and_clear_recovers_access() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-admin:admin-key=admin,"
                "kid-writer:writer-key=write,"
                "kid-stream:stream-key=stream"
            ),
        )
    )

    admin_headers = _headers("admin-key", "kid-admin")
    writer_headers = _headers("writer-key", "kid-writer")
    stream_url = "/v1/stream/conv-exp-lifecycle?api_key=stream-key&api_key_id=kid-stream"

    with TestClient(app) as client:
        baseline_turn = client.post(
            "/v1/conversations/turn",
            json={"message": "baseline write"},
            headers=writer_headers,
        )
        assert baseline_turn.status_code == 200

        baseline_events = _stream_once(client, stream_url, "baseline stream")
        assert baseline_events[0] == "start"
        assert baseline_events[-1] == "end"

        expire = client.post(
            "/v1/admin/keys/expire",
            json={"key_id": "kid-stream", "expires_at": "2020-01-01T00:00:00Z"},
            headers=admin_headers,
        )
        assert expire.status_code == 200

        expired_state = client.post(
            "/v1/admin/keys/state",
            json={"key_id": "kid-stream"},
            headers=admin_headers,
        )
        assert expired_state.status_code == 200
        assert expired_state.json()["expired"] is True
        assert expired_state.json()["expires_at"] == "2020-01-01T00:00:00Z"

        with client.websocket_connect(stream_url) as websocket:
            with pytest.raises(WebSocketDisconnect) as disconnect:
                websocket.receive_json()
        assert disconnect.value.code == 4401

        writer_expire = client.post(
            "/v1/admin/keys/expire",
            json={"key_id": "kid-writer", "expires_at": "2020-01-01T00:00:00Z"},
            headers=admin_headers,
        )
        assert writer_expire.status_code == 200

        denied_write = client.post(
            "/v1/conversations/turn",
            json={"message": "write should fail"},
            headers=writer_headers,
        )
        assert denied_write.status_code == 401

        clear_stream = client.request(
            "DELETE",
            "/v1/admin/keys/expire",
            json={"key_id": "kid-stream"},
            headers=admin_headers,
        )
        assert clear_stream.status_code == 200

        clear_writer = client.request(
            "DELETE",
            "/v1/admin/keys/expire",
            json={"key_id": "kid-writer"},
            headers=admin_headers,
        )
        assert clear_writer.status_code == 200

        recovered_stream_events = _stream_once(client, stream_url, "stream after clear")
        assert recovered_stream_events[0] == "start"
        assert recovered_stream_events[-1] == "end"

        recovered_write = client.post(
            "/v1/conversations/turn",
            json={"message": "write restored"},
            headers=writer_headers,
        )
        assert recovered_write.status_code == 200
