"""Create voice cloning tables

Revision ID: 0001
Revises: 
Create Date: 2026-02-19 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create voice_clones table
    op.create_table(
        'voice_clones',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('voice_id', sa.String(length=128), nullable=False),
        sa.Column('owner', sa.String(length=320), nullable=False),
        sa.Column('display_name', sa.String(length=100), nullable=False),
        sa.Column('language', sa.String(length=10), nullable=False),
        sa.Column('embedding', sa.JSON(), nullable=False),
        sa.Column('embedding_dim', sa.Integer(), nullable=False),
        sa.Column('model_id', sa.String(length=128), nullable=False),
        sa.Column('model_data', sa.JSON(), nullable=False),
        sa.Column('audio_path', sa.String(length=512), nullable=True),
        sa.Column('audio_duration_seconds', sa.Float(), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=False),
        sa.Column('is_fine_tuned', sa.Boolean(), nullable=False),
        sa.Column('fine_tune_steps', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('voice_id')
    )
    op.create_index('idx_voice_clones_voice_id', 'voice_clones', ['voice_id'])
    op.create_index('idx_voice_clones_owner', 'voice_clones', ['owner'])
    op.create_index('idx_voice_clones_created_at', 'voice_clones', ['created_at'])
    
    # Create voice_synthesis_logs table
    op.create_table(
        'voice_synthesis_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('voice_id', sa.String(length=128), nullable=False),
        sa.Column('owner', sa.String(length=320), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('text_length', sa.Integer(), nullable=False),
        sa.Column('speed', sa.Float(), nullable=False),
        sa.Column('pitch', sa.Float(), nullable=False),
        sa.Column('audio_duration_seconds', sa.Float(), nullable=True),
        sa.Column('audio_size_bytes', sa.Integer(), nullable=True),
        sa.Column('processing_time_ms', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_voice_synthesis_logs_voice_id', 'voice_synthesis_logs', ['voice_id'])
    op.create_index('idx_voice_synthesis_logs_owner', 'voice_synthesis_logs', ['owner'])
    op.create_index('idx_voice_synthesis_logs_created_at', 'voice_synthesis_logs', ['created_at'])


def downgrade() -> None:
    op.drop_index('idx_voice_synthesis_logs_created_at', table_name='voice_synthesis_logs')
    op.drop_index('idx_voice_synthesis_logs_owner', table_name='voice_synthesis_logs')
    op.drop_index('idx_voice_synthesis_logs_voice_id', table_name='voice_synthesis_logs')
    op.drop_table('voice_synthesis_logs')
    
    op.drop_index('idx_voice_clones_created_at', table_name='voice_clones')
    op.drop_index('idx_voice_clones_owner', table_name='voice_clones')
    op.drop_index('idx_voice_clones_voice_id', table_name='voice_clones')
    op.drop_table('voice_clones')
