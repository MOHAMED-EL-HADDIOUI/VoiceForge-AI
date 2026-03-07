from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class UserProfile(BaseModel):
    email: str


class UserAuthLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip().lower()
            return normalized
        return value


class UserAuthRegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=256)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip().lower()
            return normalized
        return value


class UserAuthLoginResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_at: datetime
    refresh_expires_at: datetime
    user: UserProfile


class UserAuthConfigResponse(BaseModel):
    enabled: bool
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserAuthRefreshResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_at: datetime
    refresh_expires_at: datetime
    user: UserProfile


class UserAuthLogoutResponse(BaseModel):
    ok: bool = True


class UserDataExportResponse(BaseModel):
    user: UserProfile
    profile: dict[str, Any]
    conversations: list[dict[str, Any]]
    voice_enrollments: list[dict[str, Any]] = Field(default_factory=list)
    voice_profiles: list[dict[str, Any]] = Field(default_factory=list)
    analytics_records: list[dict[str, Any]] = Field(default_factory=list)
    billing_usage: list[dict[str, Any]] = Field(default_factory=list)
    billing_invoices: list[dict[str, Any]] = Field(default_factory=list)
    privacy_preferences: dict[str, Any] = Field(default_factory=dict)
    exported_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserDataDeleteResponse(BaseModel):
    ok: bool = True
    deleted_user: bool
    deleted_conversations: int
    deleted_voice_enrollments: int = 0
    deleted_voice_profiles: int = 0
    deleted_analytics_records: int = 0
    deleted_billing_usage_events: int = 0
    deleted_billing_invoices: int = 0
    deleted_billing_subscriptions: int = 0
    deleted_billing_privacy_preferences: int = 0
    deleted_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserPrivacyPreferencesResponse(BaseModel):
    user: UserProfile
    do_not_sell: bool
    consent_necessary: bool
    consent_analytics: bool
    consent_marketing: bool
    updated_at: datetime
    data_inventory: dict[str, int] = Field(default_factory=dict)


class UserPrivacyPreferencesUpdateRequest(BaseModel):
    do_not_sell: bool | None = None
    consent_necessary: bool | None = None
    consent_analytics: bool | None = None
    consent_marketing: bool | None = None
