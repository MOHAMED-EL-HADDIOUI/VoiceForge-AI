"""Repository pattern for collaboration database operations"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from .models import CollaborationRoom, RoomParticipant, CollaborationEvent, SharedDocument


class CollaborationRoomRepository:
    """Repository for collaboration room operations"""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def create(
        self,
        room_id: str,
        owner: str,
        conversation_id: str | None = None,
        max_participants: int = 50,
        is_public: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> CollaborationRoom:
        """Create a new collaboration room"""
        room = CollaborationRoom(
            room_id=room_id,
            conversation_id=conversation_id,
            owner=owner,
            max_participants=max_participants,
            is_public=is_public,
            metadata=metadata or {},
        )
        self.db.add(room)
        await self.db.commit()
        await self.db.refresh(room)
        return room

    async def get_by_id(self, room_id: str) -> CollaborationRoom | None:
        """Get room by ID"""
        result = await self.db.execute(
            select(CollaborationRoom).where(
                CollaborationRoom.room_id == room_id,
                CollaborationRoom.closed_at.is_(None)
            )
        )
        return result.scalar_one_or_none()

    async def get_by_owner(self, owner: str, limit: int = 100, offset: int = 0) -> list[CollaborationRoom]:
        """Get all rooms for an owner"""
        result = await self.db.execute(
            select(CollaborationRoom)
            .where(CollaborationRoom.owner == owner, CollaborationRoom.closed_at.is_(None))
            .order_by(CollaborationRoom.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def list_public(self, limit: int = 100, offset: int = 0) -> list[CollaborationRoom]:
        """List public rooms"""
        result = await self.db.execute(
            select(CollaborationRoom)
            .where(
                CollaborationRoom.is_public == True,
                CollaborationRoom.closed_at.is_(None)
            )
            .order_by(CollaborationRoom.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update(self, room_id: str, **kwargs) -> CollaborationRoom | None:
        """Update room"""
        room = await self.get_by_id(room_id)
        if not room:
            return None

        for key, value in kwargs.items():
            if hasattr(room, key):
                setattr(room, key, value)

        room.updated_at = datetime.now(UTC)
        await self.db.commit()
        await self.db.refresh(room)
        return room

    async def close(self, room_id: str) -> bool:
        """Close a room"""
        room = await self.get_by_id(room_id)
        if not room:
            return False

        room.closed_at = datetime.now(UTC)
        await self.db.commit()
        return True


class RoomParticipantRepository:
    """Repository for room participant operations"""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def add_participant(
        self,
        room_id: str,
        user_id: str,
        display_name: str,
        role: str = "participant",
        metadata: dict[str, Any] | None = None,
    ) -> RoomParticipant:
        """Add participant to room"""
        participant = RoomParticipant(
            room_id=room_id,
            user_id=user_id,
            display_name=display_name,
            role=role,
            metadata=metadata or {},
        )
        self.db.add(participant)
        await self.db.commit()
        await self.db.refresh(participant)
        return participant

    async def get_participant(self, room_id: str, user_id: str) -> RoomParticipant | None:
        """Get participant"""
        result = await self.db.execute(
            select(RoomParticipant).where(
                and_(
                    RoomParticipant.room_id == room_id,
                    RoomParticipant.user_id == user_id,
                    RoomParticipant.left_at.is_(None)
                )
            )
        )
        return result.scalar_one_or_none()

    async def list_participants(self, room_id: str, active_only: bool = True) -> list[RoomParticipant]:
        """List all participants in a room"""
        query = select(RoomParticipant).where(RoomParticipant.room_id == room_id)
        
        if active_only:
            query = query.where(
                RoomParticipant.is_active == True,
                RoomParticipant.left_at.is_(None)
            )
        
        result = await self.db.execute(query.order_by(RoomParticipant.joined_at))
        return list(result.scalars().all())

    async def update_presence(self, room_id: str, user_id: str) -> bool:
        """Update participant presence"""
        participant = await self.get_participant(room_id, user_id)
        if not participant:
            return False

        participant.last_seen_at = datetime.now(UTC)
        participant.is_active = True
        await self.db.commit()
        return True

    async def remove_participant(self, room_id: str, user_id: str) -> bool:
        """Remove participant from room"""
        participant = await self.get_participant(room_id, user_id)
        if not participant:
            return False

        participant.left_at = datetime.now(UTC)
        participant.is_active = False
        await self.db.commit()
        return True


class CollaborationEventRepository:
    """Repository for collaboration event logging"""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def log_event(
        self,
        room_id: str,
        user_id: str,
        event_type: str,
        payload: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> CollaborationEvent:
        """Log a collaboration event"""
        event = CollaborationEvent(
            room_id=room_id,
            user_id=user_id,
            event_type=event_type,
            payload=payload or {},
            metadata=metadata or {},
        )
        self.db.add(event)
        await self.db.commit()
        await self.db.refresh(event)
        return event

    async def get_room_events(
        self, room_id: str, limit: int = 100, offset: int = 0
    ) -> list[CollaborationEvent]:
        """Get events for a room"""
        result = await self.db.execute(
            select(CollaborationEvent)
            .where(CollaborationEvent.room_id == room_id)
            .order_by(CollaborationEvent.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_user_events(
        self, user_id: str, limit: int = 100, offset: int = 0
    ) -> list[CollaborationEvent]:
        """Get events for a user"""
        result = await self.db.execute(
            select(CollaborationEvent)
            .where(CollaborationEvent.user_id == user_id)
            .order_by(CollaborationEvent.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())


class SharedDocumentRepository:
    """Repository for shared document operations"""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def create(
        self,
        document_id: str,
        room_id: str,
        owner: str,
        title: str,
        content: str = "",
        content_type: str = "text/plain",
        metadata: dict[str, Any] | None = None,
    ) -> SharedDocument:
        """Create a new shared document"""
        document = SharedDocument(
            document_id=document_id,
            room_id=room_id,
            owner=owner,
            title=title,
            content=content,
            content_type=content_type,
            metadata=metadata or {},
        )
        self.db.add(document)
        await self.db.commit()
        await self.db.refresh(document)
        return document

    async def get_by_id(self, document_id: str) -> SharedDocument | None:
        """Get document by ID"""
        result = await self.db.execute(
            select(SharedDocument).where(SharedDocument.document_id == document_id)
        )
        return result.scalar_one_or_none()

    async def get_by_room(self, room_id: str) -> list[SharedDocument]:
        """Get all documents in a room"""
        result = await self.db.execute(
            select(SharedDocument)
            .where(SharedDocument.room_id == room_id)
            .order_by(SharedDocument.updated_at.desc())
        )
        return list(result.scalars().all())

    async def update_content(
        self, document_id: str, content: str, edited_by: str
    ) -> SharedDocument | None:
        """Update document content"""
        document = await self.get_by_id(document_id)
        if not document:
            return None

        document.content = content
        document.last_edited_by = edited_by
        document.version += 1
        document.updated_at = datetime.now(UTC)
        await self.db.commit()
        await self.db.refresh(document)
        return document
