from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _login_headers(client: TestClient, *, email: str, password: str) -> dict[str, str]:
    login = client.post(
        "/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_privacy_preferences_support_ccpa_do_not_sell() -> None:
    app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="compliance@voiceforge.ai:pass-1",
            user_auth_db_path=":memory:",
        )
    )
    with TestClient(app) as client:
        headers = _login_headers(client, email="compliance@voiceforge.ai", password="pass-1")

        baseline = client.get("/v1/auth/privacy", headers=headers)
        assert baseline.status_code == 200
        assert baseline.json()["do_not_sell"] is False
        assert baseline.json()["consent_necessary"] is True

        updated = client.patch(
            "/v1/auth/privacy",
            json={
                "do_not_sell": True,
                "consent_analytics": True,
                "consent_marketing": False,
            },
            headers=headers,
        )
        assert updated.status_code == 200
        payload = updated.json()
        assert payload["do_not_sell"] is True
        assert payload["consent_necessary"] is True
        assert payload["consent_analytics"] is True
        assert payload["consent_marketing"] is False


def test_export_data_includes_voice_assets_and_privacy_preferences() -> None:
    app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="export@voiceforge.ai:pass-2",
            user_auth_db_path=":memory:",
            voice_enrollment_enabled=True,
            voice_profiles_enabled=True,
        )
    )
    with TestClient(app) as client:
        headers = _login_headers(client, email="export@voiceforge.ai", password="pass-2")

        create_turn = client.post(
            "/v1/conversations/turn",
            json={"message": "compliance export seed"},
            headers=headers,
        )
        assert create_turn.status_code == 200

        enrollment = client.app.state.voice_asset_store.create_enrollment(
            user_id="export@voiceforge.ai",
            sample_b64="dGVzdA==",
            content_type="audio/wav",
            sample_rate_hz=16000,
            metadata={"purpose": "gdpr-export-test"},
        )
        client.app.state.voice_asset_store.create_profile(
            user_id="export@voiceforge.ai",
            name="Export Voice",
            enrollment_ids=[enrollment["enrollment_id"]],
            seed_sample_b64=None,
            is_public=False,
            metadata={"source": "test"},
        )

        export = client.get("/v1/auth/export-data", headers=headers)
        assert export.status_code == 200
        payload = export.json()
        assert payload["user"]["email"] == "export@voiceforge.ai"
        assert len(payload["conversations"]) >= 1
        assert len(payload["voice_enrollments"]) >= 1
        assert len(payload["voice_profiles"]) >= 1
        assert "do_not_sell" in payload["privacy_preferences"]


def test_delete_data_cascades_conversations_voice_assets_and_user_record() -> None:
    app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="delete@voiceforge.ai:pass-3",
            user_auth_db_path=":memory:",
            voice_enrollment_enabled=True,
            voice_profiles_enabled=True,
        )
    )
    with TestClient(app) as client:
        headers = _login_headers(client, email="delete@voiceforge.ai", password="pass-3")

        create_turn = client.post(
            "/v1/conversations/turn",
            json={"message": "compliance delete seed"},
            headers=headers,
        )
        assert create_turn.status_code == 200

        enrollment = client.app.state.voice_asset_store.create_enrollment(
            user_id="delete@voiceforge.ai",
            sample_b64="dGVzdDI=",
            content_type="audio/wav",
            sample_rate_hz=16000,
            metadata={"purpose": "gdpr-delete-test"},
        )
        client.app.state.voice_asset_store.create_profile(
            user_id="delete@voiceforge.ai",
            name="Delete Voice",
            enrollment_ids=[enrollment["enrollment_id"]],
            seed_sample_b64=None,
            is_public=False,
            metadata={"source": "test"},
        )

        delete_response = client.delete("/v1/auth/delete-data", headers=headers)
        assert delete_response.status_code == 200
        deleted = delete_response.json()
        assert deleted["deleted_user"] is True
        assert deleted["deleted_conversations"] >= 1
        assert deleted["deleted_voice_enrollments"] >= 1
        assert deleted["deleted_voice_profiles"] >= 1

        me = client.get("/v1/auth/me", headers=headers)
        assert me.status_code == 401

        remaining_voice = client.app.state.voice_asset_store.export_owner_data(
            user_id="delete@voiceforge.ai",
            limit=100,
        )
        assert remaining_voice["enrollments"] == []
        assert remaining_voice["profiles"] == []
