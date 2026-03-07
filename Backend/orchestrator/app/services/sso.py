from __future__ import annotations

from typing import Any

import httpx


class SSOService:
    def __init__(
        self,
        *,
        enabled: bool,
        issuer_url: str,
        client_id: str,
        client_secret: str,
    ) -> None:
        self._enabled = enabled
        self._issuer_url = issuer_url.strip().rstrip("/")
        self._client_id = client_id.strip()
        self._client_secret = client_secret.strip()
        self._client = httpx.Client(timeout=2.5)

    @property
    def enabled(self) -> bool:
        return self._enabled and bool(self._issuer_url and self._client_id and self._client_secret)

    def close(self) -> None:
        self._client.close()

    def get_authorize_url(self, *, redirect_uri: str, state: str) -> str:
        if not self.enabled:
            raise RuntimeError("SSO service is not enabled")
        params = {
            "response_type": "code",
            "client_id": self._client_id,
            "redirect_uri": redirect_uri,
            "scope": "openid profile email",
            "state": state,
        }
        encoded = "&".join(f"{key}={httpx.QueryParams({key: value})[key]}" for key, value in params.items())
        return f"{self._issuer_url}/authorize?{encoded}"

    def exchange_code(
        self,
        *,
        code: str,
        redirect_uri: str,
    ) -> dict[str, Any]:
        if not self.enabled:
            raise RuntimeError("SSO service is not enabled")
        response = self._client.post(
            f"{self._issuer_url}/token",
            data={
                "grant_type": "authorization_code",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise RuntimeError("Invalid SSO token response")
        return payload
