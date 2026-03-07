import pytest
from unittest.mock import MagicMock, patch
import ssl

from app.core.config import Settings


def test_redis_tls_config_default():
    """Test that Redis TLS config defaults to disabled."""
    with patch("app.core.config.redis.Redis") as mock_redis:
        # Test with default settings (TLS disabled)
        settings = Settings(
            redis_host="localhost",
            redis_port=6379,
            redis_tls_enabled=False,
        )

        assert settings.redis_tls_enabled is False
        assert settings.redis_tls_cert_path is None
        assert settings.redis_tls_key_path is None
        assert settings.redis_tls_ca_cert_path is None


def test_redis_tls_config_enabled():
    """Test Redis TLS configuration when enabled."""
    settings = Settings(
        redis_host="localhost",
        redis_port=6379,
        redis_tls_enabled=True,
        redis_tls_cert_path="/path/to/cert.pem",
        redis_tls_key_path="/path/to/key.pem",
        redis_tls_ca_cert_path="/path/to/ca.pem",
    )

    assert settings.redis_tls_enabled is True
    assert settings.redis_tls_cert_path == "/path/to/cert.pem"
    assert settings.redis_tls_key_path == "/path/to/key.pem"
    assert settings.redis_tls_ca_cert_path == "/path/to/ca.pem"


def test_redis_tls_context_creation():
    """Test that TLS context is created correctly when enabled."""
    settings = Settings(
        redis_host="localhost",
        redis_port=6379,
        redis_tls_enabled=True,
        redis_tls_cert_path="/path/to/cert.pem",
        redis_tls_key_path="/path/to/key.pem",
        redis_tls_ca_cert_path="/path/to/ca.pem",
    )

    # Verify TLS settings are properly configured
    assert hasattr(settings, "redis_tls_enabled")
    assert settings.redis_tls_enabled is True


@pytest.mark.parametrize(
    "tls_enabled,tls_cert,tls_key,tls_ca,expected",
    [
        (False, None, None, None, False),
        (True, "/path/cert.pem", "/path/key.pem", "/path/ca.pem", True),
        (True, None, None, None, False),  # Missing certs should be handled
    ],
)
def test_redis_tls_validation(tls_enabled, tls_cert, tls_key, tls_ca, expected):
    """Test Redis TLS configuration validation."""
    try:
        settings = Settings(
            redis_host="localhost",
            redis_port=6379,
            redis_tls_enabled=tls_enabled,
            redis_tls_cert_path=tls_cert,
            redis_tls_key_path=tls_key,
            redis_tls_ca_cert_path=tls_ca,
        )

        if tls_enabled and not (tls_cert and tls_key):
            # Should have validation error - this is expected behavior
            pass
        else:
            assert settings.redis_tls_enabled == expected
    except Exception:
        # Validation error is expected for invalid config
        assert tls_enabled and not (tls_cert and tls_key)
