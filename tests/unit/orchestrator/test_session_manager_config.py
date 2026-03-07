import pytest

from app.core.config import Settings
from app.main import create_app


def test_session_manager_requires_base_url_when_enabled() -> None:
    with pytest.raises(ValueError, match="VOICEFORGE_SESSION_MANAGER_BASE_URL"):
        create_app(
            settings=Settings(
                session_manager_enabled=True,
                session_manager_base_url="",
            )
        )


def test_session_manager_enabled_with_base_url_builds_app() -> None:
    app = create_app(
        settings=Settings(
            session_manager_enabled=True,
            session_manager_base_url="http://localhost:8300",
            session_manager_fail_open=True,
        )
    )
    assert app is not None
