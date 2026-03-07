"""Create collaboration tables

Revision ID: 0001
Revises: 
Create Date: 2026-02-19 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create collaboration_rooms table
    op.create_table(
        'collaboration_rooms',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('room_id', sa.String(length=128), nullable=False),
        sa.Column('conversation_id', sa.String(length=128), nullable=True),
        sa.Column('owner', sa.String(length=320), nullable=False),
        sa.Column('max_participants', sa.Integer(), nullable=False),
        sa.Column('is_public', sa.Boolean(), nullable=False),
        sa.Column('is_locked', sa.Boolean(), nullable=False),
        sa.Column('metadata', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('room_id')
    )
    op.create_index('idx_collab_rooms_room_id', 'collaboration_rooms', ['room_id'])
    op.create_index('idx_collab_rooms_owner', 'collaboration_rooms', ['owner'])
    op.create_index('idx_collab_rooms_conversation_id', 'collaboration_rooms', ['conversation_id'])
    op.create_index('idx_collab_rooms_created_at', 'collaboration_rooms', ['created_at'])
    
    # Create room_participants table
    op.create_table(
        'room_participants',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('room_id', sa.String(length=128), nullable=False),
        sa.Column('user_id', sa.String(length=320), nullable=False),
        sa.Column('display_name', sa.String(length=100), nullable=False),
        sa.Column('role', sa.String(length=50), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('metadata', sa.JSON(), nullable=False),
        sa.Column('joined_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('left_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_room_participants_room_id', 'room_participants', ['room_id'])
    op.create_index('idx_room_participants_user_id', 'room_participants', ['user_id'])
    op.create_index('idx_room_participants_room_user', 'room_participants', ['room_id', 'user_id'])
    
    # Create collaboration_events table
    op.create_table(
        'collaboration_events',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('room_id', sa.String(length=128), nullable=False),
        sa.Column('user_id', sa.String(length=320), nullable=False),
        sa.Column('event_type', sa.String(length=64), nullable=False),
        sa.Column('payload', sa.JSON(), nullable=False),
        sa.Column('metadata', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_collab_events_room_id', 'collaboration_events', ['room_id'])
    op.create_index('idx_collab_events_user_id', 'collaboration_events', ['user_id'])
    op.create_index('idx_collab_events_event_type', 'collaboration_events', ['event_type'])
    op.create_index('idx_collab_events_created_at', 'collaboration_events', ['created_at'])
    
    # Create shared_documents table
    op.create_table(
        'shared_documents',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('document_id', sa.String(length=128), nullable=False),
        sa.Column('room_id', sa.String(length=128), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('content_type', sa.String(length=50), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('owner', sa.String(length=320), nullable=False),
        sa.Column('last_edited_by', sa.String(length=320), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('document_id')
    )
    op.create_index('idx_shared_documents_document_id', 'shared_documents', ['document_id'])
    op.create_index('idx_shared_documents_room_id', 'shared_documents', ['room_id'])


def downgrade() -> None:
    op.drop_index('idx_shared_documents_room_id', table_name='shared_documents')
    op.drop_index('idx_shared_documents_document_id', table_name='shared_documents')
    op.drop_table('shared_documents')
    
    op.drop_index('idx_collab_events_created_at', table_name='collaboration_events')
    op.drop_index('idx_collab_events_event_type', table_name='collaboration_events')
    op.drop_index('idx_collab_events_user_id', table_name='collaboration_events')
    op.drop_index('idx_collab_events_room_id', table_name='collaboration_events')
    op.drop_table('collaboration_events')
    
    op.drop_index('idx_room_participants_room_user', table_name='room_participants')
    op.drop_index('idx_room_participants_user_id', table_name='room_participants')
    op.drop_index('idx_room_participants_room_id', table_name='room_participants')
    op.drop_table('room_participants')
    
    op.drop_index('idx_collab_rooms_created_at', table_name='collaboration_rooms')
    op.drop_index('idx_collab_rooms_conversation_id', table_name='collaboration_rooms')
    op.drop_index('idx_collab_rooms_owner', table_name='collaboration_rooms')
    op.drop_index('idx_collab_rooms_room_id', table_name='collaboration_rooms')
    op.drop_table('collaboration_rooms')
