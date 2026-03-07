from typing import Literal

from pydantic import BaseModel, Field


class StreamInput(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    preferred_models: dict[str, str] | None = None
    voice_profile_id: str | None = Field(default=None, max_length=128)
    switching_strategy: Literal["immediate", "gradual", "next_turn", "ab_test"] = "gradual"
    request_id: str | None = Field(default=None, min_length=1, max_length=128)
