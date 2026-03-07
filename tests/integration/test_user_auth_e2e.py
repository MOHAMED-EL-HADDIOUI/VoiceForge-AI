from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_user_auth_e2e_login_chat_list_refresh_logout() -> None:
    app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="e2e@voiceforge.ai:e2e-pass",
            user_auth_db_path=":memory:",
            user_auth_token_ttl_seconds=300,
            user_auth_refresh_token_ttl_seconds=3600,
            rate_limit_enabled=True,
            rate_limit_requests=100,
            rate_limit_window_seconds=60,
        )
    )
    with TestClient(app) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "e2e@voiceforge.ai", "password": "e2e-pass"},
        )
        assert login.status_code == 200
        access_token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        turn = client.post("/v1/conversations/turn", json={"message": "hello e2e"}, headers=headers)
        assert turn.status_code == 200
        conversation_id = turn.json()["conversation_id"]

        listing = client.get("/v1/conversations", headers=headers)
        assert listing.status_code == 200
        assert any(
            item["conversation_id"] == conversation_id for item in listing.json()["conversations"]
        )

        refreshed = client.post("/v1/auth/refresh")
        assert refreshed.status_code == 200
        refreshed_access_token = refreshed.json()["access_token"]
        refreshed_headers = {"Authorization": f"Bearer {refreshed_access_token}"}

        get_conversation = client.get(f"/v1/conversations/{conversation_id}", headers=refreshed_headers)
        assert get_conversation.status_code == 200

        logout = client.post("/v1/auth/logout")
        assert logout.status_code == 200

        refresh_after_logout = client.post("/v1/auth/refresh")
        assert refresh_after_logout.status_code == 401
