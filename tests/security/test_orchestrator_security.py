from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_admin_endpoint_blocks_non_admin_scope() -> None:
    app = create_app(
        settings=Settings(
            api_key_records=(
                "kid-admin:admin-key=admin,"
                "kid-writer:writer-key=read|write"
            ),
        )
    )
    admin_headers = {"x-api-key": "admin-key", "x-api-key-id": "kid-admin"}
    writer_headers = {"x-api-key": "writer-key", "x-api-key-id": "kid-writer"}

    with TestClient(app) as client:
        denied = client.get("/v1/admin/keys", headers=writer_headers)
        assert denied.status_code == 403

        allowed = client.get("/v1/admin/keys", headers=admin_headers)
        assert allowed.status_code == 200


def test_tampered_user_bearer_token_is_rejected() -> None:
    app = create_app(
        settings=Settings(
            user_auth_enabled=True,
            user_auth_users="demo@voiceforge.ai:demo-pass",
            user_auth_db_path=":memory:",
            VOICEFORGE_DATABASE_URL="",
        )
    )
    with TestClient(app) as client:
        login = client.post(
            "/v1/auth/login",
            json={"email": "demo@voiceforge.ai", "password": "demo-pass"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        assert isinstance(token, str) and token

        replacement = "a" if token[-1] != "a" else "b"
        tampered = f"{token[:-1]}{replacement}"

        denied = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {tampered}"})
        assert denied.status_code == 401

        allowed = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert allowed.status_code == 200


def test_organization_usage_requires_admin_role() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records=(
                "kid-owner:owner-key=read|write,"
                "kid-member:member-key=read|write"
            ),
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}
    member_headers = {"x-api-key": "member-key", "x-api-key-id": "kid-member"}

    with TestClient(app) as client:
        created = client.post("/v1/organizations", json={"name": "Security Org"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]

        invitation = client.post(
            f"/v1/organizations/{org_id}/invitations",
            json={"email": "member@example.com", "role": "member"},
            headers=owner_headers,
        )
        assert invitation.status_code == 200

        accepted = client.post(
            "/v1/organizations/invitations/accept",
            json={"token": invitation.json()["token"]},
            headers={**member_headers, "x-user-email": "member@example.com"},
        )
        assert accepted.status_code == 200

        denied = client.get(
            f"/v1/organizations/{org_id}/usage",
            headers={**member_headers, "x-user-email": "member@example.com"},
        )
        assert denied.status_code == 403

        allowed = client.get(f"/v1/organizations/{org_id}/usage", headers=owner_headers)
        assert allowed.status_code == 200


def test_org_scoped_route_requires_x_org_id_header() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records="kid-reader:reader-key=read",
        )
    )
    headers = {"x-api-key": "reader-key", "x-api-key-id": "kid-reader"}

    with TestClient(app) as client:
        response = client.get("/v1/translation/languages", headers=headers)
        assert response.status_code == 400
        assert response.json()["detail"] == "x-org-id header is required"


def test_organization_usage_rejects_invalid_period_query() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records="kid-owner:owner-key=read|write",
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}

    with TestClient(app) as client:
        created = client.post("/v1/organizations", json={"name": "Invalid Period Org"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]

        invalid = client.get(f"/v1/organizations/{org_id}/usage?period=year", headers=owner_headers)
        assert invalid.status_code == 422


def test_organization_usage_requires_start_and_end_query_together() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records="kid-owner:owner-key=read|write",
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}

    with TestClient(app) as client:
        created = client.post("/v1/organizations", json={"name": "Invalid Range Org"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]
        today = datetime.now(UTC).date().isoformat()

        start_only = client.get(f"/v1/organizations/{org_id}/usage?start={today}", headers=owner_headers)
        assert start_only.status_code == 422

        end_only = client.get(f"/v1/organizations/{org_id}/usage?end={today}", headers=owner_headers)
        assert end_only.status_code == 422


def test_organization_usage_rejects_invalid_custom_ranges() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records="kid-owner:owner-key=read|write",
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}

    with TestClient(app) as client:
        created = client.post("/v1/organizations", json={"name": "Invalid Window Org"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]

        today = datetime.now(UTC).date()
        tomorrow = (today + timedelta(days=1)).isoformat()
        yesterday = (today - timedelta(days=1)).isoformat()
        today_iso = today.isoformat()

        reversed_range = client.get(
            f"/v1/organizations/{org_id}/usage?start={today_iso}&end={yesterday}",
            headers=owner_headers,
        )
        assert reversed_range.status_code == 422

        future_end = client.get(
            f"/v1/organizations/{org_id}/usage?start={today_iso}&end={tomorrow}",
            headers=owner_headers,
        )
        assert future_end.status_code == 422
