from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Sequence

from .client import VoiceForgeClient


@dataclass(slots=True)
class CLIConfig:
    base_url: str
    api_key: str | None
    api_key_id: str | None
    target_api_key: str | None
    target_key_id: str | None
    expires_at: str | None
    command: str


def _selector(config: CLIConfig) -> dict[str, str]:
    key_id = config.target_key_id.strip() if isinstance(config.target_key_id, str) else ""
    api_key = config.target_api_key.strip() if isinstance(config.target_api_key, str) else ""

    if key_id:
        return {"key_id": key_id}
    if api_key:
        return {"api_key": api_key}
    raise ValueError("Provide --target-api-key or --target-key-id")


def _normalize_expires_at(value: str) -> str:
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("--expires-at is required")

    iso_value = trimmed[:-1] + "+00:00" if trimmed.endswith("Z") else trimmed
    parsed = datetime.fromisoformat(iso_value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    normalized = parsed.astimezone(timezone.utc)
    return normalized.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _execute(config: CLIConfig) -> dict[str, object]:
    client = VoiceForgeClient(
        base_url=config.base_url,
        api_key=config.api_key,
        api_key_id=config.api_key_id,
    )
    try:
        payload = _selector(config)

        if config.command == "state":
            return client.get_key_state(payload)
        if config.command == "revoke":
            return client.revoke_key(payload)
        if config.command == "restore":
            return client.restore_key(payload)
        if config.command == "expire":
            if not isinstance(config.expires_at, str) or not config.expires_at.strip():
                raise ValueError("--expires-at is required")
            payload["expires_at"] = _normalize_expires_at(config.expires_at)
            return client.expire_key(payload)
        if config.command in {"clear-expiration", "clear-expire"}:
            return client.clear_key_expiration(payload)

        raise ValueError(f"Unsupported command: {config.command}")
    finally:
        client.close()


def _parse_args(argv: Sequence[str] | None = None) -> CLIConfig:
    parser = argparse.ArgumentParser(description="VoiceForge admin key management CLI")
    parser.add_argument(
        "command",
        choices=["state", "revoke", "restore", "expire", "clear-expiration", "clear-expire"],
    )
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--api-key")
    parser.add_argument("--api-key-id")
    parser.add_argument("--target-api-key")
    parser.add_argument("--target-key-id")
    parser.add_argument("--expires-at")

    args = parser.parse_args(list(argv) if argv is not None else None)
    return CLIConfig(
        base_url=args.base_url,
        api_key=args.api_key,
        api_key_id=args.api_key_id,
        target_api_key=args.target_api_key,
        target_key_id=args.target_key_id,
        expires_at=args.expires_at,
        command=args.command,
    )


def main(argv: Sequence[str] | None = None) -> int:
    try:
        config = _parse_args(argv)
        payload = _execute(config)
        print(json.dumps(payload, sort_keys=True))
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
