from __future__ import annotations

import argparse
import json
import secrets
import string
from typing import Any


def _generate_secret(length: int = 48) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def rotate_aws(secret_id: str, payload: dict[str, Any], region: str) -> None:
    import boto3  # type: ignore[import-untyped]

    client = boto3.client("secretsmanager", region_name=region)
    client.put_secret_value(SecretId=secret_id, SecretString=json.dumps(payload))


def rotate_vault(path: str, payload: dict[str, Any], url: str, token: str) -> None:
    import hvac  # type: ignore[import-untyped]

    client = hvac.Client(url=url, token=token)
    if not client.is_authenticated():
        raise RuntimeError("Vault authentication failed")
    client.secrets.kv.v2.create_or_update_secret(path=path, secret=payload)


def main() -> int:
    parser = argparse.ArgumentParser(description="Rotate VoiceForge runtime secrets")
    parser.add_argument("--provider", choices=["aws", "vault"], required=True)
    parser.add_argument("--target", required=True, help="Secret ID (AWS) or kv path (Vault)")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--vault-url", default="http://127.0.0.1:8200")
    parser.add_argument("--vault-token", default="")
    args = parser.parse_args()

    payload = {
        "VOICEFORGE_API_KEY": _generate_secret(),
        "VOICEFORGE_USER_AUTH_SECRET": _generate_secret(64),
        "rotated_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
    }

    if args.provider == "aws":
        rotate_aws(args.target, payload, args.region)
    else:
        if not args.vault_token:
            raise RuntimeError("--vault-token is required for vault provider")
        rotate_vault(args.target, payload, args.vault_url, args.vault_token)

    print(json.dumps({"ok": True, "provider": args.provider, "target": args.target}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
