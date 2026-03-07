from __future__ import annotations

from typing import Any

import httpx


class TranslationClient:
    def __init__(
        self,
        *,
        enabled: bool,
        base_url: str,
        timeout_seconds: float = 2.0,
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

    async def list_languages(self) -> dict[str, str]:
        if not self._enabled:
            return {}
        client = await self._ensure_client()
        if client is None:
            return {}
        try:
            response = await client.get(f"{self._base_url}/v1/languages")
            response.raise_for_status()
            payload = response.json()
            languages = payload.get("languages")
            if isinstance(languages, dict):
                return {
                    str(key): str(value)
                    for key, value in languages.items()
                    if isinstance(key, str)
                }
            return {}
        except Exception:
            if self._fail_open:
                return {}
            raise

    async def detect_language(self, *, text: str) -> dict[str, Any]:
        if not self._enabled:
            return {"language": "unknown", "confidence": 0.0}
        client = await self._ensure_client()
        if client is None:
            return {"language": "unknown", "confidence": 0.0}
        try:
            response = await client.post(
                f"{self._base_url}/v1/detect",
                json={"text": text},
            )
            response.raise_for_status()
            payload = response.json()
            if isinstance(payload, dict):
                return payload
            return {"language": "unknown", "confidence": 0.0}
        except Exception:
            if self._fail_open:
                return {"language": "unknown", "confidence": 0.0}
            raise

    async def translate(
        self,
        *,
        text: str,
        source_lang: str,
        target_lang: str,
        preserve_formatting: bool = True,
    ) -> dict[str, Any]:
        if not self._enabled:
            return {
                "translated_text": text,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "cached": False,
                "fallback": True,
            }
        client = await self._ensure_client()
        if client is None:
            return {
                "translated_text": text,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "cached": False,
                "fallback": True,
            }
        try:
            response = await client.post(
                f"{self._base_url}/v1/translate",
                json={
                    "text": text,
                    "source_lang": source_lang,
                    "target_lang": target_lang,
                    "preserve_formatting": preserve_formatting,
                },
            )
            response.raise_for_status()
            payload = response.json()
            if isinstance(payload, dict):
                return payload
            return {
                "translated_text": text,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "cached": False,
                "fallback": True,
            }
        except Exception:
            if self._fail_open:
                return {
                    "translated_text": text,
                    "source_lang": source_lang,
                    "target_lang": target_lang,
                    "cached": False,
                    "fallback": True,
                }
            raise

    async def _ensure_client(self) -> httpx.AsyncClient | None:
        if not self._enabled:
            return None
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout_seconds)
        return self._client
