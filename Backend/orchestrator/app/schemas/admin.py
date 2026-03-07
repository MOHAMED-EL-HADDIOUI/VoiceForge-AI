from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator, model_validator


class APIKeySelector(BaseModel):
    api_key: str | None = Field(default=None, min_length=1)
    key_id: str | None = Field(default=None, min_length=1)

    @field_validator("api_key", "key_id", mode="before")
    @classmethod
    def normalize_identifier(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip()
            return normalized or None
        return value

    @model_validator(mode="after")
    def ensure_identifier(self) -> "APIKeySelector":
        if not self.api_key and not self.key_id:
            raise ValueError("Either api_key or key_id must be provided")
        return self


class ExpirationUpdateRequest(APIKeySelector):
    expires_at: datetime


class KeyStateResponse(BaseModel):
    identifier: str
    revoked: bool | None = None
    expires_at: datetime | None = None
    expired: bool | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class APIKeyCreateRequest(BaseModel):
    scopes: list[str] = Field(default_factory=list)
    expires_at: datetime | None = None
    key_id: str | None = Field(default=None, min_length=1)

    @field_validator("key_id", mode="before")
    @classmethod
    def normalize_key_id(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip()
            return normalized or None
        return value

    @field_validator("scopes", mode="before")
    @classmethod
    def normalize_scopes(cls, value: object) -> object:
        if not isinstance(value, list):
            return value
        normalized: list[str] = []
        for raw_scope in value:
            if not isinstance(raw_scope, str):
                continue
            scope = raw_scope.strip().lower()
            if scope and scope not in normalized:
                normalized.append(scope)
        return normalized


class APIKeyCreateResponse(BaseModel):
    api_key: str
    key_id: str | None = None
    scopes: list[str]
    expires_at: datetime | None = None


class APIKeyListItem(BaseModel):
    identifier: str
    scopes: list[str]
    key_id: str | None = None
    revoked: bool
    expires_at: datetime | None = None
    expired: bool | None = None


class APIKeyListResponse(BaseModel):
    items: list[APIKeyListItem]
