from app.services.user_auth import AuthenticatedUser, UserAuthService


def test_user_auth_service_authenticates_and_verifies_token() -> None:
    service = UserAuthService(
        users={"demo@voiceforge.ai": "demo-pass"},
        secret="dev-secret",
        access_token_ttl_seconds=3600,
        refresh_token_ttl_seconds=3600,
        db_path=":memory:",
    )
    service.connect()

    user = service.authenticate(email="demo@voiceforge.ai", password="demo-pass")
    assert user == AuthenticatedUser(email="demo@voiceforge.ai")

    token, expires_at = service.issue_token(user=user)
    assert expires_at.isoformat()

    verified = service.verify_access_token(token)
    assert verified == user
    service.close()


def test_user_auth_service_rejects_invalid_credentials() -> None:
    service = UserAuthService(
        users={"demo@voiceforge.ai": "demo-pass"},
        secret="dev-secret",
        access_token_ttl_seconds=3600,
        refresh_token_ttl_seconds=3600,
        db_path=":memory:",
    )
    service.connect()

    assert service.authenticate(email="demo@voiceforge.ai", password="wrong-pass") is None
    assert service.authenticate(email="unknown@voiceforge.ai", password="demo-pass") is None
    service.close()


def test_user_auth_service_rejects_tampered_token() -> None:
    service = UserAuthService(
        users={"demo@voiceforge.ai": "demo-pass"},
        secret="dev-secret",
        access_token_ttl_seconds=3600,
        refresh_token_ttl_seconds=3600,
        db_path=":memory:",
    )
    service.connect()
    token, _ = service.issue_token(user=AuthenticatedUser(email="demo@voiceforge.ai"))
    header, payload, signature = token.split(".")
    tampered_payload = ("a" if payload[0] != "a" else "b") + payload[1:]
    tampered = ".".join((header, tampered_payload, signature))

    assert service.verify_access_token(tampered) is None
    service.close()
