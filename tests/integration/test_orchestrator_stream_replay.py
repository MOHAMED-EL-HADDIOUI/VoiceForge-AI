import json

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _headers(api_key: str, key_id: str) -> dict[str, str]:
    return {
        "x-api-key": api_key,
        "x-api-key-id": key_id,
    }


def test_stream_request_id_replay_after_disconnect_is_idempotent() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-reader:reader-key=read,"
                "kid-stream:stream-key=stream"
            ),
        )
    )

    conversation_id = "conv-integration-replay"
    request_id = "req-integration-replay-1"
    message = "integration replay message"
    stream_url = (
        f"/v1/stream/{conversation_id}"
        "?api_key=stream-key&api_key_id=kid-stream"
    )

    with TestClient(app) as client:
        with client.websocket_connect(stream_url) as websocket:
            websocket.send_text(
                json.dumps(
                    {
                        "message": message,
                        "request_id": request_id,
                    }
                )
            )

            first_start = websocket.receive_json()
            assert first_start["event"] == "start"
            assert first_start["request_id"] == request_id
            assert first_start["replayed"] is False

            first_chunk = websocket.receive_json()
            assert first_chunk["event"] == "chunk"
            assert first_chunk["request_id"] == request_id
            assert first_chunk["index"] == 1

            websocket.close()

        replayed_events: list[dict[str, object]] = []
        with client.websocket_connect(stream_url) as websocket:
            websocket.send_text(
                json.dumps(
                    {
                        "message": message,
                        "request_id": request_id,
                    }
                )
            )

            for _ in range(40):
                event = websocket.receive_json()
                replayed_events.append(event)
                if event["event"] == "end":
                    break

        assert replayed_events
        assert replayed_events[0]["event"] == "start"
        assert replayed_events[0]["request_id"] == request_id
        assert replayed_events[0]["replayed"] is True

        assert any(event["event"] == "chunk" for event in replayed_events)
        assert replayed_events[-1]["event"] == "end"
        assert replayed_events[-1]["request_id"] == request_id
        assert replayed_events[-1]["replayed"] is True

        conversation = client.get(
            f"/v1/conversations/{conversation_id}",
            headers=_headers("reader-key", "kid-reader"),
        )
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert [turn["role"] for turn in turns] == ["user", "assistant"]


def test_stream_in_progress_replay_persists_assistant_turn_once() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-reader:reader-key=read,"
                "kid-stream:stream-key=stream"
            ),
        )
    )

    conversation_id = "conv-integration-inprogress-replay"
    request_id = "req-integration-inprogress-1"
    message = "integration in-progress replay message"
    stream_url = (
        f"/v1/stream/{conversation_id}"
        "?api_key=stream-key&api_key_id=kid-stream"
    )
    reader_headers = _headers("reader-key", "kid-reader")

    with TestClient(app) as client:
        with client.websocket_connect(stream_url) as websocket:
            websocket.send_text(
                json.dumps(
                    {
                        "message": message,
                        "request_id": request_id,
                    }
                )
            )

            start_event = websocket.receive_json()
            assert start_event["event"] == "start"
            assert start_event["request_id"] == request_id
            assert start_event["replayed"] is False

            first_chunk = websocket.receive_json()
            assert first_chunk["event"] == "chunk"
            assert first_chunk["request_id"] == request_id
            assert first_chunk["index"] == 1

            websocket.close()

        partial_conversation = client.get(
            f"/v1/conversations/{conversation_id}",
            headers=reader_headers,
        )
        assert partial_conversation.status_code == 200
        partial_turns = partial_conversation.json()["turns"]
        assert [turn["role"] for turn in partial_turns] == ["user"]

        with client.websocket_connect(stream_url) as websocket:
            websocket.send_text(
                json.dumps(
                    {
                        "message": message,
                        "request_id": request_id,
                    }
                )
            )

            replay_events: list[dict[str, object]] = []
            for _ in range(40):
                event = websocket.receive_json()
                replay_events.append(event)
                if event["event"] == "end":
                    break

        assert replay_events
        assert replay_events[0]["event"] == "start"
        assert replay_events[0]["request_id"] == request_id
        assert replay_events[0]["replayed"] is True
        assert replay_events[-1]["event"] == "end"
        assert replay_events[-1]["request_id"] == request_id
        assert replay_events[-1]["replayed"] is True

        final_conversation = client.get(
            f"/v1/conversations/{conversation_id}",
            headers=reader_headers,
        )
        assert final_conversation.status_code == 200
        final_turns = final_conversation.json()["turns"]
        assert [turn["role"] for turn in final_turns] == ["user", "assistant"]


def test_stream_request_id_reuse_with_different_message_emits_error() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-reader:reader-key=read,"
                "kid-stream:stream-key=stream"
            ),
        )
    )

    conversation_id = "conv-integration-reuse"
    request_id = "req-integration-reuse-1"
    stream_url = (
        f"/v1/stream/{conversation_id}"
        "?api_key=stream-key&api_key_id=kid-stream"
    )

    with TestClient(app) as client:
        with client.websocket_connect(stream_url) as websocket:
            websocket.send_text(
                json.dumps(
                    {
                        "message": "first integration message",
                        "request_id": request_id,
                    }
                )
            )

            first_events: list[dict[str, object]] = []
            for _ in range(40):
                event = websocket.receive_json()
                first_events.append(event)
                if event["event"] == "end":
                    break

            assert first_events
            assert first_events[0]["event"] == "start"
            assert first_events[0]["replayed"] is False
            assert first_events[-1]["event"] == "end"

            websocket.send_text(
                json.dumps(
                    {
                        "message": "second integration message",
                        "request_id": request_id,
                    }
                )
            )
            error_event = websocket.receive_json()
            assert error_event["event"] == "error"
            assert error_event["detail"] == "request_id already used with a different message"
            assert error_event["request_id"] == request_id

        conversation = client.get(
            f"/v1/conversations/{conversation_id}",
            headers=_headers("reader-key", "kid-reader"),
        )
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert [turn["role"] for turn in turns] == ["user", "assistant"]


def test_stream_completed_request_replay_after_newer_turns_is_non_persistent() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-reader:reader-key=read,"
                "kid-stream:stream-key=stream"
            ),
        )
    )

    conversation_id = "conv-integration-completed-replay"
    first_request_id = "req-integration-completed-1"
    second_request_id = "req-integration-completed-2"
    stream_url = (
        f"/v1/stream/{conversation_id}"
        "?api_key=stream-key&api_key_id=kid-stream"
    )

    with TestClient(app) as client:
        with client.websocket_connect(stream_url) as websocket:
            websocket.send_text(
                json.dumps(
                    {
                        "message": "first completed message",
                        "request_id": first_request_id,
                    }
                )
            )

            first_events: list[dict[str, object]] = []
            for _ in range(40):
                event = websocket.receive_json()
                first_events.append(event)
                if event["event"] == "end":
                    break

            assert first_events
            assert first_events[0]["event"] == "start"
            assert first_events[0]["request_id"] == first_request_id
            assert first_events[0]["replayed"] is False
            assert first_events[-1]["event"] == "end"

            websocket.send_text(
                json.dumps(
                    {
                        "message": "second completed message",
                        "request_id": second_request_id,
                    }
                )
            )

            second_events: list[dict[str, object]] = []
            for _ in range(40):
                event = websocket.receive_json()
                second_events.append(event)
                if event["event"] == "end":
                    break

            assert second_events
            assert second_events[0]["event"] == "start"
            assert second_events[0]["request_id"] == second_request_id
            assert second_events[0]["replayed"] is False
            assert second_events[-1]["event"] == "end"

            websocket.send_text(
                json.dumps(
                    {
                        "message": "first completed message",
                        "request_id": first_request_id,
                    }
                )
            )

            replayed_events: list[dict[str, object]] = []
            for _ in range(40):
                event = websocket.receive_json()
                replayed_events.append(event)
                if event["event"] == "end":
                    break

            assert replayed_events
            assert replayed_events[0]["event"] == "start"
            assert replayed_events[0]["request_id"] == first_request_id
            assert replayed_events[0]["replayed"] is True
            assert replayed_events[-1]["event"] == "end"
            assert replayed_events[-1]["request_id"] == first_request_id
            assert replayed_events[-1]["replayed"] is True

        conversation = client.get(
            f"/v1/conversations/{conversation_id}",
            headers=_headers("reader-key", "kid-reader"),
        )
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert [turn["role"] for turn in turns] == ["user", "assistant", "user", "assistant"]
