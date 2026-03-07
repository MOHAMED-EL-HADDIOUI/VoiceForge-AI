from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


class SelectedModels(BaseModel):
    conversation: str
    asr: str
    tts: str
    switching_strategy: Literal["immediate", "gradual", "next_turn", "ab_test"]


class ConversationTurnRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=10000)
    request_id: str | None = Field(default=None, min_length=1, max_length=128)
    preferred_models: dict[str, str] | None = None
    switching_strategy: Literal["immediate", "gradual", "next_turn", "ab_test"] = (
        "gradual"
    )
    metadata: dict[str, str] | None = None


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant", "system"]
    text: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ConversationTurnResponse(BaseModel):
    conversation_id: str
    selected_models: SelectedModels
    response_text: str
    latency_ms: int
    trace_id: str


class ConversationSummary(BaseModel):
    conversation_id: str
    title: str
    updated_at: datetime


class ConversationListResponse(BaseModel):
    conversations: list[ConversationSummary]


class ConversationDeleteResponse(BaseModel):
    ok: bool
    conversation_id: str
