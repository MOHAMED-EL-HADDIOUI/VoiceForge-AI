from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_org_and_voice_routes_are_feature_gated() -> None:
    app = create_app(settings=Settings())
    with TestClient(app) as client:
        orgs = client.get("/v1/organizations")
        assert orgs.status_code == 404

        enrollments = client.get("/v1/voice/enrollment")
        assert enrollments.status_code == 404

        profiles = client.get("/v1/voice/profiles")
        assert profiles.status_code == 404


def test_organization_invitation_acceptance_flow() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records="kid-owner:owner-key=read|write,kid-reader:reader-key=read|write",
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}

    with TestClient(app) as client:
        created = client.post("/v1/organizations", json={"name": "VoiceForge Team"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]

        invitation = client.post(
            f"/v1/organizations/{org_id}/invitations",
            json={"email": "member@example.com", "role": "member"},
            headers=owner_headers,
        )
        assert invitation.status_code == 200
        token = invitation.json()["token"]

        accepted = client.post(
            "/v1/organizations/invitations/accept",
            json={"token": token},
            headers={
                "x-api-key": "reader-key",
                "x-api-key-id": "kid-reader",
                "x-user-email": "member@example.com",
            },
        )
        assert accepted.status_code == 200
        assert accepted.json()["ok"] is True

        members = client.get(f"/v1/organizations/{org_id}/members", headers=owner_headers)
        assert members.status_code == 200
        emails = {item["user_email"] for item in members.json()["items"]}
        assert "member@example.com" in emails


def test_conversation_endpoints_enforce_org_scope() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records=(
                "kid-owner:owner-key=read|write|stream,"
                "kid-other:other-key=read|write|stream"
            ),
        )
    )
    owner_headers = {
        "x-api-key": "owner-key",
        "x-api-key-id": "kid-owner",
    }

    with TestClient(app) as client:
        org = client.post("/v1/organizations", json={"name": "Scoped Org"}, headers=owner_headers)
        assert org.status_code == 200
        org_id = org.json()["org_id"]

        turn = client.post(
            "/v1/conversations/turn",
            json={"message": "hello org"},
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert turn.status_code == 200
        conversation_id = turn.json()["conversation_id"]

        allowed = client.get(
            f"/v1/conversations/{conversation_id}",
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert allowed.status_code == 200

        denied = client.get(
            f"/v1/conversations/{conversation_id}",
            headers={
                "x-api-key": "other-key",
                "x-api-key-id": "kid-other",
                "x-org-id": org_id,
            },
        )
        assert denied.status_code == 403


def test_voice_enrollment_and_profile_marketplace_flow(tmp_path: Path) -> None:
    app = create_app(
        settings=Settings(
            voice_enrollment_enabled=True,
            voice_profiles_enabled=True,
            voice_assets_db_path=str(tmp_path / "voice-assets.db"),
            api_key_records="kid-voice:voice-key=read|write",
        )
    )
    headers = {"x-api-key": "voice-key", "x-api-key-id": "kid-voice"}
    sample = "UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA="

    with TestClient(app) as client:
        created = client.post(
            "/v1/voice/enrollment",
            json={
                "sample_b64": sample,
                "content_type": "audio/wav",
                "sample_rate_hz": 16000,
            },
            headers=headers,
        )
        assert created.status_code == 200
        enrollment_id = created.json()["enrollment_id"]

        listed_enrollments = client.get("/v1/voice/enrollment", headers=headers)
        assert listed_enrollments.status_code == 200
        assert listed_enrollments.json()["count"] == 1

        profile = client.post(
            "/v1/voice/profiles",
            json={
                "name": "demo-voice",
                "enrollment_ids": [enrollment_id],
                "is_public": True,
            },
            headers=headers,
        )
        assert profile.status_code == 200
        profile_id = profile.json()["profile_id"]

        preview = client.post(f"/v1/voice/profiles/{profile_id}/preview", headers=headers)
        assert preview.status_code == 200
        assert preview.json()["ok"] is True

        marketplace = client.get("/v1/voice/marketplace/profiles", headers=headers)
        assert marketplace.status_code == 200
        assert marketplace.json()["count"] >= 1


def test_organization_usage_summary_aggregates_real_member_activity() -> None:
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
        created = client.post("/v1/organizations", json={"name": "Usage Org"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]

        invitation = client.post(
            f"/v1/organizations/{org_id}/invitations",
            json={"email": "member@example.com", "role": "member"},
            headers=owner_headers,
        )
        assert invitation.status_code == 200
        token = invitation.json()["token"]

        accepted = client.post(
            "/v1/organizations/invitations/accept",
            json={"token": token},
            headers={**member_headers, "x-user-email": "member@example.com"},
        )
        assert accepted.status_code == 200
        assert accepted.json()["ok"] is True

        owner_turn = client.post(
            "/v1/conversations/turn",
            json={"message": "owner usage message"},
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert owner_turn.status_code == 200

        member_turn = client.post(
            "/v1/conversations/turn",
            json={"message": "member usage message"},
            headers={**member_headers, "x-user-email": "member@example.com", "x-org-id": org_id},
        )
        assert member_turn.status_code == 200

        usage = client.get(f"/v1/organizations/{org_id}/usage", headers=owner_headers)
        assert usage.status_code == 200
        payload = usage.json()
        assert payload["org_id"] == org_id
        assert payload["period"]["name"] == "day"
        assert payload["period"]["window_days"] == 1
        assert payload["totals"]["calls_today"] >= 2
        assert payload["totals"]["tokens_today"] >= 4
        assert payload["totals"]["calls_period"] >= 2
        assert payload["totals"]["tokens_in_period"] >= 2
        assert payload["totals"]["tokens_out_period"] >= 2
        assert payload["totals"]["tokens_period"] == (
            payload["totals"]["tokens_in_period"] + payload["totals"]["tokens_out_period"]
        )
        assert payload["totals"]["cost_usd_period"] > 0
        assert payload["totals"]["conversations_period"] >= 2

        owner_usage = payload["members"]["api:kid-owner"]
        assert owner_usage["calls_today"] >= 1
        assert owner_usage["tokens_today"] >= 2
        assert owner_usage["conversations_total"] >= 1
        assert owner_usage["tokens_period"] == (
            owner_usage["tokens_in_period"] + owner_usage["tokens_out_period"]
        )
        assert owner_usage["cost_usd_period"] > 0

        member_usage = payload["members"]["member@example.com"]
        assert member_usage["calls_today"] >= 1
        assert member_usage["tokens_today"] >= 2
        assert member_usage["conversations_total"] >= 1
        assert member_usage["tokens_period"] == (
            member_usage["tokens_in_period"] + member_usage["tokens_out_period"]
        )
        assert member_usage["cost_usd_period"] > 0


def test_organization_usage_summary_supports_period_query() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records="kid-owner:owner-key=read|write",
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}

    with TestClient(app) as client:
        created = client.post("/v1/organizations", json={"name": "Usage Period Org"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]

        turn = client.post(
            "/v1/conversations/turn",
            json={"message": "owner usage period"},
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert turn.status_code == 200

        weekly = client.get(f"/v1/organizations/{org_id}/usage?period=week", headers=owner_headers)
        assert weekly.status_code == 200
        payload = weekly.json()
        assert payload["period"]["name"] == "week"
        assert payload["period"]["window_days"] == 7
        assert payload["totals"]["conversations_total"] >= 1
        assert payload["totals"]["conversations_period"] >= 1
        assert payload["totals"]["calls_period"] >= 1
        assert payload["totals"]["tokens_period"] >= 2
        assert payload["totals"]["cost_usd_period"] > 0


def test_organization_usage_summary_supports_custom_date_range_query() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records="kid-owner:owner-key=read|write",
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}

    with TestClient(app) as client:
        created = client.post("/v1/organizations", json={"name": "Usage Custom Range Org"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]

        turn = client.post(
            "/v1/conversations/turn",
            json={"message": "owner usage custom range"},
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert turn.status_code == 200

        today = datetime.now(UTC).date().isoformat()
        custom = client.get(f"/v1/organizations/{org_id}/usage?start={today}&end={today}", headers=owner_headers)
        assert custom.status_code == 200
        payload = custom.json()
        assert payload["period"]["name"] == "custom"
        assert payload["period"]["window_days"] == 1
        assert payload["period"]["start"].startswith(today)
        assert payload["period"]["end"].startswith(today)
        assert payload["totals"]["calls_period"] >= 1
        assert payload["totals"]["tokens_period"] >= 2
        assert payload["totals"]["cost_usd_period"] > 0


def test_organization_usage_summary_custom_range_excludes_out_of_window_activity() -> None:
    app = create_app(
        settings=Settings(
            organizations_enabled=True,
            organizations_db_url="sqlite:///:memory:",
            api_key_records="kid-owner:owner-key=read|write",
        )
    )
    owner_headers = {"x-api-key": "owner-key", "x-api-key-id": "kid-owner"}

    with TestClient(app) as client:
        created = client.post("/v1/organizations", json={"name": "Usage Window Org"}, headers=owner_headers)
        assert created.status_code == 200
        org_id = created.json()["org_id"]

        turn = client.post(
            "/v1/conversations/turn",
            json={"message": "owner usage outside window"},
            headers={**owner_headers, "x-org-id": org_id},
        )
        assert turn.status_code == 200

        yesterday = (datetime.now(UTC) - timedelta(days=1)).date().isoformat()
        custom = client.get(
            f"/v1/organizations/{org_id}/usage?start={yesterday}&end={yesterday}",
            headers=owner_headers,
        )
        assert custom.status_code == 200
        payload = custom.json()
        assert payload["period"]["name"] == "custom"
        assert payload["totals"]["conversations_total"] >= 1
        assert payload["totals"]["calls_period"] == 0
        assert payload["totals"]["tokens_period"] == 0
        assert payload["totals"]["cost_usd_period"] == 0
        assert payload["totals"]["conversations_period"] == 0
