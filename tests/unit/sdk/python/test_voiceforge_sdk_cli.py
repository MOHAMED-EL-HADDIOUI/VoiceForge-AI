import json

import pytest

import voiceforge_sdk.cli as cli
from voiceforge_sdk.cli import _normalize_expires_at, _selector


def test_selector_prefers_key_id_when_provided() -> None:
    payload = _selector(
        type(
            "Config",
            (),
            {
                "target_api_key": None,
                "target_key_id": "kid-1",
            },
        )()
    )
    assert payload == {"key_id": "kid-1"}


def test_normalize_expires_at_outputs_utc_z() -> None:
    assert _normalize_expires_at("2026-12-31T00:00:00+00:00") == "2026-12-31T00:00:00Z"


def test_selector_requires_target_identifier() -> None:
    with pytest.raises(ValueError, match="Provide --target-api-key or --target-key-id"):
        _selector(
            type(
                "Config",
                (),
                {
                    "target_api_key": None,
                    "target_key_id": None,
                },
            )()
        )


def test_execute_routes_state_and_closes_client(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeClient:
        latest: "FakeClient | None" = None

        def __init__(self, *, base_url: str, api_key: str | None, api_key_id: str | None) -> None:
            self.base_url = base_url
            self.api_key = api_key
            self.api_key_id = api_key_id
            self.closed = False
            self.calls: list[tuple[str, dict[str, str]]] = []
            FakeClient.latest = self

        def get_key_state(self, payload: dict[str, str]) -> dict[str, str]:
            self.calls.append(("state", payload.copy()))
            return {"identifier": "kid:kid-1"}

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(cli, "VoiceForgeClient", FakeClient)

    output = cli._execute(
        cli.CLIConfig(
            base_url="http://localhost:8000",
            api_key="admin-secret",
            api_key_id="kid-admin-1",
            target_api_key=None,
            target_key_id="kid-1",
            expires_at=None,
            command="state",
        )
    )

    assert output == {"identifier": "kid:kid-1"}
    assert FakeClient.latest is not None
    assert FakeClient.latest.calls == [("state", {"key_id": "kid-1"})]
    assert FakeClient.latest.closed is True


def test_execute_expire_requires_expires_at_and_still_closes_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeClient:
        latest: "FakeClient | None" = None

        def __init__(self, *, base_url: str, api_key: str | None, api_key_id: str | None) -> None:
            self.closed = False
            self.expire_calls: list[dict[str, str]] = []
            FakeClient.latest = self

        def expire_key(self, payload: dict[str, str]) -> dict[str, str]:
            self.expire_calls.append(payload.copy())
            return {"identifier": "kid:kid-1"}

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(cli, "VoiceForgeClient", FakeClient)

    with pytest.raises(ValueError, match="--expires-at is required"):
        cli._execute(
            cli.CLIConfig(
                base_url="http://localhost:8000",
                api_key=None,
                api_key_id=None,
                target_api_key=None,
                target_key_id="kid-1",
                expires_at=None,
                command="expire",
            )
        )

    assert FakeClient.latest is not None
    assert FakeClient.latest.expire_calls == []
    assert FakeClient.latest.closed is True


def test_execute_expire_normalizes_timestamp_before_client_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeClient:
        latest: "FakeClient | None" = None

        def __init__(self, *, base_url: str, api_key: str | None, api_key_id: str | None) -> None:
            self.expire_calls: list[dict[str, str]] = []
            self.closed = False
            FakeClient.latest = self

        def expire_key(self, payload: dict[str, str]) -> dict[str, str]:
            self.expire_calls.append(payload.copy())
            return {"identifier": "kid:kid-1", "expires_at": payload["expires_at"]}

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(cli, "VoiceForgeClient", FakeClient)

    output = cli._execute(
        cli.CLIConfig(
            base_url="http://localhost:8000",
            api_key=None,
            api_key_id=None,
            target_api_key=None,
            target_key_id="kid-1",
            expires_at="2026-12-31T01:30:00+01:30",
            command="expire",
        )
    )

    assert output == {"identifier": "kid:kid-1", "expires_at": "2026-12-31T00:00:00Z"}
    assert FakeClient.latest is not None
    assert FakeClient.latest.expire_calls == [
        {
            "key_id": "kid-1",
            "expires_at": "2026-12-31T00:00:00Z",
        }
    ]
    assert FakeClient.latest.closed is True


def test_main_success_outputs_json_and_returns_zero(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    config = cli.CLIConfig(
        base_url="http://localhost:8000",
        api_key=None,
        api_key_id=None,
        target_api_key=None,
        target_key_id="kid-1",
        expires_at=None,
        command="state",
    )
    monkeypatch.setattr(cli, "_parse_args", lambda _argv=None: config)
    monkeypatch.setattr(cli, "_execute", lambda _config: {"identifier": "kid:kid-1", "revoked": False})

    exit_code = cli.main(["state", "--base-url", "http://localhost:8000", "--target-key-id", "kid-1"])

    assert exit_code == 0
    output = capsys.readouterr().out.strip()
    assert json.loads(output) == {"identifier": "kid:kid-1", "revoked": False}


def test_main_failure_outputs_json_error_and_returns_one(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, "_parse_args", lambda _argv=None: (_ for _ in ()).throw(ValueError("bad args")))

    exit_code = cli.main(["state"])

    assert exit_code == 1
    output = capsys.readouterr().out.strip()
    assert json.loads(output) == {"error": "bad args"}
