"""Initial schema for templates

Revision ID: 0001
Revises: 
Create Date: 2026-02-19

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create conversation_templates table
    op.create_table(
        'conversation_templates',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('template_id', sa.String(length=128), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('description', sa.String(length=1000), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('system_prompt', sa.Text(), nullable=False),
        sa.Column('starter_messages', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('suggested_responses', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('voice_settings', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('model_preferences', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('is_public', sa.Boolean(), nullable=False),
        sa.Column('owner', sa.String(length=320), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes
    op.create_index('ix_conversation_templates_template_id', 'conversation_templates', ['template_id'], unique=True)
    op.create_index('ix_conversation_templates_category', 'conversation_templates', ['category'])
    op.create_index('ix_conversation_templates_owner', 'conversation_templates', ['owner'])
    op.create_index('ix_conversation_templates_is_public', 'conversation_templates', ['is_public'])
    op.create_index('ix_conversation_templates_created_at', 'conversation_templates', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_conversation_templates_created_at', table_name='conversation_templates')
    op.drop_index('ix_conversation_templates_is_public', table_name='conversation_templates')
    op.drop_index('ix_conversation_templates_owner', table_name='conversation_templates')
    op.drop_index('ix_conversation_templates_category', table_name='conversation_templates')
    op.drop_index('ix_conversation_templates_template_id', table_name='conversation_templates')
    op.drop_table('conversation_templates')
