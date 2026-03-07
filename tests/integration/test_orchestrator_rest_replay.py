from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _headers(api_key: str, key_id: str) -> dict[str, str]:
    return {
        "x-api-key": api_key,
        "x-api-key-id": key_id,
    }


def test_rest_request_id_replay_is_idempotent_without_client_conversation_id() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-reader:reader-key=read,"
                "kid-writer:writer-key=write"
            ),
        )
    )
    request_id = "req-integration-rest-replay-1"
    writer_headers = _headers("writer-key", "kid-writer")
    reader_headers = _headers("reader-key", "kid-reader")

    with TestClient(app) as client:
        first = client.post(
            "/v1/conversations/turn",
            json={"message": "rest integration replay", "request_id": request_id},
            headers=writer_headers,
        )
        assert first.status_code == 200
        first_body = first.json()

        second = client.post(
            "/v1/conversations/turn",
            json={"message": "rest integration replay", "request_id": request_id},
            headers=writer_headers,
        )
        assert second.status_code == 200
        second_body = second.json()
        assert second_body["conversation_id"] == first_body["conversation_id"]
        assert second_body["response_text"] == first_body["response_text"]

        conversation = client.get(
            f"/v1/conversations/{first_body['conversation_id']}",
            headers=reader_headers,
        )
        assert conversation.status_code == 200
        turns = conversation.json()["turns"]
        assert [turn["role"] for turn in turns] == ["user", "assistant"]


def test_rest_request_id_reuse_with_different_message_returns_409() -> None:
    app = create_app(
        settings=Settings(
            api_key_records="kid-writer:writer-key=write",
        )
    )
    request_id = "req-integration-rest-reuse-1"
    writer_headers = _headers("writer-key", "kid-writer")

    with TestClient(app) as client:
        first = client.post(
            "/v1/conversations/turn",
            json={"message": "first integration rest", "request_id": request_id},
            headers=writer_headers,
        )
        assert first.status_code == 200

        second = client.post(
            "/v1/conversations/turn",
            json={"message": "second integration rest", "request_id": request_id},
            headers=writer_headers,
        )
        assert second.status_code == 409
        assert second.json()["detail"] == "request_id already used with a different message"
