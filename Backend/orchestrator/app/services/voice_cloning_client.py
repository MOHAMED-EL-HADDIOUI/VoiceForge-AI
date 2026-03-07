from __future__ import annotations

from typing import Any

import httpx


class VoiceCloningClient:
    def __init__(
        self,
        *,
        enabled: bool,
        base_url: str,
        timeout_seconds: float = 3.0,
        fail_open: bool = True,
    ) -> None:
        self._enabled = enabled and bool(base_url.strip())
        self._base_url = base_url.strip().rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._fail_open = fail_open
        self._client: httpx.AsyncClient | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def connect(self) -> None:
        if not self._enabled:
            return
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout_seconds)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def clone_voice(
        self,
        *,
        voice_id: str,
        owner: str,
        display_name: str,
        audio_base64: str,
        language: str,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        if not self._enabled:
            return {
                "voice_id": voice_id,
                "display_name": display_name,
                "language": language,
                "embedding_dim": 0,
                "model_id": "fallback-disabled",
                "created_at": "",
                "metadata": metadata,
                "fallback": True,
            }
        client = await self._ensure_client()
        if client is None:
            return {
                "voice_id": voice_id,
                "display_name": display_name,
                "language": language,
                "embedding_dim": 0,
                "model_id": "fallback-unavailable",
                "created_at": "",
                "metadata": metadata,
                "fallback": True,
            }
        try:
            response = await client.post(
                f"{self._base_url}/v1/voices/clone",
                json={
                    "voice_id": voice_id,
                    "owner": owner,
                    "display_name": display_name,
                    "audio_base64": audio_base64,
                    "language": language,
                    "metadata": metadata,
                },
            )
            response.raise_for_status()
            payload = response.json()
            if isinstance(payload, dict):
                return payload
            return {}
        except Exception:
            if self._fail_open:
                return {
                    "voice_id": voice_id,
                    "display_name": display_name,
                    "language": language,
                    "embedding_dim": 0,
                    "model_id": "fallback-error",
                    "created_at": "",
                    "metadata": metadata,
                    "fallback": True,
                }
            raise

    async def list_voices(self, *, owner: str) -> list[dict[str, Any]]:
        if not self._enabled:
            return []
        client = await self._ensure_client()
        if client is None:
            return []
        try:
            response = await client.get(
                f"{self._base_url}/v1/voices",
                params={"owner": owner},
            )
            response.raise_for_status()
            payload = response.json()
            voices = payload.get("voices") if isinstance(payload, dict) else None
            if isinstance(voices, list):
                return [item for item in voices if isinstance(item, dict)]
            return []
        except Exception:
            if self._fail_open:
                return []
            raise

    async def get_voice(self, *, voice_id: str) -> dict[str, Any] | None:
        if not self._enabled:
            return None
        client = await self._ensure_client()
        if client is None:
            return None
        try:
            response = await client.get(
                f"{self._base_url}/v1/voices/{voice_id}",
            )
            if response.status_code == 404:
                return None
            response.raise_for_status()
            payload = response.json()
            return payload if isinstance(payload, dict) else None
        except Exception:
            if self._fail_open:
                return None
            raise

    async def delete_voice(self, *, voice_id: str, owner: str) -> bool:
        if not self._enabled:
            return False
        client = await self._ensure_client()
        if client is None:
            return False
        try:
            response = await client.delete(
                f"{self._base_url}/v1/voices/{voice_id}",
                params={"owner": owner},
            )
            if response.status_code == 404:
                return False
            response.raise_for_status()
            return True
        except Exception:
            if self._fail_open:
                return False
            raise

    async def synthesize_voice(
        self,
        *,
        voice_id: str,
        text: str,
        speed: float,
        pitch: float,
    ) -> bytes:
        if not self._enabled:
            return b""
        client = await self._ensure_client()
        if client is None:
            return b""
        try:
            response = await client.post(
                f"{self._base_url}/v1/voices/{voice_id}/synthesize",
                json={
                    "voice_id": voice_id,
                    "text": text,
                    "speed": speed,
                    "pitch": pitch,
                },
            )
            response.raise_for_status()
            return bytes(response.content)
        except Exception:
            if self._fail_open:
                return b""
            raise

    async def _ensure_client(self) -> httpx.AsyncClient | None:
        if not self._enabled:
            return None
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout_seconds)
        return self._client
