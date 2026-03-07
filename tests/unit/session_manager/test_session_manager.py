from fastapi.testclient import TestClient

from voiceforge_session.main import Settings, create_app


def test_session_crud_and_stream_request_roundtrip() -> None:
    app = create_app(
        settings=Settings(
            redis_url="redis://localhost:1/0",
            fail_open=True,
            ttl_seconds=3600,
        )
    )

    with TestClient(app) as client:
        created = client.post(
            "/sessions",
            json={
                "session_id": "s-1",
                "conversation_id": "c-1",
                "owner": "user@example.com",
                "org_id": "org-1",
                "default_models": {"conversation": "personaplex-7b-v1"},
            },
        )
        assert created.status_code == 200
        payload = created.json()
        assert payload["session_id"] == "s-1"
        assert payload["conversation_id"] == "c-1"
        assert payload["owner"] == "user@example.com"

        fetched = client.get("/sessions/s-1")
        assert fetched.status_code == 200

        updated = client.put("/sessions/s-1", json={"title": "Test Session"})
        assert updated.status_code == 200
        assert updated.json()["title"] == "Test Session"

        append_turn = client.post("/sessions/s-1/turns", json={"role": "user", "text": "hello"})
        assert append_turn.status_code == 200
        assert len(append_turn.json()["turns"]) == 1

        set_stream = client.put(
            "/sessions/s-1/stream-requests/r-1",
            json={"payload": {"status": "completed", "response_text": "ok"}},
        )
        assert set_stream.status_code == 200

        get_stream = client.get("/sessions/s-1/stream-requests/r-1")
        assert get_stream.status_code == 200
        assert get_stream.json()["status"] == "completed"

        set_request = client.put(
            "/sessions/s-1/requests/r-rest-1",
            json={"payload": {"status": "completed", "response_text": "ok-rest"}},
        )
        assert set_request.status_code == 200

        get_request = client.get("/sessions/s-1/requests/r-rest-1")
        assert get_request.status_code == 200
        assert get_request.json()["status"] == "completed"
        assert get_request.json()["response_text"] == "ok-rest"

        deleted = client.delete("/sessions/s-1")
        assert deleted.status_code == 200

        missing = client.get("/sessions/s-1")
        assert missing.status_code == 404


def test_owner_export_and_delete() -> None:
    app = create_app(
        settings=Settings(
            redis_url="redis://localhost:1/0",
            fail_open=True,
            ttl_seconds=3600,
        )
    )

    with TestClient(app) as client:
        client.post(
            "/sessions",
            json={
                "session_id": "s-owner-1",
                "owner": "owner@example.com",
                "default_models": {},
            },
        )
        client.post(
            "/sessions",
            json={
                "session_id": "s-owner-2",
                "owner": "owner@example.com",
                "default_models": {},
            },
        )

        exported = client.get("/sessions/owner/owner@example.com")
        assert exported.status_code == 200
        assert exported.json()["count"] == 2

        deleted = client.delete("/sessions/owner/owner@example.com")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] == 2
