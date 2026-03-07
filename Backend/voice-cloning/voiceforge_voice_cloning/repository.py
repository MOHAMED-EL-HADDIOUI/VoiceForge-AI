"""Repository pattern for voice cloning database operations"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import VoiceClone, VoiceSynthesisLog


class VoiceCloneRepository:
    """Repository for voice clone operations"""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def create(
        self,
        voice_id: str,
        owner: str,
        display_name: str,
        embedding: list[float],
        model_id: str,
        model_data: dict[str, Any],
        language: str = "en",
        metadata: dict[str, Any] | None = None,
        audio_path: str | None = None,
        audio_duration_seconds: float | None = None,
        is_fine_tuned: bool = False,
        fine_tune_steps: int = 0,
    ) -> VoiceClone:
        """Create a new voice clone"""
        voice_clone = VoiceClone(
            voice_id=voice_id,
            owner=owner,
            display_name=display_name,
            embedding={"values": embedding},
            embedding_dim=len(embedding),
            model_id=model_id,
            model_data=model_data,
            language=language,
            metadata=metadata or {},
            audio_path=audio_path,
            audio_duration_seconds=audio_duration_seconds,
            is_fine_tuned=is_fine_tuned,
            fine_tune_steps=fine_tune_steps,
        )
        self.db.add(voice_clone)
        await self.db.commit()
        await self.db.refresh(voice_clone)
        return voice_clone

    async def get_by_id(self, voice_id: str) -> VoiceClone | None:
        """Get voice clone by ID"""
        result = await self.db.execute(
            select(VoiceClone).where(
                VoiceClone.voice_id == voice_id,
                VoiceClone.deleted_at.is_(None)
            )
        )
        return result.scalar_one_or_none()

    async def get_by_owner(self, owner: str, limit: int = 100, offset: int = 0) -> list[VoiceClone]:
        """Get all voice clones for an owner"""
        result = await self.db.execute(
            select(VoiceClone)
            .where(VoiceClone.owner == owner, VoiceClone.deleted_at.is_(None))
            .order_by(VoiceClone.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def list_all(self, limit: int = 100, offset: int = 0) -> list[VoiceClone]:
        """List all voice clones"""
        result = await self.db.execute(
            select(VoiceClone)
            .where(VoiceClone.deleted_at.is_(None))
            .order_by(VoiceClone.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update(self, voice_id: str, **kwargs) -> VoiceClone | None:
        """Update voice clone"""
        voice_clone = await self.get_by_id(voice_id)
        if not voice_clone:
            return None

        for key, value in kwargs.items():
            if hasattr(voice_clone, key):
                setattr(voice_clone, key, value)

        voice_clone.updated_at = datetime.now(UTC)
        await self.db.commit()
        await self.db.refresh(voice_clone)
        return voice_clone

    async def soft_delete(self, voice_id: str, owner: str) -> bool:
        """Soft delete voice clone (only owner can delete)"""
        voice_clone = await self.get_by_id(voice_id)
        if not voice_clone or voice_clone.owner != owner:
            return False

        voice_clone.deleted_at = datetime.now(UTC)
        await self.db.commit()
        return True

    async def hard_delete(self, voice_id: str) -> bool:
        """Hard delete voice clone (admin only)"""
        voice_clone = await self.get_by_id(voice_id)
        if not voice_clone:
            return False

        await self.db.delete(voice_clone)
        await self.db.commit()
        return True


class VoiceSynthesisLogRepository:
    """Repository for voice synthesis logs"""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def create(
        self,
        voice_id: str,
        owner: str,
        text: str,
        speed: float = 1.0,
        pitch: float = 1.0,
        audio_duration_seconds: float | None = None,
        audio_size_bytes: int | None = None,
        processing_time_ms: float | None = None,
    ) -> VoiceSynthesisLog:
        """Log a synthesis request"""
        log = VoiceSynthesisLog(
            voice_id=voice_id,
            owner=owner,
            text=text,
            text_length=len(text),
            speed=speed,
            pitch=pitch,
            audio_duration_seconds=audio_duration_seconds,
            audio_size_bytes=audio_size_bytes,
            processing_time_ms=processing_time_ms,
        )
        self.db.add(log)
        await self.db.commit()
        await self.db.refresh(log)
        return log

    async def get_by_voice_id(
        self, voice_id: str, limit: int = 100, offset: int = 0
    ) -> list[VoiceSynthesisLog]:
        """Get synthesis logs for a voice"""
        result = await self.db.execute(
            select(VoiceSynthesisLog)
            .where(VoiceSynthesisLog.voice_id == voice_id)
            .order_by(VoiceSynthesisLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_by_owner(
        self, owner: str, limit: int = 100, offset: int = 0
    ) -> list[VoiceSynthesisLog]:
        """Get synthesis logs for an owner"""
        result = await self.db.execute(
            select(VoiceSynthesisLog)
            .where(VoiceSynthesisLog.owner == owner)
            .order_by(VoiceSynthesisLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
