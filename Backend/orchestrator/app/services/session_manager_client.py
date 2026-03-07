from __future__ import annotations

from typing import Any

import httpx

from app.services.session_store import SessionStore


class SessionManagerClient:
    def __init__(
        self,
        *,
        base_url: str,
        timeout_seconds: float,
        fail_open: bool,
        fallback_store: SessionStore | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._fail_open = fail_open
        self._fallback_store = fallback_store
        self._client: httpx.AsyncClient | None = None

    async def connect(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(base_url=self._base_url, timeout=self._timeout_seconds)
        if self._fallback_store is not None:
            await self._fallback_store.connect()

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
        if self._fallback_store is not None:
            await self._fallback_store.close()

    async def redis_ready(self) -> bool:
        async def remote() -> bool:
            response = await self._request("GET", "/health/ready")
            payload = response.json()
            dependencies = payload.get("dependencies", {}) if isinstance(payload, dict) else {}
            return dependencies.get("redis") == "up"

        return await self._call(remote=remote, fallback=self._fallback_redis_ready)

    async def get_or_create(
        self,
        conversation_id: str,
        default_models: dict[str, str] | None = None,
        owner: str | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        payload = {
            "session_id": conversation_id,
            "conversation_id": conversation_id,
            "owner": owner,
            "org_id": org_id,
            "default_models": default_models or {},
            "model_preferences": default_models or {},
        }

        async def remote() -> dict[str, Any]:
            response = await self._request("POST", "/sessions", json=payload)
            return response.json()

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_get_or_create(
                conversation_id=conversation_id,
                default_models=default_models,
                owner=owner,
                org_id=org_id,
            ),
        )

    async def get(self, conversation_id: str) -> dict[str, Any] | None:
        async def remote() -> dict[str, Any] | None:
            response = await self._request("GET", f"/sessions/{conversation_id}", allow_404=True)
            if response.status_code == 404:
                return None
            return response.json()

        return await self._call(remote=remote, fallback=lambda: self._fallback_get(conversation_id=conversation_id))

    async def set_models(self, conversation_id: str, models: dict[str, str]) -> dict[str, Any]:
        async def remote() -> dict[str, Any]:
            response = await self._request("POST", f"/sessions/{conversation_id}/models", json={"models": models})
            return response.json()

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_set_models(conversation_id=conversation_id, models=models),
        )

    async def append_turn(
        self,
        conversation_id: str,
        role: str,
        text: str,
        *,
        model_id: str | None = None,
        model_version: str | None = None,
        generation_config: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async def remote() -> dict[str, Any]:
            payload: dict[str, Any] = {"role": role, "text": text}
            if model_id:
                payload["model_id"] = model_id
            if model_version:
                payload["model_version"] = model_version
            if isinstance(generation_config, dict):
                payload["generation_config"] = generation_config
            if isinstance(metadata, dict):
                payload["metadata"] = metadata
            response = await self._request(
                "POST",
                f"/sessions/{conversation_id}/turns",
                json=payload,
            )
            return response.json()

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_append_turn(
                conversation_id=conversation_id,
                role=role,
                text=text,
                model_id=model_id,
                model_version=model_version,
                generation_config=generation_config,
                metadata=metadata,
            ),
        )

    async def ensure_owner(self, conversation_id: str, owner: str) -> bool:
        async def remote() -> bool:
            response = await self._request(
                "POST",
                f"/sessions/{conversation_id}/ensure-owner",
                json={"owner": owner},
            )
            payload = response.json()
            return bool(payload.get("ok"))

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_ensure_owner(conversation_id=conversation_id, owner=owner),
        )

    async def ensure_org(self, conversation_id: str, org_id: str) -> bool:
        async def remote() -> bool:
            response = await self._request(
                "POST",
                f"/sessions/{conversation_id}/ensure-org",
                json={"org_id": org_id},
            )
            payload = response.json()
            return bool(payload.get("ok"))

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_ensure_org(conversation_id=conversation_id, org_id=org_id),
        )

    async def list_conversations(
        self,
        *,
        owner: str | None,
        org_id: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit}
        if owner:
            params["owner"] = owner
        if org_id:
            params["org_id"] = org_id

        async def remote() -> list[dict[str, Any]]:
            response = await self._request("GET", "/sessions", params=params)
            payload = response.json()
            items = payload.get("items") if isinstance(payload, dict) else None
            if not isinstance(items, list):
                return []
            return [item for item in items if isinstance(item, dict)]

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_list_conversations(owner=owner, org_id=org_id, limit=limit),
        )

    async def export_owner_data(self, *, owner: str, limit: int = 500) -> list[dict[str, Any]]:
        async def remote() -> list[dict[str, Any]]:
            response = await self._request(
                "GET",
                f"/sessions/owner/{owner}",
                params={"limit": limit},
            )
            payload = response.json()
            items = payload.get("items") if isinstance(payload, dict) else None
            if not isinstance(items, list):
                return []
            return [item for item in items if isinstance(item, dict)]

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_export_owner_data(owner=owner, limit=limit),
        )

    async def delete_owner_data(self, *, owner: str) -> int:
        async def remote() -> int:
            response = await self._request("DELETE", f"/sessions/owner/{owner}")
            payload = response.json()
            return int(payload.get("deleted", 0)) if isinstance(payload, dict) else 0

        return await self._call(remote=remote, fallback=lambda: self._fallback_delete_owner_data(owner=owner))

    async def delete_conversation(
        self,
        conversation_id: str,
        *,
        owner: str | None = None,
        org_id: str | None = None,
    ) -> bool:
        params: dict[str, str] = {}
        if owner:
            params["owner"] = owner
        if org_id:
            params["org_id"] = org_id

        async def remote() -> bool:
            response = await self._request(
                "DELETE",
                f"/sessions/{conversation_id}",
                params=params or None,
                allow_404=True,
            )
            return response.status_code != 404

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_delete_conversation(
                conversation_id=conversation_id,
                owner=owner,
                org_id=org_id,
            ),
        )

    async def get_stream_request(
        self,
        conversation_id: str,
        request_id: str,
    ) -> dict[str, Any] | None:
        async def remote() -> dict[str, Any] | None:
            response = await self._request(
                "GET",
                f"/sessions/{conversation_id}/stream-requests/{request_id}",
                allow_404=True,
            )
            if response.status_code == 404:
                return None
            payload = response.json()
            return payload if isinstance(payload, dict) else None

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_get_stream_request(
                conversation_id=conversation_id,
                request_id=request_id,
            ),
        )

    async def set_stream_request(
        self,
        conversation_id: str,
        request_id: str,
        payload: dict[str, Any],
    ) -> None:
        async def remote() -> None:
            await self._request(
                "PUT",
                f"/sessions/{conversation_id}/stream-requests/{request_id}",
                json={"payload": payload},
            )

        await self._call(
            remote=remote,
            fallback=lambda: self._fallback_set_stream_request(
                conversation_id=conversation_id,
                request_id=request_id,
                payload=payload,
            ),
        )

    async def get_request_record(
        self,
        conversation_id: str,
        request_id: str,
    ) -> dict[str, Any] | None:
        async def remote() -> dict[str, Any] | None:
            response = await self._request(
                "GET",
                f"/sessions/{conversation_id}/requests/{request_id}",
                allow_404=True,
            )
            if response.status_code == 404:
                return None
            payload = response.json()
            return payload if isinstance(payload, dict) else None

        return await self._call(
            remote=remote,
            fallback=lambda: self._fallback_get_request_record(
                conversation_id=conversation_id,
                request_id=request_id,
            ),
        )

    async def set_request_record(
        self,
        conversation_id: str,
        request_id: str,
        payload: dict[str, Any],
    ) -> None:
        async def remote() -> None:
            await self._request(
                "PUT",
                f"/sessions/{conversation_id}/requests/{request_id}",
                json={"payload": payload},
            )

        await self._call(
            remote=remote,
            fallback=lambda: self._fallback_set_request_record(
                conversation_id=conversation_id,
                request_id=request_id,
                payload=payload,
            ),
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        allow_404: bool = False,
    ) -> httpx.Response:
        if self._client is None:
            await self.connect()
        assert self._client is not None

        response = await self._client.request(method, path, json=json, params=params)
        if allow_404 and response.status_code == 404:
            return response
        response.raise_for_status()
        return response

    async def _call(self, *, remote, fallback):
        try:
            return await remote()
        except Exception:
            if self._fail_open and self._fallback_store is not None:
                return await fallback()
            raise

    async def _fallback_redis_ready(self) -> bool:
        if self._fallback_store is None:
            return False
        return await self._fallback_store.redis_ready()

    async def _fallback_get_or_create(
        self,
        *,
        conversation_id: str,
        default_models: dict[str, str] | None,
        owner: str | None,
        org_id: str | None,
    ) -> dict[str, Any]:
        if self._fallback_store is None:
            return {}
        return await self._fallback_store.get_or_create(
            conversation_id,
            default_models=default_models,
            owner=owner,
            org_id=org_id,
        )

    async def _fallback_get(self, *, conversation_id: str) -> dict[str, Any] | None:
        if self._fallback_store is None:
            return None
        return await self._fallback_store.get(conversation_id)

    async def _fallback_set_models(self, *, conversation_id: str, models: dict[str, str]) -> dict[str, Any]:
        if self._fallback_store is None:
            return {}
        return await self._fallback_store.set_models(conversation_id, models)

    async def _fallback_append_turn(
        self,
        *,
        conversation_id: str,
        role: str,
        text: str,
        model_id: str | None,
        model_version: str | None,
        generation_config: dict[str, Any] | None,
        metadata: dict[str, Any] | None,
    ) -> dict[str, Any]:
        if self._fallback_store is None:
            return {}
        return await self._fallback_store.append_turn(
            conversation_id,
            role=role,
            text=text,
            model_id=model_id,
            model_version=model_version,
            generation_config=generation_config,
            metadata=metadata,
        )

    async def _fallback_ensure_owner(self, *, conversation_id: str, owner: str) -> bool:
        if self._fallback_store is None:
            return False
        return await self._fallback_store.ensure_owner(conversation_id, owner)

    async def _fallback_ensure_org(self, *, conversation_id: str, org_id: str) -> bool:
        if self._fallback_store is None:
            return False
        return await self._fallback_store.ensure_org(conversation_id, org_id)

    async def _fallback_list_conversations(
        self,
        *,
        owner: str | None,
        org_id: str | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        if self._fallback_store is None:
            return []
        return await self._fallback_store.list_conversations(owner=owner, org_id=org_id, limit=limit)

    async def _fallback_export_owner_data(self, *, owner: str, limit: int) -> list[dict[str, Any]]:
        if self._fallback_store is None:
            return []
        return await self._fallback_store.export_owner_data(owner=owner, limit=limit)

    async def _fallback_delete_owner_data(self, *, owner: str) -> int:
        if self._fallback_store is None:
            return 0
        return await self._fallback_store.delete_owner_data(owner=owner)

    async def _fallback_delete_conversation(
        self,
        *,
        conversation_id: str,
        owner: str | None,
        org_id: str | None,
    ) -> bool:
        if self._fallback_store is None:
            return False
        return await self._fallback_store.delete_conversation(conversation_id, owner=owner, org_id=org_id)

    async def _fallback_get_stream_request(
        self,
        *,
        conversation_id: str,
        request_id: str,
    ) -> dict[str, Any] | None:
        if self._fallback_store is None:
            return None
        return await self._fallback_store.get_stream_request(conversation_id, request_id)

    async def _fallback_set_stream_request(
        self,
        *,
        conversation_id: str,
        request_id: str,
        payload: dict[str, Any],
    ) -> None:
        if self._fallback_store is None:
            return None
        await self._fallback_store.set_stream_request(conversation_id, request_id, payload)
        return None

    async def _fallback_get_request_record(
        self,
        *,
        conversation_id: str,
        request_id: str,
    ) -> dict[str, Any] | None:
        if self._fallback_store is None:
            return None
        return await self._fallback_store.get_request_record(conversation_id, request_id)

    async def _fallback_set_request_record(
        self,
        *,
        conversation_id: str,
        request_id: str,
        payload: dict[str, Any],
    ) -> None:
        if self._fallback_store is None:
            return None
        await self._fallback_store.set_request_record(conversation_id, request_id, payload)
        return None
