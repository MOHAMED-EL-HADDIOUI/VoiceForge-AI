from __future__ import annotations

from typing import Any

from app.models.organization import InvitationRecord, OrganizationStore


class OrganizationService:
    def __init__(self, *, enabled: bool, database_url: str) -> None:
        self._enabled = enabled
        self._store = OrganizationStore(database_url=database_url)

    @property
    def enabled(self) -> bool:
        return self._enabled

    def connect(self) -> None:
        if not self._enabled:
            return
        self._store.connect()

    def close(self) -> None:
        if not self._enabled:
            return
        self._store.close()

    def create_organization(self, *, name: str, created_by: str) -> dict[str, Any]:
        self._ensure_enabled()
        return self._store.create_organization(name=name, created_by=created_by)

    def list_user_organizations(self, *, user_email: str) -> list[dict[str, Any]]:
        self._ensure_enabled()
        return self._store.list_user_organizations(user_email=user_email)

    def issue_invitation(
        self,
        *,
        org_id: str,
        email: str,
        role: str,
        invited_by: str,
    ) -> InvitationRecord:
        self._ensure_enabled()
        return self._store.issue_invitation(
            org_id=org_id,
            email=email,
            role=role,
            invited_by=invited_by,
        )

    def accept_invitation(self, *, token: str, actor_email: str) -> dict[str, Any]:
        self._ensure_enabled()
        return self._store.accept_invitation(token=token, actor_email=actor_email)

    def has_minimum_role(self, *, org_id: str, user_email: str, minimum_role: str) -> bool:
        if not self._enabled:
            return True
        return self._store.has_minimum_role(org_id=org_id, user_email=user_email, minimum_role=minimum_role)

    def list_members(self, *, org_id: str) -> list[dict[str, Any]]:
        self._ensure_enabled()
        return self._store.list_members(org_id=org_id)

    def list_audit_events(self, *, org_id: str, limit: int = 200) -> list[dict[str, Any]]:
        self._ensure_enabled()
        return self._store.list_audit_events(org_id=org_id, limit=limit)

    def _ensure_enabled(self) -> None:
        if not self._enabled:
            raise RuntimeError("Organizations feature is disabled")
