from __future__ import annotations

import asyncio
import importlib
import json
import time
import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol

import httpx

from .errors import APIRequestError, StreamingNotAvailableError, VoiceForgeError
from .types import (
    AuthSession,
    ClonedVoice,
    ConversationListResponse,
    ConversationSession,
    ConversationTurnResponse,
    KeyStateResponse,
    OrganizationMembersResponse,
    OrganizationUsageResponse,
    TokenSnapshot,
    TranslationDetectResponse,
    TranslationLanguagesResponse,
    TranslationTranslateResponse,
    UserProfile,
    VoiceCloneCreateResponse,
    VoiceCloneDeleteResponse,
    VoiceCloneListResponse,
    VoiceCloneSynthesizeResponse,
    VoiceEnrollmentResponse,
    VoiceProfileResponse,
)

_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def to_websocket_base_url(base_url: str) -> str:
    normalized = base_url.rstrip("/")
    if normalized.startswith("https://"):
        return normalized.replace("https://", "wss://", 1)
    if normalized.startswith("http://"):
        return normalized.replace("http://", "ws://", 1)
    return normalized


class TokenStorage(Protocol):
    def get(self) -> TokenSnapshot | None:
        ...

    def set(self, tokens: TokenSnapshot) -> None:
        ...

    def clear(self) -> None:
        ...


@dataclass(slots=True)
class InMemoryTokenStorage:
    tokens: TokenSnapshot | None = None

    def get(self) -> TokenSnapshot | None:
        return self.tokens

    def set(self, tokens: TokenSnapshot) -> None:
        self.tokens = tokens

    def clear(self) -> None:
        self.tokens = None


def _normalize_request_id(raw_request_id: str | None) -> str | None:
    if raw_request_id is None:
        return None
    normalized = raw_request_id.strip()
    return normalized or None


def _normalize_selector(payload: dict[str, Any]) -> dict[str, str]:
    api_key = str(payload.get("api_key", "")).strip()
    key_id = str(payload.get("key_id", "")).strip()
    if not api_key and not key_id:
        raise ValueError("Either api_key or key_id must be provided")
    if key_id:
        return {"key_id": key_id}
    return {"api_key": api_key}


def _normalize_turn_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(payload)
    request_id = _normalize_request_id(
        normalized.get("request_id") if isinstance(normalized.get("request_id"), str) else None
    )
    if request_id:
        normalized["request_id"] = request_id
    else:
        normalized.pop("request_id", None)
    return normalized


def _normalize_usage_date(value: str | None, *, field_name: str) -> str:
    if value is None:
        return ""
    normalized = value.strip()
    if not normalized:
        return ""
    try:
        date.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"{field_name} must use YYYY-MM-DD format") from exc
    return normalized


def _build_organization_usage_query(
    *,
    period: str,
    start: str | None,
    end: str | None,
) -> str:
    normalized_period = period.strip().lower()
    if normalized_period not in {"day", "week", "month"}:
        raise ValueError("period must be one of: day, week, month")

    normalized_start = _normalize_usage_date(start, field_name="start")
    normalized_end = _normalize_usage_date(end, field_name="end")
    if normalized_start or normalized_end:
        if not normalized_start or not normalized_end:
            raise ValueError("start and end must be provided together")
        if normalized_end < normalized_start:
            raise ValueError("end must be on or after start")
        return f"period={normalized_period}&start={normalized_start}&end={normalized_end}"
    return f"period={normalized_period}"


def _extract_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except Exception:
        payload = None

    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail.strip()

    text = response.text.strip()
    if text:
        return text
    return f"request failed with status {response.status_code}"


class AsyncVoiceForgeClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None = None,
        api_key_id: str | None = None,
        org_id: str | None = None,
        timeout_seconds: float = 20.0,
        max_retries: int = 3,
        retry_base_delay_seconds: float = 0.25,
        token_storage: TokenStorage | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key.strip() if isinstance(api_key, str) else None
        self._api_key_id = api_key_id.strip() if isinstance(api_key_id, str) else None
        self._org_id = org_id.strip() if isinstance(org_id, str) and org_id.strip() else None
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._retry_base_delay_seconds = retry_base_delay_seconds
        self._token_storage = token_storage or InMemoryTokenStorage()

        self._client = http_client
        self._owns_client = http_client is None
        self._refresh_lock = asyncio.Lock()

    async def connect(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(base_url=self._base_url, timeout=self._timeout_seconds)

    async def close(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    async def aclose(self) -> None:
        await self.close()

    async def __aenter__(self) -> AsyncVoiceForgeClient:
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    def get_token_snapshot(self) -> TokenSnapshot | None:
        return self._token_storage.get()

    def set_token_snapshot(self, snapshot: TokenSnapshot) -> None:
        self._token_storage.set(snapshot)

    def clear_token_snapshot(self) -> None:
        self._token_storage.clear()

    async def login(self, email: str, password: str) -> AuthSession:
        payload = {"email": email, "password": password}
        session = AuthSession.model_validate(
            await self._request_json(
                "POST",
                "/v1/auth/login",
                json_payload=payload,
                skip_auth=True,
                skip_refresh=True,
            )
        )
        self._persist_session(session)
        return session

    async def register(self, email: str, password: str) -> AuthSession:
        payload = {"email": email, "password": password}
        session = AuthSession.model_validate(
            await self._request_json(
                "POST",
                "/v1/auth/register",
                json_payload=payload,
                skip_auth=True,
                skip_refresh=True,
            )
        )
        self._persist_session(session)
        return session

    async def refresh(self) -> AuthSession:
        async with self._refresh_lock:
            session = AuthSession.model_validate(
                await self._request_json(
                    "POST",
                    "/v1/auth/refresh",
                    skip_auth=True,
                    skip_refresh=True,
                )
            )
            self._persist_session(session)
            return session

    async def logout(self) -> dict[str, Any]:
        try:
            payload = await self._request_json("POST", "/v1/auth/logout", skip_refresh=True)
            return payload if isinstance(payload, dict) else {"ok": True}
        finally:
            self.clear_token_snapshot()

    async def get_me(self) -> UserProfile:
        return UserProfile.model_validate(await self._request_json("GET", "/v1/auth/me"))

    async def send_message(
        self,
        message: str,
        *,
        conversation_id: str | None = None,
        request_id: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> ConversationTurnResponse:
        payload: dict[str, Any] = {"message": message}
        if conversation_id:
            payload["conversation_id"] = conversation_id
        normalized_request_id = _normalize_request_id(request_id)
        if normalized_request_id:
            payload["request_id"] = normalized_request_id
        if metadata:
            payload["metadata"] = metadata
        return ConversationTurnResponse.model_validate(
            await self._request_json("POST", "/v1/conversations/turn", json_payload=payload)
        )

    async def send_conversation_turn(self, payload: dict[str, Any]) -> ConversationTurnResponse:
        return ConversationTurnResponse.model_validate(
            await self._request_json(
                "POST",
                "/v1/conversations/turn",
                json_payload=_normalize_turn_payload(payload),
            )
        )

    async def list_conversations(self, limit: int = 20) -> ConversationListResponse:
        bounded_limit = max(1, min(limit, 100))
        return ConversationListResponse.model_validate(
            await self._request_json("GET", f"/v1/conversations?limit={bounded_limit}")
        )

    async def get_conversation(self, conversation_id: str) -> ConversationSession:
        return ConversationSession.model_validate(
            await self._request_json("GET", f"/v1/conversations/{conversation_id}")
        )

    async def delete_conversation(self, conversation_id: str) -> dict[str, Any]:
        payload = await self._request_json("DELETE", f"/v1/conversations/{conversation_id}")
        return payload if isinstance(payload, dict) else {"ok": True, "conversation_id": conversation_id}

    async def create_api_key(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return await self._request_json("POST", "/v1/admin/keys/create", json_payload=payload or {})

    async def revoke_key(self, payload: dict[str, Any]) -> KeyStateResponse:
        normalized_payload = _normalize_selector(payload)
        return KeyStateResponse.model_validate(
            await self._request_json("POST", "/v1/admin/keys/revoke", json_payload=normalized_payload)
        )

    async def revoke_api_key(self, api_key: str | None = None, key_id: str | None = None) -> KeyStateResponse:
        return await self.revoke_key({"api_key": api_key, "key_id": key_id})

    async def restore_key(self, payload: dict[str, Any]) -> KeyStateResponse:
        normalized_payload = _normalize_selector(payload)
        return KeyStateResponse.model_validate(
            await self._request_json("POST", "/v1/admin/keys/restore", json_payload=normalized_payload)
        )

    async def expire_key(self, payload: dict[str, Any]) -> KeyStateResponse:
        normalized_payload = _normalize_selector(payload)
        expires_at = str(payload.get("expires_at", "")).strip()
        if not expires_at:
            raise ValueError("expires_at must be provided")
        normalized_payload["expires_at"] = expires_at
        return KeyStateResponse.model_validate(
            await self._request_json("POST", "/v1/admin/keys/expire", json_payload=normalized_payload)
        )

    async def clear_key_expiration(self, payload: dict[str, Any]) -> KeyStateResponse:
        normalized_payload = _normalize_selector(payload)
        return KeyStateResponse.model_validate(
            await self._request_json("DELETE", "/v1/admin/keys/expire", json_payload=normalized_payload)
        )

    async def get_key_state(self, payload: dict[str, Any]) -> KeyStateResponse:
        normalized_payload = _normalize_selector(payload)
        return KeyStateResponse.model_validate(
            await self._request_json("POST", "/v1/admin/keys/state", json_payload=normalized_payload)
        )

    async def list_api_keys(self) -> dict[str, Any]:
        payload = await self._request_json("GET", "/v1/admin/keys")
        return payload if isinstance(payload, dict) else {"items": []}

    async def upload_enrollment(self, payload: dict[str, Any]) -> VoiceEnrollmentResponse:
        return VoiceEnrollmentResponse.model_validate(
            await self._request_json("POST", "/v1/voice/enrollment", json_payload=payload)
        )

    async def create_voice_profile(self, payload: dict[str, Any]) -> VoiceProfileResponse:
        return VoiceProfileResponse.model_validate(
            await self._request_json("POST", "/v1/voice/profiles", json_payload=payload)
        )

    async def synthesize(self, payload: dict[str, Any]) -> bytes:
        response = await self._request_raw("POST", "/model/tts/v1/audio/speech", json_payload=payload)
        return response.content

    async def list_translation_languages(self) -> TranslationLanguagesResponse:
        return TranslationLanguagesResponse.model_validate(
            await self._request_json("GET", "/v1/translation/languages")
        )

    async def detect_language(
        self,
        *,
        text: str,
        conversation_id: str | None = None,
    ) -> TranslationDetectResponse:
        payload: dict[str, Any] = {"text": text}
        if conversation_id:
            payload["conversation_id"] = conversation_id
        return TranslationDetectResponse.model_validate(
            await self._request_json("POST", "/v1/translation/detect", json_payload=payload)
        )

    async def translate_text(
        self,
        *,
        text: str,
        source_lang: str,
        target_lang: str,
        preserve_formatting: bool = True,
        conversation_id: str | None = None,
    ) -> TranslationTranslateResponse:
        payload: dict[str, Any] = {
            "text": text,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "preserve_formatting": preserve_formatting,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id
        return TranslationTranslateResponse.model_validate(
            await self._request_json("POST", "/v1/translation/translate", json_payload=payload)
        )

    async def clone_voice(self, payload: dict[str, Any]) -> VoiceCloneCreateResponse:
        return VoiceCloneCreateResponse.model_validate(
            await self._request_json("POST", "/v1/voice-cloning/voices/clone", json_payload=payload)
        )

    async def list_cloned_voices(self) -> VoiceCloneListResponse:
        return VoiceCloneListResponse.model_validate(
            await self._request_json("GET", "/v1/voice-cloning/voices")
        )

    async def get_cloned_voice(self, voice_id: str) -> ClonedVoice:
        return ClonedVoice.model_validate(
            await self._request_json("GET", f"/v1/voice-cloning/voices/{voice_id}")
        )

    async def delete_cloned_voice(self, voice_id: str) -> VoiceCloneDeleteResponse:
        return VoiceCloneDeleteResponse.model_validate(
            await self._request_json("DELETE", f"/v1/voice-cloning/voices/{voice_id}")
        )

    async def synthesize_with_cloned_voice(
        self,
        *,
        voice_id: str,
        text: str,
        speed: float = 1.0,
        pitch: float = 1.0,
        conversation_id: str | None = None,
    ) -> VoiceCloneSynthesizeResponse:
        payload: dict[str, Any] = {
            "text": text,
            "speed": speed,
            "pitch": pitch,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id
        return VoiceCloneSynthesizeResponse.model_validate(
            await self._request_json(
                "POST",
                f"/v1/voice-cloning/voices/{voice_id}/synthesize",
                json_payload=payload,
            )
        )

    async def create_organization(self, name: str) -> dict[str, Any]:
        return await self._request_json("POST", "/v1/organizations", json_payload={"name": name})

    async def invite_to_organization(
        self,
        org_id: str,
        email: str,
        role: str = "member",
    ) -> dict[str, Any]:
        return await self._request_json(
            "POST",
            f"/v1/organizations/{org_id}/invitations",
            json_payload={"email": email, "role": role},
        )

    async def list_organization_members(self, org_id: str) -> OrganizationMembersResponse:
        return OrganizationMembersResponse.model_validate(
            await self._request_json("GET", f"/v1/organizations/{org_id}/members")
        )

    async def get_organization_usage(
        self,
        org_id: str,
        *,
        period: str = "day",
        start: str | None = None,
        end: str | None = None,
    ) -> OrganizationUsageResponse:
        query = _build_organization_usage_query(period=period, start=start, end=end)
        return OrganizationUsageResponse.model_validate(
            await self._request_json(
                "GET",
                f"/v1/organizations/{org_id}/usage?{query}",
            )
        )

    async def stream_conversation(
        self,
        *,
        conversation_id: str,
        message: str,
        request_id: str | None = None,
        preferred_models: dict[str, str] | None = None,
        switching_strategy: str | None = None,
        max_reconnect_attempts: int = 3,
        reconnect_base_delay_seconds: float = 0.5,
    ) -> AsyncIterator[dict[str, Any]]:
        try:
            websockets_module = importlib.import_module("websockets")
        except ImportError as exc:
            raise StreamingNotAvailableError("Install streaming extras to use conversation streaming.") from exc

        request_identifier = _normalize_request_id(request_id) or str(uuid.uuid4())
        attempts = 0
        ws_url = self._build_websocket_url(conversation_id=conversation_id)
        headers = self._build_websocket_headers()

        payload: dict[str, Any] = {
            "message": message,
            "request_id": request_identifier,
        }
        if preferred_models:
            payload["preferred_models"] = preferred_models
        if switching_strategy:
            payload["switching_strategy"] = switching_strategy

        while True:
            try:
                connection = self._connect_websocket(websockets_module, ws_url, headers)
                async with connection as websocket:
                    await websocket.send(json.dumps(payload))
                    async for raw in websocket:
                        event = raw if isinstance(raw, dict) else json.loads(raw)
                        yield event
                        if event.get("event") in {"end", "error"}:
                            return
                return
            except VoiceForgeError:
                raise
            except Exception as exc:
                if attempts >= max_reconnect_attempts:
                    raise VoiceForgeError(
                        f"stream failed after {attempts + 1} attempts",
                        code="stream_failed",
                        details=exc,
                    ) from exc
                delay = reconnect_base_delay_seconds * (2**attempts)
                attempts += 1
                await asyncio.sleep(delay)

    @staticmethod
    def _connect_websocket(websockets_module: Any, ws_url: str, headers: dict[str, str]) -> Any:
        if headers:
            try:
                return websockets_module.connect(ws_url, additional_headers=headers)
            except TypeError:
                return websockets_module.connect(ws_url, extra_headers=headers)
        return websockets_module.connect(ws_url)

    def _persist_session(self, session: AuthSession) -> None:
        self._token_storage.set(
            TokenSnapshot(
                access_token=session.access_token,
                token_type=session.token_type,
                expires_at=session.expires_at,
                refresh_expires_at=session.refresh_expires_at,
            )
        )

    def _build_headers(self, *, skip_auth: bool) -> dict[str, str]:
        headers = {"content-type": "application/json"}

        if self._api_key:
            headers["x-api-key"] = self._api_key
        if self._api_key_id:
            headers["x-api-key-id"] = self._api_key_id
        if self._org_id:
            headers["x-org-id"] = self._org_id

        if not skip_auth:
            token_snapshot = self.get_token_snapshot()
            if token_snapshot is not None:
                headers["authorization"] = f"Bearer {token_snapshot.access_token}"

        return headers

    def _build_websocket_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self._api_key:
            headers["x-api-key"] = self._api_key
        if self._api_key_id:
            headers["x-api-key-id"] = self._api_key_id
        if self._org_id:
            headers["x-org-id"] = self._org_id
        token_snapshot = self.get_token_snapshot()
        if token_snapshot is not None:
            headers["authorization"] = f"Bearer {token_snapshot.access_token}"
        return headers

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        json_payload: dict[str, Any] | None = None,
        skip_auth: bool = False,
        skip_refresh: bool = False,
        retries: int | None = None,
    ) -> Any:
        response = await self._request_raw(
            method,
            path,
            json_payload=json_payload,
            skip_auth=skip_auth,
            skip_refresh=skip_refresh,
            retries=retries,
        )
        if response.status_code == 204:
            return {}
        try:
            return response.json()
        except Exception as exc:
            raise APIRequestError(
                "invalid json response",
                status_code=response.status_code,
                details=exc,
            ) from exc

    async def _request_raw(
        self,
        method: str,
        path: str,
        *,
        json_payload: dict[str, Any] | None = None,
        skip_auth: bool = False,
        skip_refresh: bool = False,
        retries: int | None = None,
    ) -> httpx.Response:
        await self.connect()
        assert self._client is not None

        attempt = 0
        max_attempts = retries if retries is not None else self._max_retries

        while True:
            try:
                response = await self._client.request(
                    method,
                    path,
                    json=json_payload,
                    headers=self._build_headers(skip_auth=skip_auth),
                )
            except Exception as exc:
                if attempt >= max_attempts:
                    raise VoiceForgeError("request failed", code="request_failed", details=exc) from exc
                delay = self._retry_base_delay_seconds * (2**attempt)
                attempt += 1
                await asyncio.sleep(delay)
                continue

            if response.status_code == 401 and not skip_auth and not skip_refresh:
                await self.refresh()
                return await self._request_raw(
                    method,
                    path,
                    json_payload=json_payload,
                    skip_auth=False,
                    skip_refresh=True,
                    retries=0,
                )

            if response.status_code < 400:
                return response

            if response.status_code in _RETRYABLE_STATUS_CODES and attempt < max_attempts:
                delay = self._retry_base_delay_seconds * (2**attempt)
                attempt += 1
                await asyncio.sleep(delay)
                continue

            raise APIRequestError(
                _extract_error_message(response),
                status_code=response.status_code,
            )

    def _build_websocket_url(self, *, conversation_id: str) -> str:
        return f"{to_websocket_base_url(self._base_url)}/v1/stream/{conversation_id}"


class VoiceForgeClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None = None,
        api_key_id: str | None = None,
        org_id: str | None = None,
        timeout_seconds: float = 20.0,
        max_retries: int = 3,
        retry_base_delay_seconds: float = 0.25,
        token_storage: TokenStorage | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key.strip() if isinstance(api_key, str) else None
        self._api_key_id = api_key_id.strip() if isinstance(api_key_id, str) else None
        self._org_id = org_id.strip() if isinstance(org_id, str) and org_id.strip() else None
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._retry_base_delay_seconds = retry_base_delay_seconds
        self._token_storage = token_storage or InMemoryTokenStorage()

        self._client = http_client
        self._owns_client = http_client is None

    def connect(self) -> None:
        if self._client is None:
            self._client = httpx.Client(base_url=self._base_url, timeout=self._timeout_seconds)

    def close(self) -> None:
        if self._owns_client and self._client is not None:
            self._client.close()
            self._client = None

    def __enter__(self) -> VoiceForgeClient:
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def get_token_snapshot(self) -> TokenSnapshot | None:
        return self._token_storage.get()

    def set_token_snapshot(self, snapshot: TokenSnapshot) -> None:
        self._token_storage.set(snapshot)

    def clear_token_snapshot(self) -> None:
        self._token_storage.clear()

    def login(self, email: str, password: str) -> AuthSession:
        payload = {"email": email, "password": password}
        session = AuthSession.model_validate(
            self._request_json(
                "POST",
                "/v1/auth/login",
                json_payload=payload,
                skip_auth=True,
                skip_refresh=True,
            )
        )
        self._persist_session(session)
        return session

    def register(self, email: str, password: str) -> AuthSession:
        payload = {"email": email, "password": password}
        session = AuthSession.model_validate(
            self._request_json(
                "POST",
                "/v1/auth/register",
                json_payload=payload,
                skip_auth=True,
                skip_refresh=True,
            )
        )
        self._persist_session(session)
        return session

    def refresh(self) -> AuthSession:
        session = AuthSession.model_validate(
            self._request_json("POST", "/v1/auth/refresh", skip_auth=True, skip_refresh=True)
        )
        self._persist_session(session)
        return session

    def logout(self) -> dict[str, Any]:
        try:
            payload = self._request_json("POST", "/v1/auth/logout", skip_refresh=True)
            return payload if isinstance(payload, dict) else {"ok": True}
        finally:
            self.clear_token_snapshot()

    def get_me(self) -> UserProfile:
        return UserProfile.model_validate(self._request_json("GET", "/v1/auth/me"))

    def send_conversation_turn(self, payload: dict[str, Any]) -> dict[str, Any]:
        response = self._request_json(
            "POST",
            "/v1/conversations/turn",
            json_payload=_normalize_turn_payload(payload),
        )
        if isinstance(response, dict):
            return response
        raise APIRequestError("invalid conversation response", status_code=500)

    def list_translation_languages(self) -> TranslationLanguagesResponse:
        return TranslationLanguagesResponse.model_validate(
            self._request_json("GET", "/v1/translation/languages")
        )

    def detect_language(
        self,
        *,
        text: str,
        conversation_id: str | None = None,
    ) -> TranslationDetectResponse:
        payload: dict[str, Any] = {"text": text}
        if conversation_id:
            payload["conversation_id"] = conversation_id
        return TranslationDetectResponse.model_validate(
            self._request_json("POST", "/v1/translation/detect", json_payload=payload)
        )

    def translate_text(
        self,
        *,
        text: str,
        source_lang: str,
        target_lang: str,
        preserve_formatting: bool = True,
        conversation_id: str | None = None,
    ) -> TranslationTranslateResponse:
        payload: dict[str, Any] = {
            "text": text,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "preserve_formatting": preserve_formatting,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id
        return TranslationTranslateResponse.model_validate(
            self._request_json("POST", "/v1/translation/translate", json_payload=payload)
        )

    def clone_voice(self, payload: dict[str, Any]) -> VoiceCloneCreateResponse:
        return VoiceCloneCreateResponse.model_validate(
            self._request_json("POST", "/v1/voice-cloning/voices/clone", json_payload=payload)
        )

    def list_cloned_voices(self) -> VoiceCloneListResponse:
        return VoiceCloneListResponse.model_validate(
            self._request_json("GET", "/v1/voice-cloning/voices")
        )

    def get_cloned_voice(self, voice_id: str) -> ClonedVoice:
        return ClonedVoice.model_validate(
            self._request_json("GET", f"/v1/voice-cloning/voices/{voice_id}")
        )

    def delete_cloned_voice(self, voice_id: str) -> VoiceCloneDeleteResponse:
        return VoiceCloneDeleteResponse.model_validate(
            self._request_json("DELETE", f"/v1/voice-cloning/voices/{voice_id}")
        )

    def synthesize_with_cloned_voice(
        self,
        *,
        voice_id: str,
        text: str,
        speed: float = 1.0,
        pitch: float = 1.0,
        conversation_id: str | None = None,
    ) -> VoiceCloneSynthesizeResponse:
        payload: dict[str, Any] = {
            "text": text,
            "speed": speed,
            "pitch": pitch,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id
        return VoiceCloneSynthesizeResponse.model_validate(
            self._request_json(
                "POST",
                f"/v1/voice-cloning/voices/{voice_id}/synthesize",
                json_payload=payload,
            )
        )

    def revoke_key(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized_payload = _normalize_selector(payload)
        response = self._request_json("POST", "/v1/admin/keys/revoke", json_payload=normalized_payload)
        return response if isinstance(response, dict) else {}

    def restore_key(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized_payload = _normalize_selector(payload)
        response = self._request_json("POST", "/v1/admin/keys/restore", json_payload=normalized_payload)
        return response if isinstance(response, dict) else {}

    def expire_key(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized_payload = _normalize_selector(payload)
        expires_at = str(payload.get("expires_at", "")).strip()
        if not expires_at:
            raise ValueError("expires_at must be provided")
        normalized_payload["expires_at"] = expires_at
        response = self._request_json("POST", "/v1/admin/keys/expire", json_payload=normalized_payload)
        return response if isinstance(response, dict) else {}

    def clear_key_expiration(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized_payload = _normalize_selector(payload)
        response = self._request_json("DELETE", "/v1/admin/keys/expire", json_payload=normalized_payload)
        return response if isinstance(response, dict) else {}

    def get_key_state(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized_payload = _normalize_selector(payload)
        response = self._request_json("POST", "/v1/admin/keys/state", json_payload=normalized_payload)
        return response if isinstance(response, dict) else {}

    def get_organization_usage(
        self,
        org_id: str,
        *,
        period: str = "day",
        start: str | None = None,
        end: str | None = None,
    ) -> OrganizationUsageResponse:
        query = _build_organization_usage_query(period=period, start=start, end=end)
        return OrganizationUsageResponse.model_validate(
            self._request_json(
                "GET",
                f"/v1/organizations/{org_id}/usage?{query}",
            )
        )

    def stream_conversation(
        self,
        *,
        conversation_id: str,
        message: str,
        request_id: str | None = None,
        preferred_models: dict[str, str] | None = None,
        switching_strategy: str | None = None,
    ) -> Iterator[dict[str, Any]]:
        try:
            websocket_module = importlib.import_module("websocket")
        except ImportError as exc:
            raise StreamingNotAvailableError("Install streaming extras to use conversation streaming.") from exc

        ws_url = f"{to_websocket_base_url(self._base_url)}/v1/stream/{conversation_id}"
        headers = self._build_websocket_headers()
        header_lines = [f"{name}: {value}" for name, value in headers.items()]
        websocket_connection = websocket_module.create_connection(ws_url, header=header_lines)

        payload: dict[str, Any] = {
            "message": message,
            "request_id": _normalize_request_id(request_id) or str(uuid.uuid4()),
        }
        if preferred_models:
            payload["preferred_models"] = preferred_models
        if switching_strategy:
            payload["switching_strategy"] = switching_strategy

        try:
            websocket_connection.send(json.dumps(payload))
            while True:
                raw = websocket_connection.recv()
                if raw is None:
                    break
                event = raw if isinstance(raw, dict) else json.loads(raw)
                yield event
                if event.get("event") in {"end", "error"}:
                    break
        finally:
            websocket_connection.close()

    def _persist_session(self, session: AuthSession) -> None:
        self._token_storage.set(
            TokenSnapshot(
                access_token=session.access_token,
                token_type=session.token_type,
                expires_at=session.expires_at,
                refresh_expires_at=session.refresh_expires_at,
            )
        )

    def _build_headers(self, *, skip_auth: bool) -> dict[str, str]:
        headers = {"content-type": "application/json"}

        if self._api_key:
            headers["x-api-key"] = self._api_key
        if self._api_key_id:
            headers["x-api-key-id"] = self._api_key_id
        if self._org_id:
            headers["x-org-id"] = self._org_id

        if not skip_auth:
            token_snapshot = self.get_token_snapshot()
            if token_snapshot is not None:
                headers["authorization"] = f"Bearer {token_snapshot.access_token}"

        return headers

    def _build_websocket_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self._api_key:
            headers["x-api-key"] = self._api_key
        if self._api_key_id:
            headers["x-api-key-id"] = self._api_key_id
        if self._org_id:
            headers["x-org-id"] = self._org_id
        token_snapshot = self.get_token_snapshot()
        if token_snapshot is not None:
            headers["authorization"] = f"Bearer {token_snapshot.access_token}"
        return headers

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        json_payload: dict[str, Any] | None = None,
        skip_auth: bool = False,
        skip_refresh: bool = False,
        retries: int | None = None,
    ) -> Any:
        response = self._request_raw(
            method,
            path,
            json_payload=json_payload,
            skip_auth=skip_auth,
            skip_refresh=skip_refresh,
            retries=retries,
        )
        if response.status_code == 204:
            return {}
        try:
            return response.json()
        except Exception as exc:
            raise APIRequestError(
                "invalid json response",
                status_code=response.status_code,
                details=exc,
            ) from exc

    def _request_raw(
        self,
        method: str,
        path: str,
        *,
        json_payload: dict[str, Any] | None = None,
        skip_auth: bool = False,
        skip_refresh: bool = False,
        retries: int | None = None,
    ) -> httpx.Response:
        self.connect()
        assert self._client is not None

        attempt = 0
        max_attempts = retries if retries is not None else self._max_retries

        while True:
            try:
                response = self._client.request(
                    method,
                    path,
                    json=json_payload,
                    headers=self._build_headers(skip_auth=skip_auth),
                )
            except Exception as exc:
                if attempt >= max_attempts:
                    raise VoiceForgeError("request failed", code="request_failed", details=exc) from exc
                delay = self._retry_base_delay_seconds * (2**attempt)
                attempt += 1
                time.sleep(delay)
                continue

            if response.status_code == 401 and not skip_auth and not skip_refresh:
                self.refresh()
                return self._request_raw(
                    method,
                    path,
                    json_payload=json_payload,
                    skip_auth=False,
                    skip_refresh=True,
                    retries=0,
                )

            if response.status_code < 400:
                return response

            if response.status_code in _RETRYABLE_STATUS_CODES and attempt < max_attempts:
                delay = self._retry_base_delay_seconds * (2**attempt)
                attempt += 1
                time.sleep(delay)
                continue

            raise APIRequestError(
                _extract_error_message(response),
                status_code=response.status_code,
            )
