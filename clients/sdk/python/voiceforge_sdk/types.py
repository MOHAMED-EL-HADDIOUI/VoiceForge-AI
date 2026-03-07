from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SDKModel(BaseModel):
    """Pydantic model with lightweight mapping-like access for SDK ergonomics."""

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


class UserProfile(SDKModel):
    email: str


class AuthSession(SDKModel):
    access_token: str
    token_type: str = "Bearer"
    expires_at: datetime
    refresh_expires_at: datetime
    user: UserProfile


class ConversationSummary(SDKModel):
    conversation_id: str
    title: str
    updated_at: datetime


class ConversationListResponse(SDKModel):
    conversations: list[ConversationSummary]


class SelectedModels(SDKModel):
    conversation: str
    asr: str
    tts: str
    switching_strategy: Literal["immediate", "gradual", "next_turn", "ab_test"]


class ConversationTurnResponse(SDKModel):
    conversation_id: str
    selected_models: SelectedModels
    response_text: str
    latency_ms: int
    trace_id: str


class ConversationTurn(SDKModel):
    role: Literal["user", "assistant", "system"]
    text: str
    timestamp: datetime


class ConversationSession(SDKModel):
    conversation_id: str
    owner: str | None = None
    org_id: str | None = None
    active_models: dict[str, str] = Field(default_factory=dict)
    turns: list[ConversationTurn] = Field(default_factory=list)
    title: str | None = None
    updated_at: datetime | None = None


class KeyStateResponse(SDKModel):
    identifier: str
    revoked: bool | None = None
    expires_at: datetime | None = None
    expired: bool | None = None


class VoiceEnrollmentResponse(SDKModel):
    enrollment_id: str
    user_id: str
    content_type: str
    sample_rate_hz: int | None = None
    sample_sha256: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class VoiceProfileResponse(SDKModel):
    profile_id: str
    user_id: str
    name: str
    enrollment_ids: list[str] = Field(default_factory=list)
    is_public: bool
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class TranslationLanguagesResponse(SDKModel):
    languages: dict[str, str] = Field(default_factory=dict)
    count: int = 0


class TranslationDetectResponse(SDKModel):
    language: str
    confidence: float
    latency_ms: int
    conversation_id: str


class TranslationTranslateResponse(SDKModel):
    translated_text: str
    source_lang: str
    target_lang: str
    cached: bool
    fallback: bool
    latency_ms: int
    conversation_id: str


class ClonedVoice(SDKModel):
    voice_id: str
    owner: str | None = None
    display_name: str
    language: str
    created_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding_dim: int | None = None


class VoiceCloneCreateResponse(SDKModel):
    voice_id: str
    display_name: str
    language: str
    model_id: str
    embedding_dim: int
    created_at: datetime
    fallback: bool
    latency_ms: int


class VoiceCloneListResponse(SDKModel):
    count: int
    items: list[ClonedVoice] = Field(default_factory=list)


class VoiceCloneDeleteResponse(SDKModel):
    ok: bool
    voice_id: str


class VoiceCloneSynthesizeResponse(SDKModel):
    voice_id: str
    audio_b64: str
    audio_format: str
    latency_ms: int
    conversation_id: str


class OrganizationMembersResponse(SDKModel):
    count: int
    items: list[dict[str, Any]] = Field(default_factory=list)


class OrganizationUsagePeriod(SDKModel):
    name: Literal["day", "week", "month", "custom"]
    window_days: int
    start: datetime
    end: datetime


class OrganizationUsageTotals(SDKModel):
    calls_period: int
    tokens_in_period: int
    tokens_out_period: int
    tokens_period: int
    cost_usd_period: float
    conversations_period: int
    calls_today: int
    tokens_today: int
    conversations_total: int


class OrganizationUsageMember(SDKModel):
    role: str
    calls_period: int
    tokens_in_period: int
    tokens_out_period: int
    tokens_period: int
    cost_usd_period: float
    conversations_period: int
    calls_today: int
    tokens_today: int
    conversations_total: int
    last_activity_at: datetime | None = None


class OrganizationUsageResponse(SDKModel):
    org_id: str
    generated_at: datetime
    period: OrganizationUsagePeriod
    totals: OrganizationUsageTotals
    members: dict[str, OrganizationUsageMember] = Field(default_factory=dict)


class TokenSnapshot(SDKModel):
    access_token: str
    token_type: str = "Bearer"
    expires_at: datetime | None = None
    refresh_expires_at: datetime | None = None
