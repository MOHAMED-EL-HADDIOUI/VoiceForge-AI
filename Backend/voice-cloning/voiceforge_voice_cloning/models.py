"""Database models for voice cloning service"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class VoiceClone(Base):
    __tablename__ = "voice_clones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    voice_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    owner: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    
    # Voice embedding (stored as JSON array)
    embedding: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    embedding_dim: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Model data
    model_id: Mapped[str] = mapped_column(String(128), nullable=False)
    model_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    
    # Audio storage
    audio_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    audio_duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    
    # Metadata
    metadata: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    
    # Fine-tuning info
    is_fine_tuned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fine_tune_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC)
    )
    
    # Soft delete
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"<VoiceClone(voice_id={self.voice_id!r}, owner={self.owner!r}, display_name={self.display_name!r})>"


class VoiceSynthesisLog(Base):
    """Log of voice synthesis requests for analytics"""
    __tablename__ = "voice_synthesis_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    voice_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    owner: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    
    # Request details
    text: Mapped[str] = mapped_column(Text, nullable=False)
    text_length: Mapped[int] = mapped_column(Integer, nullable=False)
    speed: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    pitch: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    
    # Response details
    audio_duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    audio_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    
    # Performance metrics
    processing_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC), index=True
    )

    def __repr__(self) -> str:
        return f"<VoiceSynthesisLog(voice_id={self.voice_id!r}, text_length={self.text_length})>"
